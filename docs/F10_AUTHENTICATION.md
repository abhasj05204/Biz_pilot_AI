# F10-D — Account security and integrations

## Current state and compatibility

The account migration is additive: `0005_account_security` preserves existing account IDs, password hashes, owned projects, and saved reports. An existing account can continue signing in with its email/password. Normal signup **does not issue a session**; the user returns to the sign-in page, then explicitly signs in. Sessions use random bearer tokens in frontend memory, hashes at rest, eight-hour expiry, and revocation on logout/password reset. Reloading requires another sign-in, as before. Google and Apple are optional, genuine OpenID Connect integrations; the API does not issue a session based on an arbitrary email from a browser.

Email/password verification and password recovery links use one-time, random, hashed tokens (24 hours for verification; 30 minutes for password reset) and are invalidated when replaced or used. Password reset revokes existing login sessions. Optional verification enforcement is **off by default** to avoid locking out existing accounts without working mail. Never turn it on until mail delivery and existing-account resend are verified. OAuth-only accounts use their external identity provider for recovery; a forgotten local password is not invented for them.

The account screen has accessible password reveal/mask toggles, provider controls, recovery forms, and a security panel showing verified-email and linked-provider state. A provider with missing credentials is visibly disabled. The API capability endpoint reports configuration status, not proof that credentials or mail will work live.

## Local setup

1. Keep existing `.env` in the repository root. **Do not overwrite an existing database password or delete a named volume.** Keep real keys and passwords in `.env` only; do not commit or share them. See `.env.example` for new optional values.
2. Set `BIZPILOT_AUTH_PUBLIC_ORIGIN=http://localhost:5173` and use precisely that URL in the browser for locally configured integrations. If using `http://127.0.0.1:5173`, use that exact value consistently instead. This is not the backend address, and must never have a path.
3. Run `docker compose up --build -d`. Compose applies Alembic on API startup; `/ready` stays unavailable if new security tables are missing.
4. Open `http://localhost:5173/api/v1/auth/capabilities` and confirm expected settings (all optional integrations default false). The public workspace and existing email/password sign-in work independently of optional integrations. To inspect migration state without exposing secrets: `docker compose exec api python -m alembic current`.

## Google sign-in

Use a Google OAuth **Web application** client from the owner's Google project and configure consent according to the intended users. Register the exact redirect URI with Google:

```
http://localhost:5173/api/v1/auth/oauth/google/callback
```

If a different approved origin is used, replace only the origin with that exact value. Add local values to the existing `.env`:

```dotenv
BIZPILOT_GOOGLE_CLIENT_ID=YOUR_WEB_CLIENT_ID
BIZPILOT_GOOGLE_CLIENT_SECRET=YOUR_SERVER_SECRET
```

Restart/recreate the API after editing configuration. Google callback uses authorization code, state, nonce, S256 PKCE, and server verification of signed provider ID tokens. Provider secrets, application bearer tokens, and identity payloads are never returned in callback redirect URLs. A first social sign-in can create a verified account if a signed verified email exists. Existing accounts match by provider + stable subject; email alone does not merge accounts. To link a provider to an existing account, sign in explicitly, open Account security, confirm the current password (or sign in freshly for an OAuth-only account), and choose the same verified email.

Official reference: https://developers.google.com/identity/openid-connect/openid-connect

## Sign in with Apple

Apple web sign-in requires an eligible developer account, configured Sign in with Apple App ID, Services ID, Team ID, Key ID, P-256 private key, and verified HTTPS domain. A localhost HTTP URL does not satisfy Apple web return-URL requirements and is intentionally disabled. The user has not approved purchasing any Apple membership or paid service. Enable only using credentials the project owner already has and an approved HTTPS site in the release phase.

Set the exact deployed frontend origin and register the return URL:

```
https://YOUR_APPROVED_DOMAIN/api/v1/auth/oauth/apple/callback
```

```dotenv
BIZPILOT_AUTH_PUBLIC_ORIGIN=https://YOUR_APPROVED_DOMAIN
BIZPILOT_APPLE_CLIENT_ID=YOUR_SERVICES_ID
BIZPILOT_APPLE_TEAM_ID=YOUR_TEAM_ID
BIZPILOT_APPLE_KEY_ID=YOUR_KEY_ID
BIZPILOT_APPLE_PRIVATE_KEY='-----BEGIN PRIVATE KEY-----\nYOUR_PRIVATE_KEY_CONTENT\n-----END PRIVATE KEY-----\n'
```

