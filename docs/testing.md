# Testing and validation

Use fictional/test data. Backend fixtures intentionally create and drop tables in `TEST_DATABASE_URL`; it must be a separate disposable database. Never point it at the notebook database. Provider fixtures clear credentials to prevent ordinary tests becoming paid external requests.

## Local commands

Use the `dc` helper from [local operation](worldbuilding/self-hosting.md), with the same Docker context as the running services:

```powershell
dc up -d db_test
dc exec backend python -m pytest -q
dc exec backend ruff check app commands/worker.py commands/seed_demo.py commands/data/build_iron_ember.py commands/seed_public_iron_ember.py
dc exec frontend pnpm test --runInBand
dc exec frontend pnpm exec tsc --noEmit
dc exec frontend pnpm lint
```

Backend tests include owner isolation, revision conflicts, links, restore, imports, provider contracts, Better Auth backend validation, research approval, evidence and workflow behavior. Frontend unit tests cover auth forms and public fixture invariants; they are not a full end-to-end test of every private UI flow.

To build while using the shared development `.next` directory, pause frontend development first, use production mode and restore the service afterward:

```powershell
dc stop frontend
try {
    dc run --rm --no-deps -e NODE_ENV=production frontend pnpm build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend production build failed' }
} finally {
    dc up -d frontend
}
```

The build needs the server-side auth variables described in [authentication](worldbuilding/authentication.md). A successful build is not a dependency audit. Run `pnpm audit` and `pnpm audit --prod` in the frontend environment and assess the current results; old dated advisory counts are not current security evidence.

## Browser acceptance

Verify signed-out access to both samples; navigation, content, link previews/backlinks, research references, cached semantic passages, relationship day filtering, calendar, complete story plan and local-edit reset. Check desktop and narrow mobile widths for overflow and application errors.

With a dedicated fictional account, verify registration/recovery/logout, real autosave/reload, concurrent edit handling, historical restore, inline images/movement, relationship/event edits, private media isolation and settings. With explicit provider permission, test an entry analysis, a source-cited answer and bounded topic research, including cancellation/retry and a stopped worker.

A real ImageKit upload/read-back, Google consent/callback and external SMTP delivery each require their actual configured service. Mocked provider contracts and public snapshot browsing do not establish them. Do not run paid smoke commands merely to check that configuration keys exist.

## Recorded local evidence

On 17 October 2026, the completed public-world work passed **39 frontend tests**, TypeScript, ESLint, Ruff and the frontend production build. Signed-out Playwright/Chrome checked all thirty fantasy journals, 24 references, relationship history, five research notes, eight semantic examples, 54 embedding rows, calendar, completion state, world switching and local-edit reset at 1440×1000 and 390×844. No page errors or private API requests were observed in the successful pass.

The provider-migration work separately recorded **49 passing backend tests**. That is historical local evidence, not a claim that the full backend suite is rerun by every documentation or sample-data change. Backup tooling has historical restore verification; a current full post-auth/media restore must be explicitly exercised before calling a deployment recoverable.

The completed sample seeds are idempotent and create no human writing Activity. Real public OpenAI vectors are stored: personal 41 pages/71 chunks; Iron & Ember 54 pages/88 chunks. Sample tests check dates, word counts, stable-world boundaries, exact quotation offsets, relationship chronology and absence of account/secrets/raw vectors in the snapshots.

## CI

`.github/workflows/ci.yml` defines provider-free PostgreSQL/pgvector, backend, generated-client, frontend and backup jobs. Remote CI has not been verified. The frontend job must receive the required Better Auth build environment and migration/schema support appropriate to its checks; copying the minimal `.env.example` alone does not provide these settings. Do not label the workflow green until it runs successfully in the target repository.

Keep database-changing test fixtures, opt-in provider smoke checks and production credentials separate. Report what was actually exercised rather than deriving reliability, retrieval quality or production load capacity from test counts.
