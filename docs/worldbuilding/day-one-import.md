# Day One journal import

The importer creates a separate account and Journal world from a Day One ZIP. It preserves supported formatting, inline photos, original timestamps and source metadata such as tags, starred/pinned status and timezone. It retains the source archive for recovery. Importing does not queue AI analysis or call providers.

## Import locally

Keep the ZIP in a private mounted directory, for example `fastapi_backend/private-data/imports/dayone.zip`. Use a distinct account email and the `dc` helper from [local operation](self-hosting.md):

```powershell
dc exec backend python -m commands.import_dayone /app/private-data/imports/dayone.zip --email unique-test@example.com
dc exec frontend pnpm exec tsx scripts/auth-migrate.ts
```

The second command adds the newly imported legacy credential to Better Auth without changing the journal owner UUID. It is also performed on frontend startup. Outside Docker, use `uv run python -m commands.import_dayone <ZIP-path> --email <unique-email>` from the backend environment, then run the auth migration with the frontend's correct database settings.

The importer reports counts/private file locations. Its generated password is written under `PRIVATE_DATA_DIR/<user-id>/test-account.txt`, not printed. Read that private credential locally and sign in as the imported account. Repeating the same archive/email is idempotent; a different archive cannot silently overwrite that account.

## Privacy and recovery

Imported photos are served through owner-authenticated backend/Next.js routes, not static public assets. Keep imported archives, credentials, pictures, exports, screenshots and backups outside Git and public demos. The shared directory used to publish sample snapshots is not a place to assemble private exports for publication.

Back up both PostgreSQL and `fastapi_backend/private-data/`; database references alone cannot recover imported image bytes or the retained ZIP. Keep a separate hosted-media strategy for ImageKit. See [backup and restore](self-hosting.md#backup-and-restore).

Review provider disclosure before deliberately analyzing imported entries. Merely importing or reading them does not grant permission to send their text to an AI provider.
