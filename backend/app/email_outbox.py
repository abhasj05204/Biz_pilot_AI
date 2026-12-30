"""Transactional email outbox with encrypted payloads and bounded retry.

No live messages are sent unless SMTP and a stable encryption key are configured.
An SMTP transport can accept a message and lose its confirmation: exactly-once
delivery cannot be guaranteed, but deterministic message IDs and unique event
keys prevent application-generated duplicate jobs.
"""
import argparse
import html
import json
import logging
import smtplib
import ssl
import time
from datetime import timedelta
from email.message import EmailMessage
from email.utils import format_datetime
from urllib.parse import quote

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .auth_support import delivery_email, public_origin, now_utc
from .config import get_settings
from .db import get_engine
from .models import EmailOutbox, AccountAction, OAuthAttempt, OAuthHandoff, LoginSession

log = logging.getLogger('bizpilot.mail')
MAX_ATTEMPTS = 5


def mail_enabled(settings=None):
    s = settings or get_settings()
    if not (s.smtp_host and s.smtp_from and public_origin(s) and s.email_outbox_key and
            1 <= s.smtp_port <= 65535):
        return False
    if bool(s.smtp_user) != bool(s.smtp_password and s.smtp_password.get_secret_value()):
        return False
    try:
        delivery_email(s.smtp_from)
        Fernet(s.email_outbox_key.get_secret_value().encode())
    except (ValueError, TypeError):
        return False
    return True


def queue_email(session, *, key, recipient, kind, payload=None, ttl=None):
    """Enqueue with the account mutation, not during an SMTP network request."""
    s = get_settings()
    if not mail_enabled(s):
        return False
    try:
        recipient = delivery_email(recipient)
    except ValueError:
        # Existing accounts may predate strict provider/SMTP address validation.
        # Do not block valid legacy sign-in or inject multiple recipient headers.
        return False
    payload = dict(payload or {})
    body = Fernet(s.email_outbox_key.get_secret_value().encode()).encrypt(
        json.dumps(payload, separators=(',', ':')).encode()).decode()
    moment = now_utc()
    session.execute(insert(EmailOutbox).values(
        idempotency_key=key, recipient=recipient, kind=kind,
        encrypted_payload=body, status='pending', attempts=0, next_attempt_at=moment,
        expires_at=moment + (ttl or timedelta(days=1)),
    ).on_conflict_do_nothing(index_elements=['idempotency_key']))
    return True


def browser_hint(request):
    # User-Agent is only client-reported context; do not infer device identity.
    raw = request.headers.get('user-agent','')
    return ''.join(c for c in raw[:160] if c.isprintable()).strip() or 'Not reported'


def build_message(row, payload, settings):
    base = public_origin(settings)
    if not base:
        raise ValueError('public origin invalid')
    msg = EmailMessage()
    msg['From'] = delivery_email(settings.smtp_from)
    msg['To'] = delivery_email(row.recipient)
    msg['Message-ID'] = f'<{row.idempotency_key.replace(":", ".")}@{settings.smtp_from.split("@")[-1]}>'
    msg['Date'] = format_datetime(row.created_at)
    who = str(payload.get('name') or '').strip()[:160]
    greeting = f'Hello {who},' if who else 'Hello,'
    if row.kind == 'welcome':
        title = 'Welcome to BizPilot AI'
        content = ['Your BizPilot AI account has been created.', 'Create your first business project, test your assumptions and review professional reports.']
        if payload.get('token'):
            action, label = 'verify', 'Verify email'
        else:
            action, label = None, 'Open workspace'
    elif row.kind == 'login':
        title = 'New login to BizPilot AI'
        content = ['A successful sign-in was recorded.', f'Sign-in time (UTC): {payload.get("when","Unavailable")}',
                   f'Reported browser/device: {payload.get("browser","Not reported")}',
                   'If this was not you, use the password-reset page, then contact your identity provider if you use Google or Apple.']
        action, label = None, 'Open workspace'
    elif row.kind == 'verify':
        title = 'Verify your BizPilot AI email'
        content = ['Confirm that you control this email address. The link is single-use and expires in 24 hours.']
        action, label = 'verify', 'Verify email'
    elif row.kind == 'reset':
        title = 'Reset your BizPilot AI password'
        content = ['A password reset was requested. The single-use link expires in 30 minutes.',
                   'If you did not request a reset, ignore this email.']
        action, label = 'reset', 'Reset password'
    else:
        raise ValueError('Unknown email type')
    # Tokens use URL fragments (not query parameters); frontend removes them before use.
    url = base + '/workspace'
    if action:
        url += '#' + action + '=' + quote(payload['token'], safe='')
    msg['Subject'] = title
    msg.set_content('\n\n'.join([greeting,*content,f'{label}: {url}','BizPilot AI']))
    msg.add_alternative(
        '<html><body style="font-family:Arial,sans-serif;color:#071228;background:#f5faff">'
        '<div style="max-width:560px;margin:auto;padding:32px"><h2 style="color:#335bff">BizPilot AI</h2>'
        f'<h1>{html.escape(title)}</h1><p>{html.escape(greeting)}</p>' +
        ''.join(f'<p>{html.escape(line)}</p>' for line in content) +
        f'<p><a href="{html.escape(url,quote=True)}" style="background:#335bff;color:white;padding:12px 18px;border-radius:8px;display:inline-block;text-decoration:none">{html.escape(label)}</a></p>'
        '<p style="font-size:12px">Automated account security message.</p></div></body></html>', subtype='html')
    return msg


