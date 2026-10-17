# Architecture

```mermaid
flowchart LR
  Browser[Browser: editor and notebook tools] --> Next[Next.js: pages and server actions]
  Next --> Auth[Better Auth: opaque PostgreSQL sessions]
  Auth --> DB[(PostgreSQL + pgvector)]
  Next --> API[FastAPI: session and owner checks]
  API --> DB
  API --> Runs[Workflow run records]
  Runs --> Worker[Python LangGraph worker]
  Worker --> Checkpoints[(PostgreSQL checkpoints)]
  Worker --> DB
  Worker --> Embeddings[OpenAI embeddings]
  Worker --> Search[Tavily public research]
  Worker --> Generation[OpenAI-compatible structured generation]
  API --> Embeddings
  API --> Generation
  Next --> Media[Authenticated media proxy]
  Media --> API
  API --> ImageKit[Private ImageKit storage]
  API --> Files[Private imported-media files]
  Public[Public snapshot routes] --> Next
```

## Authentication and ownership

Better Auth owns account, verification, session and rate-limit tables in PostgreSQL. New email/password credentials use scrypt; migrated Argon2 credentials remain verifiable. Next.js validates the actual session in protected layouts, actions and private-media routes. The proxy's optimistic cookie check alone is not authorization.

Next.js forwards the request's opaque session to FastAPI through the server-side bridge. FastAPI independently resolves and validates that session and scopes queries to its owner. Owner/world checks apply to entries, research, workflows, relationships and images. The running Compose app selects Better Auth mode; legacy JWT routes are disabled in that mode. Some backend fixtures explicitly select legacy mode in their isolated test process.

Authorization is implemented in application queries, not PostgreSQL row-level security. A session lookup adds a database dependency but enables immediate logout/revocation and inactive-account checks. Google linking is explicit; matching email alone does not automatically merge journal owners. See [authentication](authentication.md).

## Writing and history

Entries store Tiptap JSON and derived plain text. Each update carries its expected revision. The database locks the entry, compares the revision and writes a new immutable revision within the same transaction. Serialized, debounced autosave and guarded entry transitions reduce overlapping writes. Conflicting or failed drafts remain available for download instead of silently replacing stored content.

Links are `entry:<UUID>` marks. Saving content validates targets within the world and atomically rebuilds the stored link set. Renames preserve identity; metadata-only updates preserve existing links. Restoring history creates a new revision and reconstructs links. The UI initially shows the latest five revisions, with controls for older history.

Positive word changes on human edits produce writing activity. Retrying identical saved content or restoring old words does not create new writing credit. Authored event dates belong to fictional chronology; they are not inferred from edit times. Public sample seeds create no human Activity records.

## Retrieval and analysis

The implemented embedding adapter calls OpenAI `text-embedding-3-small` at 1,536 dimensions. Chunks carry provider/model/dimensions, source revision, character offsets and stale state. The current splitter uses a roughly 1,200-character, word-boundary-aware budget without overlap; it is not token-aware semantic chunking.

Private retrieval filters by owner, world, active entry, current revision and embedding configuration. PostgreSQL text and vector ranks are combined by reciprocal rank fusion. Returned passages must match their source text. Missing providers retain text search, while absent evidence produces an explicit empty result. Similarity thresholds predate the provider migration and need an evaluation set before quality claims are made.

Analysis loads a revision, extracts terms/concepts, validates source evidence, embeds chunks and retrieves related entries before persisting suggestions. Generated extraction is optional; deterministic extraction remains available. Suggestions remain outside canon until accepted, and acceptance rechecks source/target revisions. Edits invalidate derived results; archives remove searchable chunks.

## Durable workflows

Workflow records have owner-scoped idempotency keys, exclusive leases, bounded retries, progress, cancellation and manual retry. PostgreSQL-backed LangGraph checkpoints support resuming work after interruption. Workers check for cancelled or superseded revisions before persisting results. Provider calls can be retried; the system does not promise exactly-once external side effects.

The worker is a separate long-running service. It is unnecessary for ordinary writing and public browsing, but queued private analysis/research will not progress while it is stopped.

## Research and generation boundaries

Research accepts an independent question with optional private passage association. Saving a draft makes no external request. Submission approves the visible question. Quick mode performs one search; deep mode can add up to three focused searches and gather at most 18 deduplicated sources.

Tavily receives the question/derived public queries. Research generation receives the question and public evidence, not the selected private passage or notebook archive. Source content is untrusted data, never executable instructions. A source-bound evidence catalogue lets the server resolve citations and exact quotations rather than trusting model-supplied URLs or quote text.

Reports distinguish claims, uncertainty and fictional applications, preserve retrieval dates/query trails and support in-app source reading and Markdown export. Citation validation checks attribution and exact excerpts; it does not prove factual accuracy or semantic entailment. World chat sends the question, bounded recent conversation and matching current canon passages to the generation provider; history is context rather than evidence. Retrieval requires current, nonstale embeddings matching the configured model and filters by owner, world, canon status and active entry. Marking canon queues embedding in the same database transaction as the saved revision; later edits require explicit re-embedding. The client chat is ephemeral, without a chat persistence table. Entry analysis also sends saved text when enabled. These are deliberate disclosures, described in [providers](provider-migration.md).

## Private images

The browser sends selected image bytes through an authenticated Next.js route. FastAPI checks ownership, size, metadata and file signature, then uploads into an owner-specific ImageKit path with private-file storage. Provider keys remain server-side. Browser upload progress measures transmission to the app; subsequent storage and attachment saving have separate states.

Stored editor references use an authenticated same-origin attachment URL. Each read checks ownership. FastAPI builds a short-lived signed ImageKit URL, fetches bounded bytes without following redirects and returns private/no-store and nosniff headers. Imported Day One images use the private filesystem instead. Arbitrary HTTPS references remain externally hosted links and do not acquire this private-delivery guarantee.

Removing an attachment record does not delete the remote ImageKit file. Orphan cleanup and remote-byte backup require a separate retention process. This is a single server-upload design, not direct browser-to-provider signed upload.

## Public worlds and recovery

The public routes load explicitly reviewed snapshots with inactive, dedicated seed owners. They contain no credentials, private account data or raw vectors. Recorded semantic examples replay real vector searches; custom visitor queries use labelled text matching. Local edits do not persist or trigger providers. World profiles summarize their published arc; relationship evidence can be filtered by story day. See [sample provenance](../samples/README.md).

Full recovery includes PostgreSQL notebook/auth/checkpoint tables, imported private files, environment secrets and separate hosted-media retention. The backup script verifies a dump by restoring to a generated temporary database and comparing public-table row counts/content hashes. JSON export is not a complete database/media recovery mechanism. See [operation](self-hosting.md).
