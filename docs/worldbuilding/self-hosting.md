# Local operation and self-hosting

Run commands from the repository root. The examples use PowerShell and the local override on ports 3002/8002. Docker/Compose runs the application dependencies; Python 3.12 runs the bootstrap. Running outside Docker additionally requires uv, Node.js 22 and pnpm 10.7.1.

## First setup

```powershell
python scripts/init-local.py
function dc { docker compose -f docker-compose.yml -f docker-compose.journal-local.yml @args }
```

The helper exists only in this shell session. On Docker Desktop for Windows, use `docker --context desktop-linux compose` inside it if your engine is on that context. Compose must support the override file's `!override` syntax.

The bootstrap creates missing environment files and preserves existing ones. It generates independent legacy backend secrets, **but does not add Better Auth configuration**. Add these server-only settings to `nextjs-frontend/.env.local` using `nextjs-frontend/.env.auth.example` as a reference:

```dotenv
BETTER_AUTH_URL=http://localhost:3002
BETTER_AUTH_SECRET=replace-with-your-generated-private-secret
AUTH_DATABASE_URL=postgresql://postgres:password@db:5432/mydatabase
AUTH_SMTP_HOST=mailhog
AUTH_SMTP_PORT=1025
AUTH_SMTP_SECURE=false
AUTH_SMTP_REQUIRE_TLS=false
AUTH_MAIL_FROM=Hearth & Timber <journal@localhost>
```

Generate the secret locally with `python -c "import secrets; print(secrets.token_urlsafe(48))"`, store it only in the private environment file, and keep it stable across restarts. The values above use development-only database credentials. Never copy them into a public deployment.

```powershell
dc build backend frontend
dc up -d db db_test mailhog
dc run --rm --no-deps backend python -m alembic upgrade head
dc up -d backend frontend
```

Migrate notebook tables before starting the frontend. Its startup runs the additive Better Auth migration and legacy credential import before launching Next.js. A normal private account can then be registered; no seeded login account is needed to view the public samples.

| Service | Local address |
| --- | --- |
| App | http://localhost:3002 |
| Personal public sample | http://localhost:3002/demo |
| Fantasy public sample | http://localhost:3002/demo/iron-ember |
| Backend API docs | http://localhost:8002/docs |
| Development email inbox | http://localhost:8025 |
| PostgreSQL / isolated tests | localhost:5434 / localhost:5433 |

Containers connect to PostgreSQL at `db:5432`, not the host port. The base Compose file without the override uses app/API ports 3000/8000. Use matching URLs, CORS and OAuth callbacks if you choose that setup.

## Daily startup and shutdown

```powershell
dc up -d db mailhog backend frontend
dc --profile ai up -d worker
dc ps
dc logs --tail 60 worker
```

The worker line is optional. Start it when using queued analysis or research. To stop this project:

```powershell
dc --profile ai stop worker frontend backend mailhog db_test db
```

Stop services by Compose name rather than killing every process on a port. `stop` preserves the database volume. Do not use `down -v` for routine shutdown: it removes persisted Docker volumes.

After backend/worker environment changes, recreate them to reload Compose's `env_file`:

```powershell
dc --profile ai up -d --force-recreate backend worker
```

After editing the frontend `.env.local`, restart its service. Keep `API_BASE_URL=http://backend:8000` inside Docker; it is a server-side internal address, while `BETTER_AUTH_URL` is the browser-visible app URL.

## Providers and background work

See [provider configuration](provider-migration.md) for OpenAI embeddings, generation, Tavily and ImageKit. Blank providers leave ordinary writing usable. Missing worker/provider configuration produces queued or failed workflows rather than silently completing them.

```powershell
dc --profile ai up -d --build worker
```

For a local worker outside Docker, run `uv run python -m commands.worker` in the backend directory. `--once` attempts one ready job and can initialize checkpoint storage; it can process queued data and is not a provider-free health check when real credentials are enabled.

Provider smoke checks are explicitly opt-in and can incur charges:

```powershell
dc exec backend python -m commands.validate_providers --live
# Bounded deep research instead:
dc exec backend python -m commands.validate_providers --live --deep
```

These use synthetic/public material. Do not run them as a routine startup step. The validation command does not validate a real ImageKit upload or Google OAuth callback.

## Run services outside Docker

Start `db`, `db_test` and `mailhog` with the helper. For host processes, use `localhost:5434` in the SQLAlchemy/Better Auth database URLs, `localhost` for SMTP, `http://localhost:8002` for frontend `API_BASE_URL`, and the app URL `http://localhost:3002`. Set backend `AUTH_MODE=better-auth`, `FRONTEND_URL` and restrictive `CORS_ORIGINS` accordingly.

```powershell
Set-Location fastapi_backend
uv sync --frozen --dev
uv run alembic upgrade head
uv run uvicorn app.main:app --host 127.0.0.1 --port 8002
```

In another shell:

```powershell
Set-Location nextjs-frontend
pnpm install --frozen-lockfile
pnpm exec tsx scripts/auth-migrate.ts
pnpm dev --port 3002
```

Do not reuse a container-only `db` or `backend` hostname from a host process.

## Backup and restore

Pause writes and the worker while verifying a backup. Run the existing script from the repository root using the Docker context containing the database:

```powershell
./scripts/backup-verify.ps1
```

If needed, set `DOCKER_CONTEXT` in this shell before running it. The script uses the base project's `db` service; the local override changes app ports, not its database identity. It writes a custom-format dump under `backups/`, restores to a uniquely named temporary database, compares every public-table count/content hash and removes only that temporary database. Keep the dump off-device in protected storage.

Restore into a **new database** first:

```powershell
dc cp ./backups/notebook-TIMESTAMP.dump db:/tmp/notebook.dump
dc exec db createdb -U postgres notebook_restored
dc exec db pg_restore -U postgres -d notebook_restored --exit-on-error --no-owner /tmp/notebook.dump
```

Inspect the restored database before changing connections. Both backend/worker SQLAlchemy URLs and the frontend Better Auth database URL must point at the restored database. Compose's inline database settings override backend `env_file` values; change the appropriate deployment/Compose settings too.

Back up `fastapi_backend/private-data/` separately for imported photos and archives. Preserve provider-hosted media with a separate retention/export process; database dumps and JSON exports contain references, not those image bytes. Back up private configuration, including the stable auth secret, securely. Do not assume a previously verified database restore proves that all current auth tables or external photos have been restored; validate the current complete set.

## Production

The committed Compose stack has hot reload, local Mailhog and development credentials. Use the [deployment guide](../deployment.md) to define a real production environment. No hosting provider or production deployment is assumed by these local instructions.
