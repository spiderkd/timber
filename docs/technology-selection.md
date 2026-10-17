# Technology choices

| Technology | Role and trade-off |
| --- | --- |
| Next.js / React / TypeScript | Stateful writing UI, server actions and authenticated routes; server/client boundaries and hydration need explicit testing |
| Tiptap | Structured rich text and stable UUID marks; plain text must remain consistent with saved document JSON |
| FastAPI / Pydantic / generated OpenAPI client | Validated typed API contracts; generated artifacts must match route/schema changes |
| SQLAlchemy / Alembic | Transactional persistence and explicit additive migrations |
| PostgreSQL / pgvector | Notebook, sessions, jobs, checkpoints and vectors share one durable store; authorization is query-scoped, not RLS |
| Better Auth | Opaque sessions, email/password recovery and optional Google linking; adds database and SMTP dependencies |
| LangGraph / Python worker | Checkpointed multi-stage analysis/research; does not guarantee exactly-once provider side effects |
| OpenAI embeddings | Implemented semantic representation, with model/dimension/revision tracking and re-indexing requirements |
| OpenAI-compatible structured generation | Concepts and cited synthesis; schema/quote checks do not establish factual truth |
| Tavily | Bounded public search/source collection; coverage and content quality still need scrutiny |
| ImageKit | Private server-upload and signed delivery behind owner checks; hosted-byte retention remains separate |
| Docker / Compose | Reproducible local services and isolated test database; development configuration is not a production deployment |
| Mailhog | Local verification/reset email inspection; not external inbox delivery |

The project extends Vinta Software's Next.js–FastAPI template. The notebook data model, writing/recovery flows, durable AI/research, Better Auth migration, private media and sample datasets are application work built on that foundation. See [architecture](worldbuilding/architecture.md) for the actual data paths and trust boundaries.