def deliver(message, s):
    context = ssl.create_default_context()
    if s.smtp_mode == 'ssl':
        client = smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, timeout=10, context=context)
    else:
        client = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10)
    with client:
        client.ehlo()
        if s.smtp_mode == 'starttls':
            client.starttls(context=context)
            client.ehlo()
        if s.smtp_user:
            client.login(s.smtp_user, s.smtp_password.get_secret_value())
        client.send_message(message)


def process_next(session, settings=None, transport=deliver):
    s = settings or get_settings()
    if not mail_enabled(s):
        return False
    now = now_utc()
    row = session.scalar(select(EmailOutbox).where(
        EmailOutbox.status == 'pending', EmailOutbox.next_attempt_at <= now
    ).order_by(EmailOutbox.next_attempt_at).limit(1).with_for_update(skip_locked=True))
    if row is None:
        return False
    if row.expires_at <= now:
        row.status, row.last_error, row.encrypted_payload = 'failed', 'expired', None
        session.commit()
        return True
    row.attempts += 1
    try:
        payload = json.loads(Fernet(s.email_outbox_key.get_secret_value().encode()).decrypt(
            row.encrypted_payload.encode()))
        # Don't mail a replacement/expired action link after a newer request or successful consumption.
        action_hash = payload.get('action_hash')
        if action_hash:
            action = session.get(AccountAction, action_hash)
            if action is None or action.expires_at <= now:
                row.status, row.last_error, row.encrypted_payload = 'cancelled', 'stale_action', None
                session.commit()
                return True
        transport(build_message(row, payload, s), s)
    except (InvalidToken, ValueError, KeyError, TypeError, AttributeError):
        row.status, row.encrypted_payload, row.last_error = 'failed', None, 'invalid_payload'
        log.warning('Email job payload unavailable; verify outbox key and configuration')
    except (OSError, smtplib.SMTPException):
        row.last_error = 'transport_failure'
        if row.attempts >= MAX_ATTEMPTS:
            row.status, row.encrypted_payload = 'failed', None
        else:
            row.next_attempt_at = now + timedelta(seconds=min(60 * (2 ** (row.attempts-1)), 1800))
        log.warning('Email transport failed; retry policy applied')
    else:
        row.status, row.sent_at, row.last_error, row.encrypted_payload = 'sent', now, None, None
    session.commit()
    return True


def tick(settings=None):
    s = settings or get_settings()
    if not s.database_url:
        return 0
    with Session(get_engine()) as session:
        # Expiry maintenance limits retention, while preserving current account records.
        now = now_utc()
        for table in (AccountAction, OAuthAttempt, OAuthHandoff, LoginSession):
            session.execute(delete(table).where(table.expires_at < now))
        session.execute(delete(EmailOutbox).where(EmailOutbox.created_at < now - timedelta(days=30)))
        session.commit()
        sent = 0
        for _ in range(10):
            if not process_next(session,s):
                break
            sent += 1
    return sent


def main():
    parser = argparse.ArgumentParser(description='Process durable BizPilot email jobs')
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    while True:
        count = tick()
        if args.once:
            print(f'Processed {count} email jobs')
            return
        time.sleep(5)


if __name__ == '__main__':
    main()
