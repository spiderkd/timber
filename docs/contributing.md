# Contributing and maintaining

Start with [local setup](worldbuilding/self-hosting.md), [architecture](worldbuilding/architecture.md) and [testing](testing.md). This repository extends a template; upstream template issue trackers are not this application's support channel. No application repository URL is assumed before publication.

Use separate fictional accounts/worlds for demonstrations. Keep credentials, private journals, imported archives/photos, dumps and provider payloads out of source control, logs and screenshots. Every private API operation must preserve owner/world boundaries.

For API changes, update schemas, regenerate OpenAPI/client code and run the relevant backend/frontend checks. Persistence changes need explicit migrations and consideration of existing entries, revisions, sessions, checkpoints and media. Do not silently replace the current database or reuse the private database as a test target.

Changes to AI inputs or disclosure require reviewing which notebook text leaves the app. Preserve source-exact evidence, stale-revision filtering, explicit suggestion acceptance and the distinction between attributed research and authored fiction.

Public sample changes are publication steps: update source files/continuity, validate evidence and privacy, seed only the reserved fixture, deliberately embed if needed, then copy the reviewed completed snapshot. Do not export a private owner into a public route. See [samples](samples/README.md).

Describe the user-visible change, relevant trade-offs, exact validation and remaining environment-specific limits. Update the appropriate guide instead of creating another dated plan/status document.
