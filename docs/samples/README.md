# Public sample worlds

The public reader provides two separate fictional/curated datasets. It never selects a private account for publication. Samples are usable without sign-in, a worker or live provider calls.

| World | Route | Published material | Recorded embeddings |
| --- | --- | --- | --- |
| personal | `/demo` | 30 reading journals, 11 shelf notes, nine curated research notes with 12 review/essay sources | 41 pages, 71 chunks, eight semantic examples |
| Iron & Ember | `/demo/iron-ember` | Complete 30-day fantasy journal, 24 world notes, five historical research notes, 12 relationships/64 changes | 54 pages, 88 chunks, eight semantic examples |

Both datasets use OpenAI `text-embedding-3-small`, 1,536 dimensions, stored in PostgreSQL/pgvector before publication. Suggested questions replay actual cached vector searches with exact excerpts/offsets and distances. Custom guest questions use clearly labelled text matching. The status describes the recorded snapshot, not a live database health check. Raw vectors, accounts and credentials are not published.

## Read and explore

- [personal: complete journals and bibliography](personal-journal.md).
- [Iron & Ember: complete story and research](iron-ember-journal.md), [world/data guide](iron-ember.md), [continuity](iron-ember-continuity.md).
- Fantasy reading batches: [1](iron-ember-batch-01.md), [2](iron-ember-batch-02.md), [3](iron-ember-batch-03.md), [4](iron-ember-batch-04.md), [5](iron-ember-batch-05.md), [6](iron-ember-batch-06.md).

World switching, page links/previews, backlinks, Research, Embeddings, Explore, Relations and Pattern Mirror work in the public reader. Fantasy Relations filters its evidence by selected day; reference profiles summarize the whole completed arc and contain spoilers. Calendar and Story Plan distinguish authored story chronology from actual human activity.

Visitor edits/new drafts stay in the tab and reset on reload. They do not update the shared database, regenerate continuity/relationship history or call a provider. Local text edits invalidate matching published passages/status rather than pretending new text was embedded.

## Provenance

Personal follows supplied reading/viewing preferences. Its dates and first-person narration are fictional, not claims about the owner's real life. Linked reviews inform attributed context. External Unsplash photos are illustrative and retain credits; they are not book covers, film stills or personal photographs. Remote image availability depends on the original host.

Iron & Ember follows the owner's world bible and thirty-day outline. It was written in six sequential five-entry batches, with state recorded after each day. Historical notes cite specific museum/heritage sources and distinguish British/Welsh examples from an unsupported generalization about all Europe. The steampunk city, dragon biology, Covenant and political story are fictional.

Neither world's research notes are represented as reports run through the app's Tavily graph. No full review article or book passage is copied into the public fixture. The fantasy manuscript is original AI-written sample content. See each note's sources and limits.

## Reserved dataset boundary

Seed scripts use deterministic fixture IDs and separate inactive owners with no login account. They refuse conflicting ownership and embed only the explicit sample IDs. They do not queue private journals or fabricate human Activity. Their source JSON remains pending until a successful embedding step produces the completed publication snapshot.

## Rebuild personal

Use the `dc` helper from [local operation](../worldbuilding/self-hosting.md):

```powershell
dc exec backend python -m commands.data.build_personal
dc exec backend python -m commands.seed_public_personal --embed
Copy-Item -LiteralPath local-shared-data/personal-world.json -Destination nextjs-frontend/app/demo/personal-world.json
dc exec backend python -m commands.data.export_personal
Copy-Item -LiteralPath local-shared-data/personal-journal.md -Destination docs/samples/personal-journal.md
dc restart frontend
```

The personal source is `fastapi_backend/commands/data/journals.md` and `catalog.json`. Rebuilding fantasy uses its own day files, catalogue, relations and builder; see the [fantasy guide](iron-ember.md#rebuild).

`--embed` deliberately permits paid public-text/query requests; matching chunks are reused, but query embeddings may be requested again. Without it, seeding makes no embedding request and does not replace the completed public snapshot. Copying a snapshot into frontend source is an explicit publication step; never substitute an arbitrary private-world export.

Before publication, validate source links, exact offsets, chronology, privacy and guest browsing. Database migration to a cloud host retains compatible vectors; the snapshots travel with the frontend build. Current validation and environment-specific limits are in [testing](../testing.md).
