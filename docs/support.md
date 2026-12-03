# Troubleshooting

## App or database will not start

Use the `dc` helper from [local operation](worldbuilding/self-hosting.md) and inspect `dc ps` / `dc logs --tail 60 <service>`. Confirm Docker context and port availability. The local override uses 3002/8002; the database is on host 5434 and test database on 5433. Do not stop unrelated applications or erase volumes to clear an error.

## Frontend reports missing auth settings

The bootstrap preserves existing files. If Better Auth settings are missing in `.env.local`, copy them from `nextjs-frontend/.env.example`, generate a stable secret, match the app URL and restart the frontend. Notebook migrations must exist before `scripts/auth-migrate.ts` runs. See [authentication](worldbuilding/authentication.md).

## Email does not arrive

Local messages are in Mailhog at http://localhost:8025, not real inboxes. Auth mail uses the frontend `AUTH_SMTP_*` settings. For real delivery, check sender, credentials and correct TLS mode with the SMTP service.

## Jobs stay queued or fail

Start `dc --profile ai up -d worker`, inspect worker logs and confirm its database/provider configuration matches backend. A restart does not reload a Compose `env_file`; recreate backend/worker after edits. Do not repeatedly enqueue/retry paid work without reading its state. Missing provider keys, quota and stale revisions have distinct causes.

## Semantic results are absent

Make sure the intended entries were deliberately analyzed or re-embedded using the current OpenAI model/dimensions. Old/stale vectors are excluded; ordinary text search remains available. Public sample custom queries use text matching, and only suggested questions replay cached vector searches. This is labelled in the UI.

## Image upload or display fails

Check the private ImageKit key, standard HTTPS delivery endpoint, file type/signature and 10 MB limit. Click Upload after choosing the file. Transmission reaching 100% does not mean provider storage or notebook save completed. Use a fictional image to verify upload and authenticated read-back; never paste keys or signed URLs into a bug report. External HTTPS images depend on their original host and may be public there.

## Unsaved/conflicting writing

Retain or download the local draft, inspect the current stored revision, then resolve the conflict intentionally. A stale tab must not overwrite newer content. Reloading a public sample discards local experiments by design; use a private account for persistence.

## Sharing a reproducible issue

Record the route, action, expected/observed behavior and sanitized error type. Include versions and whether the worker/providers were enabled. Use fictional text/screenshots and never attach a full environment file, private export or database dump. There is no application-specific public issue tracker until its own repository is published.
