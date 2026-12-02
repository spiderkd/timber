# Hearth & Timber — Worldbuilding Notebook

A private writing workspace and worldbuilding notebook where journals, characters, places, factions, and research connect into living worlds. Write in a parchment-inspired Tiptap editor, follow UUID-stable page links, recover immutable revisions, track day-scoped character relationships, chat with your embedded canon, and run bounded public research without leaving the notebook.

Built with **Next.js 16, React 19, TypeScript, Tailwind CSS, Better Auth, FastAPI, SQLAlchemy, Alembic, PostgreSQL 17 (`pgvector`), and LangGraph**. **OpenAI** supplies text embeddings and structured synthesis, **Tavily** supplies public research sources, and **ImageKit** handles private uploaded images.

---

## Demo Walkthroughs

[![Watch the Hearth & Timber application walkthrough](docs/media/demo-preview.jpg)](docs/media/hearth-timber-demo.mp4)

- [Authenticated application walkthrough (2:43, MP4)](docs/media/hearth-timber-demo.mp4) — writing, canon embedding, research, and world tools inside a signed-in workspace.
- [Public sample-world interactive walkthrough (3:33, MP4)](e2e/hearth-timber-sample-demo.mp4) — automated Playwright + `agent-video-recorder` demo covering the `/demo` (`personal`) and `/demo/iron-ember` (`Iron & Ember`) sample workspaces, editor, and all tools.

<!-- When uploading to YouTube, you can replace the video targets above with the watch URLs while keeping the local thumbnail. -->

---

## Key Features

- **Connected Rich-Text Writing:** Worlds and typed entries (`journal`, `character`, `location`, `faction`, `magic_system`, `note`), Tiptap editor, serialized autosave, optimistic revision conflict detection, archive, diff comparison, and immutable revision restore.
- **UUID-Stable Links & Backlinks:** `[[` and inline entry links (`entry:<uuid>`) with hover previews, outgoing connections, and incoming backlinks that stay intact when pages are renamed.
- **Inline Images & Private Delivery:** Upload progress tracking, authenticated ImageKit proxy delivery, local imported Day One media isolation, and HTTPS image references.
- **Authentication (Better Auth):** Email/password accounts, verification and single-use password recovery emails, account settings, and optional explicit Google OAuth linking.
- **Worldbuilding Tools:** Daily writing goals & activity tracking, authored chronology events (`Timeline`), explicit relationships & family layout with cycle detection, and **Pattern Mirror** (descriptive recurring-word reflection with exact quotes—no creativity/personality scores).
- **Cited World Chat & Research Bridge:** Chat with currently embedded `Canon` entries using bounded follow-up context and clickable source citations (`Embed this` updates embeddings after edits); draft research questions privately and approve quick or deep Tavily web research with source-bound reports and uncertainty notes.
- **Durable Background Jobs:** PostgreSQL-backed LangGraph checkpoints (`AsyncPostgresSaver`), lease tokens, bounded retries, cancellation, and restart recovery via `commands.worker`.
- **Portability & Backups:** JSON/Markdown world exports, Day One ZIP import, and database backup/restore verification tooling (`scripts/backup-verify.ps1`).
- **Hearth & Timber UI:** Warm parchment reader, optional **Firelight** atmosphere toggle, reduced-motion support, and responsive navigation.

---

## Public Sample Worlds (No Sign-In Required)

| World | Route | Contents |
| --- | --- | --- |
| **personal** | `/demo` | 30 reading journals, 11 shelf notes, 9 curated research notes; 41 embedded pages and 71 chunks |
| **Iron & Ember** | `/demo/iron-ember` | Complete 30-day fantasy chronicle, 24 world notes, 5 curated historical research notes, 12 relationships across 64 day-scoped changes; 54 embedded pages and 88 chunks |

Suggested semantic questions replay precomputed OpenAI/`pgvector` searches with exact character offsets and cosine distances; custom visitor queries use in-tab text matching. Visitor edits and new drafts remain in the browser tab and reset on reload.

---

## Architecture Overview

