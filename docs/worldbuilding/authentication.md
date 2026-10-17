# Authentication

The app uses Better Auth with opaque PostgreSQL-backed sessions. Email/password, verification email, recovery/reset, profile settings and explicit Google linking are implemented. Next.js validates protected operations, and FastAPI independently checks the same session and notebook owner. The running Compose backend selects `AUTH_MODE=better-auth`, disabling legacy login/reset/user-edit routes.

## Configure local auth

Add settings from `nextjs-frontend/.env.auth.example` to `.env.local`. The general bootstrap does not add them automatically. For the documented Docker override:

| Setting | Local purpose/value |
| --- | --- |
| `BETTER_AUTH_URL` | `http://localhost:3002`, the browser-visible canonical app origin |
| `BETTER_AUTH_SECRET` | A private generated secret of at least 32 characters; keep stable |
| `AUTH_DATABASE_URL` | `postgresql://postgres:password@db:5432/mydatabase` inside Docker |
| `AUTH_SMTP_HOST` / `AUTH_SMTP_PORT` | `mailhog` / `1025` inside Docker |
| `AUTH_SMTP_SECURE` / `AUTH_SMTP_REQUIRE_TLS` | `false` for local Mailhog only |
| `AUTH_MAIL_FROM` | A local sender such as `Hearth & Timber <journal@localhost>` |

Set `AUTH_SMTP_USER`/`AUTH_SMTP_PASSWORD` when the SMTP service requires authentication. Outside Docker, replace the container database/mail hosts with localhost and the documented published ports. Restart the frontend after changing `.env.local`.

The frontend startup runs `pnpm exec tsx scripts/auth-migrate.ts` before the development server. Apply notebook Alembic migrations first. The auth migration creates/adds `auth_*` schema and imports unmigrated Argon2 credentials while preserving owner UUIDs. It refuses ambiguous email/ID conflicts rather than silently merging owners. Alembic excludes the Better Auth tables from autogeneration.

## Email/password and recovery

New passwords use Better Auth's scrypt implementation; migrated Argon2 hashes remain supported. The configured password length is 8–128 characters. Registration sends a verification link. The current email/password configuration does not require verified email for sign-in; sending verification is not the same as enforcing it.

Recovery uses a non-enumerating response. Reset tokens are single-use and expire; a successful reset revokes sessions. Logout deletes the database session. Inactive backend accounts cannot create valid app sessions. A cookie's existence alone does not authorize notebook access.

Local emails are available at http://localhost:8025 and do not reach external inboxes. Real delivery requires production SMTP settings, correct TLS mode and an authorized sender. Do not claim real inbox delivery from a Mailhog test.

## Google OAuth and linking

Create a Google web application client and configure it for the chosen origin. For the local override, use:

- Origin: `http://localhost:3002`
- Callback: `http://localhost:3002/api/auth/callback/google`
- Frontend server settings: `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`

Keep both values server-side. Use the exact configured host/port consistently. If the consent app is restricted to test users, the signing-in account must be allowed there. Restart the frontend after editing settings. Production must use its own HTTPS origin/callback configuration.

Google is unavailable in the UI until both settings exist. A configured client is not a verified consent/callback flow; that needs a real end-to-end test. Existing writers should sign in first and use **Settings → Google account → Connect Google**. Implicit same-email merging is disabled and different-email linking is disallowed. New Google signup creates a separate owner rather than granting access to existing journals.

## Data preservation and recovery

Existing notebook UUIDs, ownership, preferences and media references are preserved during auth migration. The old JWT `accessToken` cookie is not accepted in Better Auth mode; sign in again. Some backend tests explicitly use legacy mode in their own isolated process; that does not enable those routes in the running app.

Back up the database including `auth_*` tables, the stable auth secret and imported `private-data/` files. OAuth token encryption also depends on preserving the auth secret. Follow [backup and restore](self-hosting.md#backup-and-restore) and validate the current complete schema before switching environments.

Source references: frontend `lib/auth.ts`, `lib/auth-session.ts`, `lib/auth-email.ts`, `scripts/auth-migrate.ts`, and backend `app/users.py`. Configuration does not establish production TLS, external email delivery or successful Google authorization.
