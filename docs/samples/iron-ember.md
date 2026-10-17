# Open sample world: Iron & Ember — complete Volume I

The Dragon-Chariot Chronicles is a thirty-day first-person fantasy journal by Caelan Ashbourne. The owner's supplied cast, outline and Covenant rules guided the story. The first five entries were published in the initial batch. After the owner requested completion, Days 6–30 were written sequentially in five more batches, with the continuity ledger updated between them.

## Published content

- **30 journals; 10,715 narrative words.** Every entry is 300–400 words, excluding titles, linked navigation and continuity metadata.
- **24 world notes:** ten characters/dragons, eight locations, two factions, one magic system, three equipment/system notes. Reference profiles summarize the whole published arc and are explicitly marked as containing spoilers.
- **12 relationships and 64 evidence-backed changes.** The day selector never shows a relationship change later than the selected day. Each change links an exact excerpt to its source journal.
- **Five curated research notes, five museum/heritage sources.** Victorian design, transport, heraldry, medieval dragon imagery and Welsh legend are distinguished from fictional applications. These remain curated research, not claimed Tavily runs.
- **54 embedded pages, 88 OpenAI chunks**, `text-embedding-3-small`, 1,536 dimensions in PostgreSQL/pgvector. Eight suggested questions replay real cached vector searches. Other guest questions are explicitly labelled as in-tab text matching; no public paid-provider endpoint is exposed.

## Reader

Open `/demo/iron-ember` or switch from personal in the public sidebar. The story starts at Day 1. Story Plan lists all thirty published chapters and reports that Volume I is complete. Calendar has thirty dates. World notes include the Hollow Aeries, Blackwater Bridge, palace, quarry shelter, Ors and Tomas. Relations offers a day selector and character filter. Pattern Mirror reflects the current journal text. Embeddings shows the recorded model, counts, page status and search distances.

Visitor edits and new drafts stay in the tab and reset on reload. They do not regenerate the authored continuity, relationship history or subsequent story. Cached passages are suppressed if their source text changes. Source profiles and continuity disclosures make their published-version scope explicit.

## Source files

- `fastapi_backend/commands/data/iron_ember/day-01.md` through `day-30.md`: individual narrative files.
- `continuity.md`: cumulative state after every day. It records knowledge limits, injuries, equipment custody/repairs, relationship progress, promises and the final resolution.
- `catalog.json`: profiles, historical sources/research and eight semantic questions.
- `relations.json`: day-scoped relationship changes with exact narrative quotations.
- `later-days.json`: location, tone and linked references for Days 6–30.
- `fastapi_backend/commands/data/build_iron_ember.py`: validates all thirty word counts, stable IDs, links, relationship chronology and quote offsets; builds the fixture, complete manuscript and six readable batches.
- `fastapi_backend/commands/seed_public_iron_ember.py`: scoped idempotent seed, revision-aware embeddings and vector-search cache.
- `nextjs-frontend/app/demo/iron-ember/world.json`: explicitly public completed snapshot, with no provider credentials, account records or raw vectors.
- `docs/samples/iron-ember-journal.md`: all thirty journals and cited research. `iron-ember-batch-01.md` through `iron-ember-batch-06.md` retain the six reading batches; `iron-ember-continuity.md` provides the ledger.

## Rebuild

```powershell
docker --context desktop-linux compose -f docker-compose.yml -f docker-compose.journal-local.yml exec -T backend python -m commands.data.build_iron_ember
docker --context desktop-linux compose -f docker-compose.yml -f docker-compose.journal-local.yml exec -T backend python -m commands.seed_public_iron_ember --embed
Copy-Item -LiteralPath local-shared-data/iron-ember-world.json -Destination nextjs-frontend/app/demo/iron-ember/world.json
Copy-Item -LiteralPath fastapi_backend/commands/data/iron_ember/journal.md -Destination docs/samples/iron-ember-journal.md
Copy-Item -LiteralPath fastapi_backend/commands/data/iron_ember/continuity.md -Destination docs/samples/iron-ember-continuity.md
Get-ChildItem -LiteralPath fastapi_backend/commands/data/iron_ember -Filter batch-*.md | ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination ('docs/samples/iron-ember-' + $_.Name) }
docker --context desktop-linux compose -f docker-compose.yml -f docker-compose.journal-local.yml restart frontend
```

`--embed` permits paid OpenAI requests for this explicitly public fixture. Identical, current chunks are reused. Without it, the seed updates rows but does not make provider calls, replace the published cache, or claim changed pages are embedded. The source fixture remains pending until successful embedding writes the completed snapshot.

The seed validates its reserved dataset/world identity and inactive owner. It refuses unrelated entry or research ownership, creates no login account and fabricates no human Activity. Revisions preserve the previous published profile versions. Existing personal and private worlds are outside the selected IDs and owner scope.

## Narrative limits and ending

The Covenant begins on Day 8, develops through trust and stops short of erasing either partner's will. Memories remain partial and are checked against records. The confiscated lance is explicitly released before reuse; damaged carriage parts require repairs. Veyrath's wing injury persists into the ending and changes later transport; Caelan's hand tremor remains. The emperor faces a public hearing, Alistair remains accountable, Elara acts independently, and romance remains a chosen possibility. The representative charter is provisional, with real relief and reform work still needed. Only one major continuation mystery is introduced at the end.

The thirty-day central story is complete. Adaptive generation and a second volume are outside this completed sample.

## Completion validation — 17 October 2026

- All 39 frontend tests pass with the completed fixture. Checks cover thirty 300–400-word narratives, the preceding-entry chain, 30 continuity versions, no unwritten entries, source/world isolation, real cached passages, all 64 relationship excerpts and day boundaries, and public-data privacy.
- TypeScript, targeted frontend ESLint and Ruff checks pass. Production build passes for `/demo` and `/demo/iron-ember`; the local frontend is restored on port 3002.
- Signed-out Playwright/Chrome passes all thirty journals, 24 reference pages, five attributed research notes, day/character relationship filters and later evidence navigation, 54 embedding rows/88 chunks, eight semantic examples, completed Story Plan/calendar, Pattern Mirror, desktop/mobile, world switching and local edit reset. No page errors or private API requests were observed. Screenshots were visually inspected. Browser plugin is unavailable; existing Playwright/Chrome was used.
- An initial development-browser pass was interrupted by a reload. The clean post-build pass completed successfully.
- Repeated seed: 54 fantasy entries, 71 revisions (including the preserved earlier reference versions), 88 embedding chunks, five research notes, 12 relationships and zero fabricated human Activity. Personal stays at 41 entries/71 chunks/nine research notes; all 46 other entries remain outside both public owners.
