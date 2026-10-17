# Notebook guide

Write within separate worlds, connect stable entry identities, and retain revision history as the notebook grows. Everyday writing, links, revision recovery, exports, Explore and Pattern Mirror work without AI credentials.

For setup, use [local operation](self-hosting.md) and [authentication](authentication.md). For OpenAI, Tavily and ImageKit, use [provider configuration](provider-migration.md). For how the features behave, use the [walkthrough](walkthrough.md).

The [architecture guide](architecture.md) explains owner-scoped data, opaque sessions, transactional saves, durable work and source-bound AI output. Public and private behavior differ deliberately: [public samples](../samples/README.md) load reviewed snapshots, while private accounts persist real edits and can opt into provider workflows.

Full recovery requires the database, imported private files and separate hosted-media retention. See [backup and restore](self-hosting.md#backup-and-restore). JSON exports are useful portable records, but a JSON importer is not implemented.
