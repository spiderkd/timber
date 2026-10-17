# Get started

Use the commands in [local operation](worldbuilding/self-hosting.md) for a complete installation. The canonical examples use the existing `docker-compose.journal-local.yml` override: app on 3002, API on 8002, PostgreSQL on 5434, test PostgreSQL on 5433 and Mailhog on 8025.

1. Start a Docker engine with Compose v2 supporting the override file's `!override` tag.
2. From the repository root, run `python scripts/init-local.py`. It creates missing environment files and preserves existing credentials.
3. Add the server-only Better Auth settings from `nextjs-frontend/.env.auth.example` to `.env.local`. Generate a private secret and match `BETTER_AUTH_URL` to the chosen app URL. Set local Mailhog values for verification and recovery email.
4. Build/start the databases and Mailhog, apply Alembic migrations, then start backend and frontend. The frontend startup migrates Better Auth tables after notebook tables exist.
5. Open http://localhost:3002/demo or http://localhost:3002/demo/iron-ember without an account. Register a separate private account for persistent writing.
6. Configure optional providers only when needed. Start the `ai` worker profile for queued analysis and research.

The public snapshots ship with the frontend. Browsing them does not require seeding the database or making provider calls. Seeding/rebuilding them is an explicit publication task documented in the [sample guides](samples/README.md).

Keep real `.env` files, credentials, database dumps, imported ZIPs and private photos outside version control. Do not replace an existing environment file with an example file while upgrading.