| Component | Path | Responsibility |
| --- | --- | --- |
| **Next.js Frontend** | `nextjs-frontend/` | App Router UI, Better Auth routes/sessions, server actions, private media proxy, public `/demo` reader |
| **FastAPI Backend** | `fastapi_backend/` | Authenticated notebook, links, revisions, exports, attachments, and insights APIs |
| **Background Worker** | `fastapi_backend/commands/worker.py` | Long-running LangGraph worker for queued embeddings/analysis and Tavily research |
| **PostgreSQL + pgvector** | `db` (`pgvector/pgvector:pg17`) | Notebook tables, `embedding_chunks`, Better Auth `auth_*` tables, and LangGraph checkpoints |
| **SMTP** | `mailhog` (local) / Resend (prod) | Verification and password recovery emails sent by Better Auth |

---

## Run Locally (Docker Compose)

### Prerequisites
- Docker Desktop / Engine with Compose v2 supporting `!override`
- Python 3.12 (for `scripts/init-local.py`)
- Node.js 22, pnpm `10.7.1`, and `uv` (only needed when running services outside Docker)

### 1. Bootstrap Environment Files

```powershell
python scripts/init-local.py
```

This creates `fastapi_backend/.env` and `nextjs-frontend/.env.local` if missing while preserving existing files. **Before starting the frontend**, copy the server-only Better Auth settings from [`nextjs-frontend/.env.auth.example`](nextjs-frontend/.env.auth.example) into `nextjs-frontend/.env.local` and generate a random secret (at least 32 characters):

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### 2. Build, Migrate, and Start Services

The local override file (`docker-compose.journal-local.yml`) uses ports **3002** (frontend) and **8002** (backend) so it can coexist with other apps:

```powershell
# PowerShell helper for this session
function dc { docker compose -f docker-compose.yml -f docker-compose.journal-local.yml @args }

dc build backend frontend
dc up -d db db_test mailhog
dc run --rm --no-deps backend python -m alembic upgrade head
dc up -d backend frontend
```

*(On Docker Desktop for Windows, prefix `compose` with `--context desktop-linux` if your engine runs under that context.)*

### 3. Local URLs

| Service | Local URL |
| --- | --- |
| **App** | http://localhost:3002 |
| **Personal Public Sample** | http://localhost:3002/demo |
| **Iron & Ember Public Sample** | http://localhost:3002/demo/iron-ember |
| **Backend API Docs** | http://localhost:8002/docs |
| **Mailhog Inbox** | http://localhost:8025 |
| **PostgreSQL / Test DB** | `localhost:5434` / `localhost:5433` |

### 4. Optional AI Worker & Shutdown

Providers are optional for ordinary writing. Once OpenAI / Tavily keys are configured in `fastapi_backend/.env`, start the durable worker:

```powershell
dc --profile ai up -d --build worker
```

To stop services cleanly while preserving database volumes (avoid `down -v`):

```powershell
dc --profile ai stop worker frontend backend mailhog db_test db
```

See [docs/worldbuilding/self-hosting.md](docs/worldbuilding/self-hosting.md) for running outside Docker, backup verification, and restoration.

---

## Environment Variables

### Backend (`fastapi_backend/.env`)

