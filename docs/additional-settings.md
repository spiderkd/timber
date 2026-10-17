# Development commands

Use [local operation](worldbuilding/self-hosting.md) for the `dc` helper and environment setup. Use [testing](testing.md) for isolated databases and verification.

## API schema and generated client

Backend development startup emits OpenAPI into the shared directory; the frontend watcher regenerates its typed client. After changing routes or schemas, regenerate and review both sides:

```powershell
dc exec backend python -m commands.generate_openapi_schema
dc exec frontend pnpm generate-client
dc exec frontend pnpm exec tsc --noEmit
```

The schema command's destination follows `OPENAPI_OUTPUT_FILE`. In Compose it writes through the shared volume; the frontend must see the matching file/configuration. Avoid hand-editing generated client code as the source of a contract change.

## Dependency changes

Backend uses uv and its lockfile; frontend uses pnpm and its lockfile. Install with frozen lockfiles for reproducible checks. Synchronize a persistent backend development venv after dependency changes and rebuild the relevant images. Never mix regenerated dependency files with secrets or private imports in a commit.

## Documentation

The repository's Markdown guides can be read directly. `mkdocs.yml` builds a Material documentation site using the current project navigation. MkDocs Material is included in the backend project tooling. From `fastapi_backend`, use `uv run mkdocs build --strict -f ../mkdocs.yml` or `uv run mkdocs serve -f ../mkdocs.yml`. It builds documentation and is not part of notebook request handling. The site's title and navigation belong to this notebook, and no upstream analytics/repository destination is assumed.

Preserve template attribution in the root license/changelog when changing project documentation. Do not turn an old provider validation log into a current deployment claim.

