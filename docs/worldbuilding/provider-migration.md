# Provider configuration and vector migration

Current implementations: **OpenAI text embeddings**, an **OpenAI-compatible generation endpoint**, **Tavily public research**, and **private ImageKit uploads**. All are optional for ordinary notebook writing. Secrets belong in ignored environment files or a deployment secret store, never `NEXT_PUBLIC_*` variables or published samples.

## Backend settings

Set the integrations you need in `fastapi_backend/.env`:

```dotenv
EMBEDDING_API_KEY=your-openai-api-key
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIMENSIONS=1536

GENERATION_API_BASE_URL=https://api.openai.com/v1
GENERATION_API_KEY=your-generation-provider-key
GENERATION_MODEL=your-provider-supported-model

TAVILY_API_KEY=your-tavily-key

IMAGEKIT_PRIVATE_KEY=your-imagekit-private-key
IMAGEKIT_URL_ENDPOINT=https://ik.imagekit.io/your-imagekit-id
IMAGEKIT_UPLOAD_FOLDER=worldbuilding-notebook
```

`EMBEDDING_API_KEY` can be omitted when `GENERATION_API_KEY` is also a working OpenAI key. This fallback does not make another provider's compatible generation key valid for OpenAI embeddings: the embedding endpoint is OpenAI's HTTPS API, independently of the generation base URL. No special embedding-only key type is required.

Generation requires the base URL, key and model, and uses structured Chat Completions responses. Choose an available model that supports the required strict JSON schema. The app does not silently substitute a model. The current completion budget is 12,000 tokens, including reasoning tokens where applicable; this is an output budget, not a quality or cost guarantee.

The backend accepts the standard HTTPS `ik.imagekit.io` endpoint for private delivery, not arbitrary custom delivery domains. ImageKit's private server key is used directly; no public browser key is required by this design. Never prefix the stored key with `Basic`.

## Enable and reload

Use the helper defined in [local operation](self-hosting.md):

```powershell
dc --profile ai up -d --build --force-recreate backend worker
dc restart frontend
```

Recreation reloads the backend/worker's Compose `env_file`; restart alone does not. Frontend auth settings are read from `.env.local` and need a frontend restart. If the backend's persistent development venv predates changed dependencies, synchronize it with `uv sync --frozen --dev` inside the backend container.

## What leaves the notebook

| Action | Provider disclosure |
| --- | --- |
| Write, link, restore, export, Explore or Pattern Mirror | No model request required |
| Analyze a saved entry / re-embed a world | Saved entry text goes to OpenAI embeddings; configured concept generation also receives its analysis text |
| Retrieve semantic passages | Query embedding goes to OpenAI; ranking/filtering runs in PostgreSQL |
| Answer with citations | Matching notebook passages go to generation after the explicit action |
| Save a research draft | No external request |
| Submit a research question | Approved question and derived public queries go to Tavily; question/public evidence go to generation |
| Upload image | Selected bytes go through the authenticated app to private ImageKit storage |
| Browse public samples | Recorded results and local text matching; no live provider request |

Marking a nonempty entry Canon automatically queues its saved text for OpenAI embedding when configured; subsequent edits require **Embed this**. World chat sends matching current canon passages plus the question and recent conversation to generation.

Research does not send the selected private passage or full notebook archive. That guarantee is specific to the research path; entry analysis and cited notebook answers intentionally operate on notebook text. Public source material is untrusted evidence, not instructions for the worker.

## Embeddings and model changes

Each stored chunk records provider, model, dimensions, revision and exact source offsets. Retrieval excludes mismatched, archived and stale records. Use **Embed this** beside JSON/Markdown on each canon entry when changing configuration (the world re-embedding API remains available); this deliberately sends the saved text to the configured provider. Text search remains available before new vectors exist.

The current adapter supports OpenAI; a replaceable interface is not a claim that several adapters are implemented. Existing 0.45/0.35 cosine thresholds predate the switch and need evaluation with representative queries. No HNSW index, measured retrieval benchmark or zero-hallucination guarantee is claimed.

The `20261017_openai_imagekit` migration removes legacy Gemini chunks, invalidates pending connection suggestions and cancels legacy analysis/checkpoints. Authored entries/revisions, accepted relationships, accounts, attachments and research reports remain. It does not automatically analyze private journals. Downgrade cannot reconstruct removed vectors; retain a pre-migration database backup if that rollback is needed.

## Image upload and delivery

Choose a PNG, JPEG, GIF or WebP up to 10 MB, then click **Upload image**. Browser progress measures transfer to the app; storage and attachment saving have separate statuses. File selection alone does not transmit bytes. The app validates session/origin, ownership, size, metadata and image signature before saving a private ImageKit asset under an owner-specific random path.

The editor stores a stable `/api/attachments/<UUID>/content` reference. Every read checks its owner, signs a short-lived ImageKit URL server-side, fetches bounded bytes without redirects and returns private/no-store and nosniff headers. Imported local images use the private filesystem path instead. An externally supplied HTTPS image reference can still be public at its source.

ImageKit named transformations have separate provider access rules; the app does not generate public transformed alternatives. Removing the notebook attachment does not remove the remote asset. Failed post-upload saves can leave orphaned assets. Media retention/cleanup and image-byte backups remain separate from database export.

Existing external Cloudinary references can remain readable; their remote assets are not migrated or deleted automatically. New uploads use ImageKit. No Gemini adapter or Cloudinary upload implementation should be described as the current provider path.

## Validation boundaries

Offline tests cover OpenAI vector ordering, dimensions, normalization and errors, plus ImageKit ownership, private parameters, proxy delivery and unsafe metadata. Real OpenAI embeddings have been stored for both public samples. ImageKit credentials being present is not proof of a successful real upload/read-back; verify that separately using fictional media. Generation/Tavily have public-data live validation history; run opt-in smoke checks when changing their configuration.

The full sample collection holds 41 personal pages/71 chunks and 54 fantasy pages/88 chunks, in separate world/owner scopes. Eight suggested queries per world replay actual cached vector searches; arbitrary public questions use labelled text matching. See [sample documentation](../samples/README.md).