| Variable | Purpose | Required |
| --- | --- | --- |
| `DATABASE_URL` | Async PostgreSQL connection (`postgresql+asyncpg://...`) | Yes |
| `TEST_DATABASE_URL` | Isolated test database URL (`postgresql+asyncpg://...`) | Tests |
| `ACCESS_SECRET_KEY`, `RESET_PASSWORD_SECRET_KEY`, `VERIFICATION_SECRET_KEY` | Backend token secrets (generated by `init-local.py`) | Yes |
| `AUTH_MODE` | Set to `better-auth` (uses Next.js Better Auth session validation) | Yes |
| `FRONTEND_URL` | Canonical frontend URL | Yes |
| `CORS_ORIGINS` | JSON array of allowed origins (e.g. `["https://your-app.vercel.app"]`) | Yes |
| `GENERATION_API_BASE_URL`, `GENERATION_API_KEY`, `GENERATION_MODEL` | OpenAI-compatible chat/synthesis provider | Optional |
| `EMBEDDING_API_KEY`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS` | Embeddings provider (defaults: `text-embedding-3-small`, `1536`) | Optional |
| `TAVILY_API_KEY` | Public web research provider | Optional |
| `IMAGEKIT_PRIVATE_KEY`, `IMAGEKIT_URL_ENDPOINT`, `IMAGEKIT_UPLOAD_FOLDER` | Private image upload and proxy delivery | Optional |
| `WORKER_POLL_SECONDS`, `LANGGRAPH_STRICT_MSGPACK` | Worker polling interval (`3`) and msgpack safety (`true`) | Worker |

### Frontend (`nextjs-frontend/.env.local`)

| Variable | Purpose | Required |
| --- | --- | --- |
| `API_BASE_URL` | Server-side FastAPI URL (`http://backend:8000` in Docker, `https://...` in prod) | Yes |
| `BETTER_AUTH_URL` | Browser-visible canonical app URL (`http://localhost:3002` or `https://...`) | Yes |
| `BETTER_AUTH_SECRET` | Stable random signing secret (32+ chars) | Yes |
| `AUTH_DATABASE_URL` | PostgreSQL connection for Better Auth (`postgresql://...`) | Yes |
| `AUTH_SMTP_HOST`, `AUTH_SMTP_PORT`, `AUTH_SMTP_SECURE`, `AUTH_SMTP_REQUIRE_TLS`, `AUTH_MAIL_FROM` | SMTP settings (`mailhog:1025` locally; e.g. Resend in production) | Yes |
| `AUTH_SMTP_USER`, `AUTH_SMTP_PASSWORD` | SMTP login credentials | Production |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Explicit Google OAuth linking | Optional |

---

## Testing & E2E Demo

```powershell
# Backend tests and lint (inside Docker)
dc up -d db_test
dc exec backend python -m pytest -q
dc exec backend ruff check app commands/worker.py commands/seed_demo.py

# Frontend tests, typecheck, and lint (inside Docker)
dc exec frontend pnpm test --runInBand
dc exec frontend pnpm exec tsc --noEmit
dc exec frontend pnpm lint
```

### Sample-World Playwright Demo Suite (`e2e/`)

An isolated Playwright suite in [`e2e/sample-world.spec.ts`](e2e/sample-world.spec.ts) exercises the `/demo` and `/demo/iron-ember` workspaces without touching private accounts or `/api/*` endpoints:

```powershell
Set-Location e2e
pnpm install
pnpm test              # Headless run against http://localhost:3002
pnpm test:headed       # Watch in visible Chrome
```

---

## Deploying to Production (Free-Tier Architecture)

Because the app requires **PostgreSQL + `pgvector`**, a **Next.js server runtime**, a **FastAPI API**, and a **long-running Python worker**, a backend serverless function alone will not run the worker. You can deploy the full stack for **\$0/month** across managed free tiers:

