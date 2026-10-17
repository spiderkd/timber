# Deployment

No public deployment is configured or verified. The checked-in Compose files are local development settings; inherited Vercel files are templates, not a working deployment of this application. A backend HTTP function alone does not run the durable worker.

## Runtime components

| Component | Required behavior |
| --- | --- |
| Next.js | Server runtime for Better Auth, server actions, private-media routes and the writing UI |
| FastAPI | Authenticated notebook API with private network access to PostgreSQL |
| Worker | Long-running Python process for queued LangGraph analysis/research, with restarts and health observation |
| PostgreSQL | Persistent database with pgvector, notebook tables, Better Auth tables and worker checkpoints |
| SMTP | Real verified sender for account verification and recovery |
| Private media | Durable imported-file storage and separate provider retention for ImageKit assets |

Select a host able to run these components before choosing deployment commands. Database extension permissions, connection limits, TLS/pooling and worker lifetime must fit that environment. Keep backend and worker embedding settings identical.

## Configuration

Use private deployment secrets for backend database/provider settings and frontend Better Auth, SMTP and OAuth settings. The frontend `API_BASE_URL` is server-side; the browser-visible `BETTER_AUTH_URL` must be the canonical HTTPS app origin. Restrict CORS/trusted origins to intended URLs. Configure Google origins/callbacks for that exact origin if enabling Google.

Replace local database credentials, hosts and Mailhog. Use a stable random Better Auth secret and secure-cookie behavior appropriate to HTTPS. Store neither secrets nor personal data in the image, public build output, logs or repository. The default Dockerfile entrypoints run development servers/watchers and must be replaced for production.

## Build and migrate

Install pinned dependencies from lockfiles. Build the frontend with `NODE_ENV=production`; the local Compose default is `development`. Supply the required server-side Better Auth variables to the build environment. Start the built app with `pnpm start`, not the development watcher.

Apply Alembic migrations to the intended database before traffic. Run the additive frontend auth migration (`pnpm exec tsx scripts/auth-migrate.ts`) against that same database before accepting accounts. The app and Better Auth must share stable UUID owner identities. Initialize checkpoint storage as part of worker startup; do not run a credentialed `--once` worker as a supposedly side-effect-free health check.

The backend and worker need explicit production process commands rather than the development startup scripts. Define persistent storage, restart policy, health checks and logging in the host configuration. Do not expose the database publicly just because local Compose publishes a loopback port.

## Move the database

Take and verify a current database dump. Restore it into a new pgvector-enabled database, compare data, then switch backend, worker and auth connection settings together. Existing OpenAI vectors are portable when model and dimensions stay compatible; a cloud move alone does not require re-embedding.

Transfer private imported files separately and verify ImageKit retention/delivery. Pause writers/workers during cutover, preserve a rollback dump and keep the old source read-only until the new environment is checked. See [backup and restore](worldbuilding/self-hosting.md#backup-and-restore).

## Release acceptance

Verify registration/login, verification/recovery email, reset token reuse/expiry, logout/revocation, private-page/media isolation, autosave conflicts, image upload/read-back, a worker restart, real retrieval/research citations, exports and full restoration using fictional or explicitly consented data. Check both public sample routes at desktop/mobile sizes. Confirm generated API/client agreement and run the tests and dependency audit described in [testing](testing.md).

Remote CI execution, deployment, real OAuth, SMTP delivery and monitoring become verified only when exercised in that environment. Local builds and public sample snapshots do not establish production scale, availability, security certification or AI answer quality.
