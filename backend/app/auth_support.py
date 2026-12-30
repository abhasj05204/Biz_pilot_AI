"""Shared account primitives; deliberately not tied to request headers."""
import hashlib
from datetime import datetime, timezone
from email.headerregistry import Address
from email.errors import HeaderDefect
from urllib.parse import urlsplit


def now_utc():
    return datetime.now(timezone.utc)


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def normalize_email(value):
    if not isinstance(value, str):
        raise ValueError('Invalid email identifier')
    value = value.strip().lower()
    if len(value) > 254 or value.count('@') != 1 or not all(value.split('@')):
        raise ValueError('Invalid email identifier')
    if any(c.isspace() or ord(c) < 33 or ord(c) == 127 for c in value):
        raise ValueError('Invalid email identifier')
    return value


def delivery_email(value):
    # Accept exactly one canonical addr-spec, never an address list or display name.
    # Preserve the legacy identifier normalization for existing password accounts.
    value = normalize_email(value)
    try:
        address = Address(addr_spec=value)
    except (ValueError, HeaderDefect) as exc:
        raise ValueError('Invalid email address') from exc
    if address.addr_spec != value or not address.username or not address.domain:
        raise ValueError('Invalid email address')
    return value


def public_origin(settings):
    """Accept a configured HTTPS origin or local loopback HTTP, no path/credentials."""
    origin = settings.auth_public_origin.strip()
    if any(c.isspace() or ord(c)<33 or ord(c)==127 for c in origin):
        return None
    try:
        url = urlsplit(origin)
        _ = url.port
    except ValueError:
        return None
    if (not url.hostname or url.username or url.password or url.path not in ('', '/') or
            url.query or url.fragment or url.scheme not in ('https', 'http')):
        return None
    if url.scheme == 'http' and url.hostname not in ('localhost', '127.0.0.1', '::1'):
        return None
    return origin.rstrip('/')