| Component | Free Host | Build / Start Command |
| --- | --- | --- |
| **PostgreSQL + pgvector** | [Neon](https://neon.tech) (or Supabase) | Enable `CREATE EXTENSION IF NOT EXISTS vector;` |
| **Next.js Frontend** | [Vercel](https://vercel.com) | Root: `nextjs-frontend` · Build: `pnpm build` · Start: `pnpm start` |
| **FastAPI Backend** | [Render](https://render.com) Web Service | Root: `fastapi_backend` · Build: `pip install uv && uv sync --frozen` · Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| **AI Worker** *(optional)* | [Render](https://render.com) Background Worker | Root: `fastapi_backend` · Build: `pip install uv && uv sync --frozen` · Start: `python -m commands.worker` |
| **SMTP Emails** | [Resend](https://resend.com) (3,000/mo free) | `smtp.resend.com`, port `587`, TLS required, user `resend` |
| **Image CDN** | [ImageKit](https://imagekit.io) (20 GB/mo free) | Private folder upload + authenticated backend proxy |

### Deployment Steps

1. **Database (Neon):** Create a project, run `CREATE EXTENSION IF NOT EXISTS vector;`, and copy the connection URI. Use `postgresql+asyncpg://...` for backend `DATABASE_URL` and `postgresql://...` for frontend `AUTH_DATABASE_URL` (with `?sslmode=require`).
2. **Apply Migrations Before Traffic:**
   ```powershell
   # Point DATABASE_URL to Neon
   cd fastapi_backend
   uv run alembic upgrade head
   ```
   ```powershell
   # Point AUTH_DATABASE_URL, BETTER_AUTH_SECRET, BETTER_AUTH_URL to Neon + prod URL
   cd nextjs-frontend
   pnpm exec tsx scripts/auth-migrate.ts
   ```
3. **Deploy Backend & Worker (Render):** Configure all `fastapi_backend/.env` variables in Render, setting `AUTH_MODE=better-auth`, `FRONTEND_URL=https://your-app.vercel.app`, and `CORS_ORIGINS=["https://your-app.vercel.app"]`.
4. **Deploy Frontend (Vercel):** Set Root Directory to `nextjs-frontend`, `NODE_ENV=production`, `API_BASE_URL=https://your-api.onrender.com`, `BETTER_AUTH_URL=https://your-app.vercel.app`, `BETTER_AUTH_SECRET`, `AUTH_DATABASE_URL`, and Resend `AUTH_SMTP_*` variables.
5. **If Enabling Google OAuth:** Add `https://your-app.vercel.app` as an Authorized JavaScript Origin and `https://your-app.vercel.app/api/auth/callback/google` as an Authorized Redirect URI in Google Cloud Console.

> [!NOTE]
> - `fastapi_backend/app/database.py` and `fastapi_backend/alembic_migrations/env.py` currently rebuild `DATABASE_URL` with `urlparse` without forwarding query parameters (`?ssl=...`). Before deploying to a TLS-required host such as Neon or Supabase, preserve query parameters (with `ssl=require` for `asyncpg`) or pass `connect_args={"ssl": "require"}` in `create_async_engine(...)`.
> - OpenAI and Tavily API usage is billed by those providers; leave their keys blank if you only need core writing, linking, revisions, exports, Explore, and Pattern Mirror. Render's free web service spins down after idle inactivity, causing a cold-start delay on the first request. See [docs/deployment.md](docs/deployment.md) for full production acceptance checks.

---

## Documentation

- [Documentation index](docs/README.md)
- [Architecture and engineering decisions](docs/worldbuilding/architecture.md)
- [Authentication and Google configuration](docs/worldbuilding/authentication.md)
- [Provider configuration and migration](docs/worldbuilding/provider-migration.md)
- [Feature walkthrough](docs/worldbuilding/walkthrough.md)
- [Testing and validation boundaries](docs/testing.md)
- [Deployment requirements](docs/deployment.md)
- [Public sample data and provenance](docs/samples/README.md)
- [Interview handbook — 220 questions](interview.md)
- [Changelog](CHANGELOG.md)

## Scope and Limitations

The local application and public samples are implemented and locally verified; no public deployment or successful remote CI run is claimed. Google OAuth requires configured credentials and a real consent/callback test. ImageKit configuration and contract tests do not establish a successful real upload. Production SMTP, cloud backup restoration, retrieval-quality evaluation, and operational monitoring need environment-specific verification.

Citation validation checks attribution and exact excerpts, not historical truth or semantic entailment. JSON exports contain media references, not hosted image bytes; JSON import and automated remote-media cleanup are not implemented. Real-time collaboration, a complete offline editor, and adaptive fantasy-story generation are outside the current implementation.

## Project Origin

Based on Vinta Software's Next.js–FastAPI template. Notebook, AI/research, Better Auth migration, private media, design, and sample-world features extend that foundation. The original license is retained in [LICENSE.txt](LICENSE.txt); upstream release history remains clearly identified in [CHANGELOG.md](CHANGELOG.md).