Use the actual PEM with newline escapes (or inject the multiline secret through an approved server-side mechanism); never place it in frontend code. The backend creates a short-lived ES256 client-secret JWT, performs Apple authorization code exchange, verifies RS256 signed identity tokens, and consumes browser-bound state. Apple sends a cross-site form POST, so its callback cookie is `SameSite=None; Secure`. Subsequent linked Apple sign-ins continue by stable subject, even if Apple omits the original name/email. The user's relay address is kept as provided; relay delivery requires the sender/domain to be registered with Apple, and Apple relay email may differ from an existing password-account email. Do not auto-link such accounts.

Official references: https://developer.apple.com/documentation/signinwithapplerestapi/request-an-authorization-to-the-sign-in-with-apple-server and https://developer.apple.com/documentation/SigninwithAppleRESTAPI/Generate-and-validate-tokens

## Email — account creation, login alert, verification and reset

The application supports an existing SMTP service with STARTTLS or implicit TLS. The owner must supply a verified sender and valid delivery credentials; no SMTP provider purchase or real email sending was performed during F10. Configure the sender's authentication and relay permissions with the chosen service. SMTP credentials are server-only.

Generate an independent Fernet key once after rebuilding with F10 dependencies:

```powershell
docker compose exec api python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Store it securely in `.env` and back it up with the server secret store. Do not regenerate on each restart, expose the terminal output, or rotate while encrypted mail is pending without a planned migration.

```dotenv
BIZPILOT_SMTP_HOST=YOUR_SMTP_HOST
BIZPILOT_SMTP_PORT=587
BIZPILOT_SMTP_MODE=starttls
BIZPILOT_SMTP_USER=YOUR_SMTP_USER
BIZPILOT_SMTP_PASSWORD=YOUR_SMTP_SECRET
BIZPILOT_SMTP_FROM=YOUR_VERIFIED_SENDER_EMAIL
BIZPILOT_EMAIL_OUTBOX_KEY=YOUR_STABLE_FERNET_KEY
BIZPILOT_EMAIL_WORKER_ENABLED=true
BIZPILOT_REQUIRE_VERIFIED_EMAIL=false
```

Use port 465 and `BIZPILOT_SMTP_MODE=ssl` for an SMTP provider requiring implicit TLS. Mail is disabled when configuration is incomplete or invalid. The signup/login transaction enqueues mail instead of waiting for network delivery. Notifications go to the registered email address. A login alert shows UTC time and the client-reported browser/device hint; it does not claim a verified device/geographic location. Email templates contain both plain text and HTML.

The durable PostgreSQL outbox uses unique event keys, encrypted payloads, row locks, deterministic Message-ID, bounded retries (up to five tries), and expiry. Sender failure does not block completed login/signup. A disabled integration avoids creating new jobs. Failed delivery does not count as sent. Pending work survives restart; a stale replacement/expired link does not send. Sent/failed jobs clear sensitive payloads and job metadata is removed after 30 days. An SMTP acknowledgment may be lost after delivery; exactly-once external delivery cannot be guaranteed. The worker runs inside the API by default, or can run separately with the API worker disabled:

```powershell
docker compose exec api python -m app.email_outbox --once
```

This prints a processed-job count, not recipient addresses or tokens. To review status without leaking addresses, use an aggregate count in a trusted database session:

```sql
SELECT status, kind, COUNT(*) FROM email_outbox GROUP BY status, kind;
```

Perform live validation by creating a dedicated test account, checking the welcome message, intentionally signing in, checking the login notification, verifying via its link, requesting a reset, and confirming the old password/session no longer work. Verify mail only on accounts you control. After normal mail and existing-account recovery are confirmed, the owner may opt in to `BIZPILOT_REQUIRE_VERIFIED_EMAIL=true`; users without verified email must first request a verification link.

## Verification and release limitations

The F10 test suite includes actual cryptographic signature/claim checks and PostgreSQL migrations, server-side Google/Apple flows with mocked provider responses, explicit linking/replay/cookie checks, and SMTP mock transport retry, encryption and action-token tests. Browser tests exercise the real local account flow, reveal toggles, disabled-provider states and account security. External Google/Apple credentials, provider enrollment, a live HTTPS Apple callback domain, and SMTP configuration were not supplied. Consequently real provider end-to-end sign-in and real delivered inbox email remain live acceptance checks, not passed tests. A local configured capability flag does not certify credential validity. Production deployment is still gated under F11.

Security boundaries: no bearer/provider token in redirect URLs, callback queries excluded from Uvicorn and Nginx access logging, callback redirects and sensitive API responses use no-store, auth validation errors redact submitted password/token inputs. Rate limiting is per API process as in the previous architecture; multi-instance shared/edge rate limits, HTTPS/secure deployment, external-provider credential rotation, reverse-proxy log redaction, monitoring and a tested deployment-specific CSP remain release-phase decisions. The current local architecture must not be exposed as a production deployment by simply changing its environment value.
