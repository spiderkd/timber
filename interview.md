# Hearth & Timber — Project Interview Handbook

Reviewed against the current project code on **17 October 2026**. This is a broad bank of **220 interview questions with answer notes**, follow-ups, practical exercises, and honest implementation limits. No finite list covers every possible interview question; this covers the major directions an interviewer can take from this project.

Use the answers as rehearsal notes, not a script. Explain the code you understand, show the relevant implementation, and distinguish **implemented**, **locally verified**, and **proposed** behavior. Do not invent production traffic, team history, performance measurements, or personal experiences.

## How to use this handbook

- **First preparation session:** read questions 001–020, 051–070, 091–110, 141–170, and 211–220.
- **Frontend interviews:** emphasize 021–040, 061–090, and 191–200.
- **Backend interviews:** emphasize 041–060, 091–140, and 171–210.
- **AI interviews:** emphasize 141–180, then discuss evaluation and privacy in 181–190.
- **System design interviews:** start with the architecture below, then walk through failure cases and scaling alternatives.
- For each answer, practice a short explanation, a concrete example, a trade-off, and a limitation. The code paths in this document are relative to this file in the project root.

## Current implementation and evidence boundaries

| Area | What can be explained as implemented | Boundary to acknowledge |
| --- | --- | --- |
| Writing | Rich text, autosave, revisions, worlds, entry types, links, events, activity, goals | No real-time collaborative editor or complete offline mode |
| Authentication | Better Auth, database sessions, email/password, verification, reset, explicit Google linking | Real Google authorization awaits credentials; local email uses Mailhog |
| Private ownership | Authenticated API access, owner/world filtering, private imported-photo route | Application authorization, not PostgreSQL row-level security |
| AI | OpenAI embeddings, hybrid retrieval, structured generation, evidence checks, durable workflows | Citation validation does not prove factual truth |
| Public research | Tavily search, bounded follow-up searches, cited reports, source reader | Bounded research, not exhaustive autonomous investigation |
| Images | URL attachments, private ImageKit server uploads, owner-authenticated delivery, progress and movable editor blocks | Credentials/contracts do not establish a successful real upload; remote cleanup and media-byte backup are separate |
| Operations | Local Compose, migrations, tests, build checks, backup verification tooling, CI configuration | No verified public production deployment or remote CI execution; post-authentication full restore still needs validation |

**Current reference:** [Architecture](docs/worldbuilding/architecture.md), [authentication](docs/worldbuilding/authentication.md), [providers](docs/worldbuilding/provider-migration.md), and [testing](docs/testing.md) describe the running implementation and evidence limits. Legacy JWT test fixtures are not proof of the running authentication mode. The public samples replay recorded semantic searches; live private workflows are separate.

## Architecture to draw in an interview

```mermaid
flowchart TD
    Browser[Browser: editor and notebook UI] --> Next[Next.js: pages, server actions, auth routes]
    Next --> Auth[Better Auth: opaque database sessions]
    Auth --> PG[(PostgreSQL + pgvector)]
    Next -->|Server-side session bridge| API[FastAPI: ownership, validation, notebook API]
    API --> PG
    API -->|Queue workflow record| PG
    Worker[Python worker + LangGraph checkpoints] --> PG
    Worker --> Embedding[OpenAI embeddings: 1536 dimensions]
    Worker --> Generation[OpenAI-compatible generation]
    Worker --> Search[Tavily public search]
    API -->|Interactive retrieval and answers| Embedding
    API -->|Interactive answers| Generation
    Browser -->|Authenticated upload| Next
    API --> ImageKit[Private ImageKit upload and signed delivery]
    API --> Private[Private imported-media filesystem]
```

The diagram represents trust boundaries and data flow, not separate independently deployed microservices for every box. Interactive notebook answers run through API calls; research and entry analysis use the background worker.

## 1. Project explanation and product decisions

### Q001. What does this project do?

Hearth & Timber is a private journal and worldbuilding notebook. Users write rich entries, connect pages, arrange fictional events, review writing activity, retrieve their own material, and investigate public topics through cited research without leaving the application.

### Q002. Give a 30-second project pitch.

“I built a writing workspace that combines journaling, connected worldbuilding notes, and optional evidence-based AI. Its core is reliable writing: autosave, revision history, private ownership, and portable exports. AI retrieves notebook passages or researches public questions while preserving the user's original writing.” Adapt the ownership wording to what you actually implemented and understand.

### Q003. What problem does it solve?

Writers otherwise move between a journal, reference notes, relationship diagrams, timelines, and search tools. The project brings those workflows together while keeping authored content separate from AI suggestions and external research.

### Q004. Who are the intended users?

Journal writers, fantasy writers, historical-fiction writers, and people maintaining connected creative notes. A historical writer can research Mughal administration, inspect cited sources, and return to a scene without treating generated text as established truth.

### Q005. How is it different from a basic CRUD application?

It includes concurrent-write protection, immutable revisions, document-to-link synchronization, private-media handling, asynchronous durable workflows, vector retrieval, evidence validation, and authentication migration. Each introduces correctness requirements beyond displaying and updating rows.

### Q006. Why keep journaling central when adding worldbuilding?

The writing experience is the core product. Worlds, links, research, and analysis support writing rather than becoming prerequisites. A user should still be able to write, save, revise, and export when AI providers are unavailable.

### Q007. What is a world?

A world is an owner-scoped workspace grouping entries, relationships, events, research, and workflows. It can represent a fictional setting or a personal notebook. It is an organizational and authorization boundary, not a publicly shared collaboration space.

### Q008. Why distinguish draft from canon?

Writers need to separate provisional ideas from accepted material. Canon status is explicit user metadata; an AI suggestion or research result does not automatically make something canonical. Research can inform a fictional setting without changing its established facts.

### Q009. Which features work without AI credentials?

Writing, revisions, manual links, relationship exploration, timelines, goals, activity, and ordinary exports do not require AI. PostgreSQL text retrieval can still work without embeddings. Generated synthesis and external research depend on their respective providers and configuration.

### Q010. What is the most important product trade-off?

Prioritize trustworthy saving and visible evidence over automatic rewriting. This adds explicit approval steps and conservative failure states, but protects the writer's work. The trade-off is additional interaction compared with an unrestricted “generate everything” interface.

## 2. Overall architecture and request flows

### Q011. Explain the architecture from browser to database.

Next.js renders the interface and handles authentication and server actions. FastAPI owns notebook APIs and domain validation. PostgreSQL stores application and auth data; pgvector stores embeddings. A Python worker executes durable analysis/research workflows and calls external providers.

### Q012. Why use Next.js and FastAPI together?

Next.js provides the React application and server-side web integration. FastAPI keeps Python domain and AI logic together with typed schemas. The cost is two runtimes, an API boundary, generated-client maintenance, and more deployment configuration than a single-stack application.

### Q013. Is this a monolith or microservices architecture?

It is a small multi-service application with a frontend, backend, worker, and shared database. It does not have independently owned domain services or distributed databases. Calling it a large microservices system would exaggerate its architecture.

### Q014. Walk through an entry save.

The editor captures a draft, debounces and serializes the save, and submits the expected revision. FastAPI authenticates, checks ownership, locks the entry, verifies the revision, updates content and links, appends history, and commits before reporting success.

### Q015. Walk through an analysis request.

The user explicitly requests analysis. The API creates or reuses an owner-scoped workflow for the entry revision and provider configuration. The worker loads the revision, extracts supported concepts, validates evidence, embeds chunks, and persists derived results after checking freshness.

### Q016. Walk through a research request.

The user saves and approves a question. The API queues work. The worker searches public sources, optionally plans focused follow-ups, combines results, generates and validates a report where configured, and saves sources, queries, uncertainty, and progress for the interface.

### Q017. Why share PostgreSQL across these services?

It simplifies transactions, ownership, operational setup, workflow persistence, and retrieval. It also couples availability and load: expensive vector queries, auth checks, and job polling share database resources. Separate pools, query budgets, and later service separation are possible improvements.

### Q018. What are the main trust boundaries?

Browser input, Next.js server code, FastAPI authorization, database records, private files, and external providers. Public search content and model output remain untrusted. A valid UI action or a guessed UUID is never sufficient authorization for a backend resource.

### Q019. What happens when a dependency fails?

Failures should remain local to the dependent feature: missing embeddings permit text search; unavailable generation prevents generated answers; a stopped worker leaves jobs queued. Database or authentication failure affects core access. Never display an unsuccessful save as persisted.

### Q020. Where would you draw boundaries if the system grew?

First measure bottlenecks. Likely boundaries include background execution, media storage, and search. Keep core writing transactions together. Separate services only when independent scaling, reliability, or ownership justifies the extra networking, deployment, and consistency complexity.

## 3. Frontend, Next.js, React, and TypeScript

### Q021. Why use Next.js rather than a standalone React SPA?

The project benefits from server-rendered protected pages, server actions, route handlers, and server-side authentication integration. This reduces custom browser-to-backend plumbing, but requires understanding server/client boundaries and avoiding accidental secret exposure or caching of private responses.

### Q022. What belongs in a client component?

Interactive editor state, selection, image movement, upload progress, popovers, and browser preferences. Database access and secrets stay server-side. Keep the interactive boundary focused rather than sending the entire data-access layer into the client bundle.

### Q023. What belongs in a server component or server action?

Initial protected data loading and authenticated mutations can run server-side. Server actions still validate input and sessions; they are callable entry points, not inherently trusted merely because the UI invokes them. FastAPI independently enforces domain authorization.

### Q024. How does TypeScript improve this project?

It catches mismatches in API payloads, discriminated UI states, nullable values, and editor interactions before runtime. Generated types reduce duplicated contracts. Runtime validation remains necessary because HTTP clients, database data, and provider responses can violate compile-time assumptions.

### Q025. Why generate a TypeScript API client?

FastAPI's OpenAPI schema becomes the input to the frontend client generator. This aligns request and response types and reduces manual endpoint drift. Regeneration and compilation are necessary after API changes; generated code should not be hand-maintained.

### Q026. How would you avoid unnecessary editor rerenders?

Keep high-frequency editor state close to the editor, avoid rebuilding large derived collections on each keystroke, stabilize callbacks where needed, and profile before memoizing. Save status and sidebar updates should not unnecessarily reconstruct the editor instance.

### Q027. Why can a React state variable alone fail to prevent duplicate actions?

State updates become visible on a later render, so two quick events can read the same old state. An immediate operation ref can guard entry transitions or saves synchronously, while React state drives the visible loading UI.

### Q028. Where can hydration problems arise?

Browser-only localStorage preferences, dates, window measurements, and editor initialization can differ from server rendering. Apply browser-dependent behavior at the appropriate lifecycle boundary and provide stable initial markup. Do not access window during server execution.

### Q029. How should private data caching be handled?

Avoid shared caching of user-specific responses and private media; the imported-photo path uses private/no-store behavior. Cache keys must include authorization scope where caching is justified. Clearing a client screen is not equivalent to revoking a server session.

### Q030. What frontend performance work remains?

Measure large notebooks, editor document size, graph rendering, payloads, and long history lists. Revision controls currently slice an already-loaded collection, so backend pagination would improve transfer and memory costs. Do not claim measured Core Web Vitals without measurements.

## 4. Rich-text representation and editor behavior

### Q031. Why use Tiptap?

It supplies a structured rich-text editor and extension model for links, formatting, and image nodes. The project can manipulate documents and selections instead of concatenating HTML. Custom interactions still require careful selection, persistence, keyboard, and schema handling.

### Q032. Why store Tiptap JSON instead of only HTML?

JSON preserves typed nodes, marks, attributes, and document structure for editor round-tripping. HTML is useful for rendering and interchange but is a weaker editing source of truth. JSON still needs schema validation and migration planning when extensions change.

### Q033. Why also store plain text?

Plain text supports retrieval, activity calculations, analysis, evidence offsets, and exports without repeatedly interpreting the rich document. This is deliberate denormalization: every write must keep the structured content and its searchable representation consistent.

### Q034. Is the editor a freeform spatial canvas?

No. Images are movable blocks inside a structured writing document. Moving them changes document order. Arbitrary x/y placement, overlapping layers, rotation, and infinite-canvas coordinates would require a different layout and persistence model.

### Q035. How is an image inserted where the user was writing?

Preserve the intended editor selection before opening attachment controls. After attachment creation succeeds, insert an image node at that saved location. Otherwise, toolbar interaction can lose focus and cause insertion at an unintended position or at the end.

### Q036. How does moving an image persist?

Native block dragging or selected-image movement changes the Tiptap document. The normal autosave stores the updated node order in content JSON. No separate image-coordinate table is needed for this ordered-document model.

### Q037. Why separate image positioning from the formatting toolbar?

Image controls need clear selection and enough room for labels. Mixing them into a compact text toolbar caused overlapping controls. Dedicated Move up/Move down actions improve discoverability, keyboard use, and narrow-screen layout.

### Q038. What happens if an image upload succeeds but the attachment save fails?

The remote asset may exist without a corresponding database attachment. The UI must not claim insertion succeeded. This distributed-operation gap suggests an orphan cleanup process or pending-asset reconciliation; a database transaction cannot roll back a remote upload.

### Q039. How do you avoid rendering the same image twice?

Track which attachments are represented by inline document nodes and avoid repeating their pixels in the attachment gallery. Captions and management controls can remain available. Markdown export also needs to avoid adding a second copy of an inline image.

### Q040. How would you migrate editor document formats?

Version the document schema or transformation rules, support old readers during migration, test representative documents, and preserve originals. This is a proposed hardening step; adding an extension does not automatically make all historical JSON compatible forever.

## 5. API design, validation, and contracts

### Q041. How are API resources organized?

Worlds group entries, events, relationships, research, and workflows. Entry-specific operations address entry IDs; world-scoped operations verify that referenced resources belong to that world. The API expresses domain resources rather than exposing arbitrary database operations.

### Q042. What does FastAPI contribute?

Dependency injection, request validation, response schemas, async route support, and OpenAPI generation. These reduce boilerplate but do not automatically enforce ownership, prevent stale updates, validate model truth, or make blocking work safe in async routes.

### Q043. Why use Pydantic schemas separately from ORM models?

API inputs and outputs have different needs from storage objects. Schemas constrain accepted fields and shape responses; ORM models describe relationships and persistence. This helps avoid mass assignment and leaking internal authentication or provider fields.

### Q044. Which HTTP status codes are important here?

201 represents created resources, 202 accepted background work, and 204 successful deletion. 401 represents missing/invalid authentication; 404 missing or inaccessible resources; 409 conflicts; 422 validation errors; 502 invalid upstream generation; 503 unavailable provider configuration or service.

### Q045. Why return 202 for analysis?

The request queues durable work instead of completing analysis synchronously. Returning a workflow record allows the UI to show queued/running/failed/completed states and retry controls. HTTP acceptance does not mean the job or provider call has succeeded.

### Q046. Why use PUT for editing timeline events?

The implemented event update replaces the editable event fields through an EventCreate-shaped payload and preserves identity. A PATCH endpoint would be appropriate for partial changes, but would require distinguishing omitted fields from explicit null values.

### Q047. How do you avoid exposing sensitive errors?

Return actionable, controlled messages rather than raw provider exceptions that may contain URLs or credentials. Preserve operational categories such as quota or unavailable configuration. Detailed diagnostic logging needs deliberate redaction and should not include private journal text by default.

### Q048. Can the frontend validation replace backend validation?

No. It improves feedback, but callers can bypass the interface. The server validates shape, ownership, world membership, stale revisions, upload metadata, and workflow transitions. Database constraints provide an additional layer for structural invariants.

### Q049. How do you prevent contract drift?

Generate OpenAPI from the backend, regenerate the TypeScript client, compile the frontend, and test representative flows. CI includes schema generation, but its current authentication setup still needs a clean remote validation after the migration.

### Q050. How would you version a breaking API change?

Prefer compatible additions where possible. For breaking changes, coordinate clients and migrations, introduce versioned contracts if old clients must remain supported, and define a deprecation period. This project does not currently demonstrate a public multi-version API lifecycle.

## 6. Database modeling and schema decisions

### Q051. Why PostgreSQL?

The application needs relational ownership, transactions, foreign keys, history, full-text search, JSON documents, and vector similarity. PostgreSQL supports those together, reducing infrastructure. That convenience still requires query planning, index design, backup discipline, and resource isolation.

### Q052. Explain the main entities and relationships.

An application user owns worlds and entries. Entries have revisions and attachments. EntryLink connects pages; Relationship adds typed meaning; WorldEvent represents authored chronology. Activity, ResearchBrief, EmbeddingChunk, WorkflowRun, and ConnectionSuggestion support progress and optional analysis.

### Q053. Why UUID primary keys?

They provide stable identities across imports, links, and application boundaries without depending on display names. They are larger than integers and can affect index locality. They are identifiers, not secrets; authorization remains mandatory even when IDs are hard to guess.

### Q054. Why does Entry store both owner_id and world_id?

It supports direct ownership filtering and world organization. The redundancy helps query scope but creates a consistency responsibility: entry creation and cross-resource operations must ensure the entry owner matches the world's owner. An FK alone does not prove that relationship.

### Q055. Which uniqueness constraints matter?

Revision has a unique entry/number pair, and EntryLink has a unique source/target pair. WorkflowRun has a unique idempotency key. These constraints protect against duplicate structural records, but domain checks and transaction boundaries are still required.

### Q056. Why use enums for entry type and canon status?

They constrain known product states and help typed API contracts. They also make adding values a schema and compatibility concern. Flexible user-defined categories would require another model rather than silently treating an enum as unrestricted text.

### Q057. Why use JSON columns?

Rich documents, preferences, import metadata, evidence, workflow state, and reports have nested or evolving structures. Core identities and relationships remain relational. JSON is not automatically schema-free or fast to query; validate its shape and add targeted indexes only when justified.

### Q058. How do deletion rules differ across relationships?

Dependent content such as revisions can cascade with its entry. Some historical or optional references use SET NULL, such as an event's linked entry. Explain the intended product behavior, and verify actual FK definitions rather than assuming every relationship cascades.

### Q059. Are revisions an event-sourcing system?

No. They are immutable snapshots of entry content, while Entry stores current state. The application does not reconstruct all domain state from an append-only event log. Activity records and workflow checkpoints are separate mechanisms with different purposes.

### Q060. Why not put every type of note in a separate table?

A common Entry model supports consistent editing, linking, search, history, and permissions. Separate subtype tables would help if character/location fields became strongly structured. The current type discriminator favors a simple shared writing workflow.

## 7. Transactions, autosave, and concurrency

### Q061. Why debounce autosave?

Saving after roughly 900 ms of inactivity reduces request volume while keeping drafts reasonably current. Debouncing alone does not guarantee durability: navigation, overlapping requests, failures, and multi-tab edits need additional handling.

### Q062. Why serialize save requests?

Requests can arrive or finish out of order. Serializing writes avoids an earlier draft overwriting a later draft from the same editor. The client tracks edited and persisted versions so new edits during an in-flight request still require a subsequent save.

### Q063. How does optimistic concurrency work here?

The client sends expected_revision. The server compares it with the current entry revision and rejects stale updates with 409. This prevents silent last-write-wins behavior when two tabs edit the same entry.

### Q064. Why also use SELECT FOR UPDATE?

The row lock makes revision checking and mutation atomic across competing writers. Without it, both transactions could read the same revision before either commits. The second writer should observe the updated revision and fail its stale expectation.

### Q065. Which changes belong in one save transaction?

Current content, the new revision, synchronized entry links, activity effects, and invalidation of derived data must remain coherent. An exception should roll back rather than leave history or links describing a document that was never saved.

### Q066. What happens during a save conflict?

The draft stays available in the tab, and the interface offers recovery actions such as retry, draft download, or confirmed reload. Automatic overwriting would destroy another writer's changes. There is no CRDT-based automatic merge in the current implementation.

### Q067. What if the user switches entries before debounce fires?

Navigation flushes pending saves and guards overlapping transitions. Failure should preserve the draft and prevent an apparently successful transition from discarding it. Browser unload protection is helpful but cannot guarantee saving during a crash or forced shutdown.

### Q068. Does autosave make the app offline-first?

No. In-tab draft retention and export reduce data loss during failures, but there is no complete durable local synchronization queue or multi-device offline reconciliation. A stronger offline design would need persistent local storage, conflict handling, and recovery tests.

### Q069. How do revision restores work?

Restoring copies a historical snapshot into a new current revision. It preserves the audit trail instead of rewriting history or decrementing the revision counter. Links and derived analysis must reflect the restored document's new current state.

### Q070. How would you support collaborative editing?

This would be a new design: CRDT or operational transformation, shared document updates, authenticated real-time channels, presence, durable snapshots, and collaboration permissions. Existing expected-revision checks provide conflict detection, not collaborative merging.

## 8. Links, graphs, and fictional timelines

### Q071. How are links between entries represented?

The rich document contains entry:<UUID> link marks. Saving validates those targets and synchronizes relational EntryLink rows. The document preserves placement/display text; relational edges support outgoing connections, backlinks, and graph exploration.

### Q072. Can displayed link text differ from the destination title?

Yes. Select a name such as “Yash” and attach a destination entry without replacing the text. The UUID identifies the target. A title change therefore does not require rewriting every occurrence of the visible alias.

### Q073. Why not identify a page by title?

Titles are editable and can be duplicated. A picker can show type and identity context for ambiguous names. Stable UUID references avoid broken links after renaming, while labels remain a presentation choice.

### Q074. How do backlinks work?

Query EntryLink records whose target is the current entry, resolving source pages within the authorized scope. Backlinks are derived from explicit saved document links, so ordinary linking works without embeddings or generated analysis.

### Q075. How does the hover preview work?

It uses already-loaded owned world entries to display a title, date, and excerpt in a positioned portal. Hover or keyboard focus reveals it; clicking navigates. No AI request is needed for a deterministic preview.

### Q076. What accessibility issues arise with hover previews?

Hover alone excludes keyboard and touch users. Focus behavior, dismissal, readable contrast, stable positioning, and pointer travel into the popover matter. A preview must not trap focus or prevent activation of the underlying link.

### Q077. How are typed relationships different from document links?

A link records navigation/reference; a relationship records an explicit semantic edge such as parent-of. The graph can include both. A user-accepted AI suggestion creates a relationship through a separate validated action rather than rewriting prose automatically.

### Q078. How do you render a family tree containing a cycle?

Parent relationships can be ranked through topological traversal when acyclic. Detect cycles and fall back to a relationship-map presentation rather than forcing impossible generation levels or recursing forever. This does not make the database a general genealogy validator.

### Q079. Why store fictional dates as strings?

Fictional calendars may use dates such as “Third Ash Moon” that Gregorian timestamps cannot represent. A separate numeric sort_order controls chronology. Editing timestamps describe writing activity and should not determine fictional event order.

### Q080. How are event creation and editing handled?

Creation clears the form only after successful persistence; failures retain input. Editing updates the same event ID through an owner/world-checked endpoint, with save/cancel behavior. Concurrent event-edit conflict protection is a possible improvement beyond the entry revision system.

## 9. Writing activity, settings, UX, and accessibility

### Q081. How is the daily goal represented in the UI?

Progress is visible in the sidebar, while changing the goal belongs in account settings beside Firelight. Separating progress from configuration avoids accidentally changing a persistent preference during ordinary writing.

### Q082. How are written words counted?

Activity uses positive human word-count changes rather than treating every saved document length as new writing. Same-content retries do not repeatedly add progress. Imported or restored text should not be counted as newly composed human work.

### Q083. Is a word goal an exact measure of effort?

No. Net positive counts miss rewriting effort and can still be gamed by deleting/re-adding text across saves. It is a motivational approximation, not an originality score, keystroke audit, productivity assessment, or psychological measurement.

### Q084. Why do timezones matter for activity?

The user's local writing day can differ from UTC. The activity calendar uses browser-timezone context, while Pattern Mirror currently calculates its recent writing-day summary using UTC dates. That discrepancy is a known consistency improvement.

### Q085. What is Firelight mode?

It is a visual preference adding a visible amber header glow, warmer sidebar treatment, and a small desktop flame. It does not change notebook content or AI behavior. The browser retains the preference through localStorage.

### Q086. How does reduced-motion support work?

Users requesting reduced motion receive steady lighting without the decorative animation. The visual treatment still communicates the mode. Motion should not be required to find controls, read content, or understand save/workflow state.

### Q087. Why use a fantasy tavern theme?

Walnut, brass, parchment, and restrained firelight support the creative-writing context. Readability and usable controls remain the functional priority. A themed interface fails if texture, glow, or decoration obscures the document or important feedback.

### Q088. What responsive behavior matters most?

The editor must remain readable while sidebars and tool controls adapt to limited width. Upload controls, popovers, and image actions must fit. A tested narrow viewport without page overflow is evidence for that viewport, not proof of every device configuration.

### Q089. Why show only five revisions initially?

Long history lists overwhelm the writing sidebar. Latest five plus See 5 more/See all offers progressive disclosure. This currently limits visible items, not the backend payload; pagination is a separate performance improvement.

### Q090. What accessibility checks would you prioritize?

Keyboard navigation, focus visibility, form labels, error announcements, contrast, reduced motion, touch targets, and editor toolbar semantics. Automated checks help but cannot replace testing real interaction flows and reading order with assistive technology.

## 10. Authentication and sessions

### Q091. Which authentication system does the app currently use?

Better Auth in Next.js, backed by PostgreSQL sessions, provides email/password, verification, recovery, password reset, and conditional Google support. FastAPI validates a server-forwarded opaque session against the database. Older JWT routes are disabled in the configured Better Auth mode.

### Q092. Is the frontend-to-backend bridge a JWT?

No. Server-side code forwards a ba_-prefixed opaque session token. FastAPI looks up the session, checks expiry and identity, and resolves the application user. The prefix identifies the bridge format; it is not encryption or an authorization guarantee.

### Q093. Why choose database sessions over stateless access JWTs?

Database sessions support immediate logout and revocation checks. They add a database dependency and lookup cost. JWTs reduce some lookups but need a revocation/refresh strategy; signing a token does not automatically solve account suspension or logout.

### Q094. Where is authentication enforced?

The Next.js proxy makes an optimistic cookie-presence check. The dashboard layout, server actions, and private-photo route validate the actual session. FastAPI independently verifies authentication and active-user status before authorized notebook operations.

### Q095. Why is checking cookie existence insufficient?

A client can send a fabricated, expired, or revoked cookie. Presence is useful for an early redirect but not for granting data access. Only verified session state and resource authorization should permit protected reads or writes.

### Q096. What cookie settings matter?

HttpOnly limits JavaScript access, SameSite=Lax restricts some cross-site sending, and Secure requires HTTPS transmission. Local HTTP development differs from production. Cookie security does not replace CSRF protections, XSS prevention, or server-side session validation.

### Q097. How does logout revoke access?

Better Auth deletes the database session and clears the relevant browser state. Since FastAPI checks that session, a captured former bridge token stops working. This is stronger than merely removing a browser cookie while leaving an accepted token valid.

### Q098. How long do sessions live?

The configured lifetime is seven days with a one-day update age; cookie session caching is disabled. Explain these as current settings, not universal Better Auth defaults. Session renewal and expiry need boundary tests and stable server clocks.

### Q099. How are new and legacy passwords verified?

New passwords use Better Auth's scrypt hashing. Existing imported Argon2 hashes retain a compatible verifier. Passwords are never decrypted. The configured password length policy is 8–128 characters and must match frontend/server validation.

### Q100. Why keep the application user table alongside auth tables?

Notebook foreign keys and ownership depend on stable application UUIDs. Better Auth owns identity/session/account records. Provisioning and synchronization hooks link the two, preserving journal ownership without rewriting every domain foreign key.

## 11. OAuth, recovery, and identity migration

### Q101. Explain the Google sign-in flow.

The browser starts OAuth through Better Auth; Google authenticates and returns to the configured callback; the server validates the flow and creates or resolves an account/session. Client secret and OAuth tokens stay server-side. Live Google validation is pending credentials.

### Q102. Which Google settings are required locally?

A web OAuth client, origin http://localhost:3002, and callback http://localhost:3002/api/auth/callback/google, plus server-only GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET. Testing-mode consent screens may require listed test users. Production needs its own exact HTTPS origin/callback configuration.

### Q103. Why disable implicit account linking?

Automatically merging identities solely by matching email can create takeover risks. Existing users explicitly connect Google from an authenticated session, and different-email linking is disabled. Providers, verified addresses, and account ownership require careful policy rather than optimistic assumptions.

### Q104. How does forgot-password avoid revealing registered emails?

It returns the same user-facing response for known and unknown addresses. Rate limits reduce abuse. This does not prove identical timing or every side channel is eliminated; production evaluation should include delivery behavior, timing, and abuse controls.

### Q105. What makes password reset secure?

Reset tokens expire, are single-use, and successful reset revokes existing sessions. Only a valid token can change the password. Avoid logging tokens, exposing them through analytics, or caching reset pages/responses containing sensitive state.

### Q106. Is email verification required before sign-in?

Verification email is sent at signup, but the current email/password configuration does not enforce verified email before sign-in. Sending a verification message and requiring verification are distinct policies. State that honestly rather than claiming all signed-in accounts have verified addresses.

### Q107. How are existing accounts migrated safely?

The migration imports legacy Argon2 users into Better Auth using the same UUIDs, preserving ownership. It is idempotent, uses a database advisory lock and transaction, detects email conflicts, and avoids overwriting passwords already managed by Better Auth.

### Q108. Why separate Alembic and Better Auth schema ownership?

Alembic manages application schema while Better Auth's migration API manages auth tables. Alembic excludes auth_* objects from autogeneration so it does not propose deleting another system's tables. Startup ordering and backup completeness remain shared operational responsibilities.

### Q109. What auth-related rate limits are configured?

Database-backed limits include a general 60 requests/minute, 10 email sign-ins/minute, and 3 password-reset requests/minute. Their effectiveness depends on the deployed request/IP configuration. These are not comprehensive quotas for generation, uploads, or all backend routes.

### Q110. What authentication work remains before production?

Validate Google credentials and consent, external SMTP delivery, HTTPS cookie behavior, stable public origins, proxy/IP handling, full post-migration restore, and clean CI. Confirm AUTH_MODE=better-auth explicitly; the backend retains a legacy default for compatibility.

## 12. Authorization, application security, and privacy

### Q111. Authentication versus authorization: what is the difference here?

Authentication identifies the current account. Authorization checks whether that account owns the world, entry, workflow, or attachment being accessed. A valid signed-in user must still be denied access to another user's journal.

### Q112. How do you prevent IDOR attacks?

Resolve resources through owner-scoped queries and verify parent/child membership. Test another account's UUIDs across reads, updates, deletes, previews, media, workflows, and suggestions. UUID unpredictability and hidden buttons do not prevent insecure direct object reference attacks.

### Q113. Is PostgreSQL row-level security implemented?

No. Isolation is enforced in application queries and ownership helpers. RLS could provide defense in depth, but would require reliable per-request identity propagation, pool-safe context handling, worker policies, and thorough tests before claiming protection.

### Q114. How can cross-world references leak data or corrupt structure?

A valid entry ID may belong to another world or owner. Link targets, events, relationships, and suggestions must validate the full scope. Owning the source world does not automatically authorize every target submitted in a payload.

### Q115. What SQL injection protection is used?

SQLAlchemy binds values rather than concatenating untrusted SQL. That does not automatically secure dynamically constructed identifiers, unsafe raw SQL, or authorization logic. Keep filters parameterized and review every place where SQL structure is generated.

### Q116. How do you reason about XSS in a rich-text app?

Treat document JSON, link URLs, imported text, captions, and provider output as untrusted. Render through constrained components and validate supported schemes/nodes. Do not execute raw HTML from models or sources. A JSON document is not inherently safe.

### Q117. Does CORS protect the application from all unauthorized calls?

No. CORS controls browser cross-origin response access. It is not authentication and does not stop direct HTTP clients. Server-side ownership checks and session validation remain necessary, along with the auth framework's request-origin/CSRF protections.

### Q118. What private information leaves the application for AI?

Explicit notebook analysis or generated answers can send relevant private text to embedding/generation providers. Public research sends the approved question and public sources, not the attached private passage automatically. A user can still type private material into the research question.

### Q119. Are stored embeddings anonymous?

No. Embeddings and their metadata are derived from private writing and should be treated as sensitive. Checkpoints can also contain text and vectors. Access controls, backup protection, retention, and deletion policies must cover derived data, not just original entries.

### Q120. What security guarantees should you avoid claiming?

Do not claim end-to-end encryption, zero-knowledge storage, complete prompt-injection prevention, universal SSRF protection, formal compliance certification, or production penetration testing. Explain actual controls and name the additional work those stronger guarantees require.

## 13. Images, ImageKit, and private media

### Q121. How does the ImageKit upload flow work?

The browser posts selected bytes to an authenticated Next.js route. FastAPI validates owner, metadata, size and image signature, then uploads into an owner-specific random ImageKit path with private-file storage. It saves a stable authenticated attachment URL. Provider keys and signed delivery URLs remain server-side; this is not a direct browser-to-provider upload.

### Q122. Why use an explicit Upload image button?

Choosing a file and transmitting it are distinct actions. An explicit button makes the network operation visible, supports retry, and lets the UI show preparing/uploading/saving states. Failed uploads retain the selected file where practical.

### Q123. How is upload progress measured?

XMLHttpRequest reports bytes transferred from browser to app when total size is known. The percentage does not measure provider storage, attachment persistence or editor insertion; those have separate status feedback. A 100% transfer can still be followed by a provider/save failure.

### Q124. Which upload constraints are enforced?

Supported PNG/JPEG/GIF/WebP images are limited to 10 MB. The application checks origin/session, entry ownership, bounded bytes, metadata and image signatures. ImageKit paths are owner-specific and private. Client MIME type alone is insufficient, and browser-provided provider identifiers are not trusted.

### Q125. Why validate provider metadata and paths?

A caller must not register another owner’s asset or an arbitrary fetch target. The server creates the upload path and validates provider response data. Private delivery separately validates the owner and restricts signing/fetching to the configured standard ImageKit endpoint. Metadata checks, byte checks and access checks solve different problems.

### Q126. How are uploaded images delivered privately?

The editor uses a same-origin /api/attachments/<UUID>/content reference. Each read resolves the authenticated owner. FastAPI builds a short-lived signed ImageKit URL and fetches bounded image bytes server-side without redirects, returning private/no-store and nosniff headers. An externally supplied HTTPS URL can still be public at its source; it does not inherit this protection.

### Q127. How are imported Day One photos served privately?

They live in a private filesystem directory and are accessed through an owner-authenticated backend route and Next.js proxy. Private/no-store and nosniff headers reduce caching and content interpretation risks. They are not published as static public files.

### Q128. What happens when an attachment record is removed?

Removing the notebook record does not currently delete the remote ImageKit asset. A failed post-upload save can also leave an orphan. Reliable lifecycle cleanup must consider retries, document references, historical revisions and retention/backups. Do not claim remote deletion from a successful database delete.

### Q129. Are image bytes included in a PostgreSQL backup?

No. The database stores references/metadata. Private imported files require a filesystem backup, and externally hosted assets require a separate provider retention/export strategy. A successful database restore does not prove all photos can be recovered.

### Q130. What is the honest status of ImageKit integration?

Private server-upload, owner checks, delivery proxy, progress and inline editor flows are implemented and have offline contract coverage. A configured key does not prove a successful real upload/read-back. Verify fictional media against the real service before claiming that end-to-end result; remote cleanup is not implemented.

## 14. Imports, exports, migrations, and portability

### Q131. How does the Day One importer work?

It validates an archive, reads source entries and media, converts rich-text runs into Tiptap structure, retains original metadata, and imports into a dedicated account/world. It preserves original dates and photo placement without automatically queuing AI analysis.

### Q132. How does it defend against ZIP path traversal?

It rejects dangerous paths including absolute paths, parent traversal, backslashes, and colon-containing names before using archive members. Never blindly extract untrusted names into the filesystem. Add adversarial tests rather than relying on one example archive.

### Q133. How does it limit archive resource abuse?

The importer caps total uncompressed size at 250 MB and JSON size at 8 MB. Those limits reduce memory/disk risk; they are not proof against every decompression or parser attack. Deployment resource limits and failure cleanup also matter.

### Q134. How are imported images checked?

The importer verifies expected image signatures and MD5 correspondence to source metadata. MD5 helps match archive content; it is not modern adversarial authenticity protection. Archive-level SHA-based identity serves a different idempotency purpose.

### Q135. What makes an import idempotent?

Source archive identity and source-entry UUID mapping let repeated imports recognize previously imported material. The importer refuses unsafe archive/account replacement rather than blindly duplicating or overwriting journals. Describe its specific guarantees, not universal merge support.

### Q136. What metadata survives import?

Original timestamps and source metadata such as tags, starred/pinned state, timezone, and device details can be retained in import_metadata. The original source archive remains available for lossless recovery even where the application's editor cannot represent every source feature.

### Q137. Why is importing different from ordinary writing activity?

Importing existing words should not count as newly written progress or silently send personal content to AI. Provenance distinguishes imported, human-written, and restored material. This preserves meaningful activity summaries and intentional provider use.

### Q138. What extra step follows a CLI import after the auth migration?

Run the Better Auth migration script, or restart through startup that runs it, to import newly created legacy Argon2 identities into auth tables. The script preserves UUID ownership. Importing journal rows alone does not provision every authentication record.

### Q139. How do Markdown and JSON exports differ?

Markdown is readable and portable but loses some rich editor metadata. JSON preserves more application structure. Neither should be confused with a full account/database/media backup. The project does not currently provide a general JSON re-import UI.

### Q140. How would you safely change a production schema?

Use reviewed migrations, backup/restore verification, compatibility windows, and expand/contract changes where downtime matters. Run migrations deliberately and test rollback/recovery. Application Alembic migrations and Better Auth migrations need coordinated ownership and release ordering.

## 15. Embeddings, chunking, and vector search

### Q141. What is an embedding?

An embedding is a numeric representation placing semantically related text near one another under a similarity measure. It supports finding conceptually related writing beyond exact words. It is not a stored summary, a factual verdict, or a replacement for source text.

### Q142. Which embedding provider is implemented?

The adapter calls OpenAI text-embedding-3-small with 1536 dimensions, through an asynchronous provider interface. EMBEDDING_API_KEY can fall back to a valid OpenAI GENERATION_API_KEY. The endpoint remains OpenAI even if generation uses another compatible base URL. The interface supports future replacement; a Gemini adapter is not part of the current implementation.

### Q143. What is the difference between document and query embeddings?

They represent different retrieval roles, but this OpenAI adapter uses the same model endpoint and dimensions for both. It does not add Gemini-style retrieval task instructions. Queries and stored chunks must share compatible provider/model/dimension settings; matching vector length alone is not evidence of compatibility across providers.

### Q144. How is text chunked?

The current function splits around a default 1,200-character budget, preferring a word boundary in the latter portion. It stores character start/end offsets and does not overlap chunks. This is character-based, not token-aware or semantic chunking.

### Q145. What are chunk-size trade-offs?

Small chunks improve pinpointing but can lose context; large chunks preserve context but dilute relevance and increase prompt costs. Current boundaries are simple and explainable. Token-aware splitting, overlap, and paragraph-aware grouping are proposed alternatives to evaluate.

### Q146. Why normalize embeddings?

The adapter validates finite values and a nonzero norm, then L2-normalizes vectors: v_normalized = v / sqrt(sum(v_i²)). This catches malformed provider output and standardizes representation. A zero vector cannot be safely normalized.

### Q147. Explain cosine similarity and cosine distance.

Cosine similarity is dot(a,b)/(norm(a)·norm(b)); cosine distance is 1 minus that value. Lower distance indicates closer direction. Retrieval currently filters cosine distance below 0.45; this is a tunable heuristic, not a validated probability of relevance.

### Q148. What metadata accompanies an embedding?

Owner, world, entry, revision, chunk index, exact content, character offsets, provider, model, dimensions, stale flag, and timestamps. This enables scoped retrieval, freshness checks, citation verification, and model migration rather than storing an unexplained vector alone.

### Q149. What happens when the embedding model changes?

Retrieval filters for compatible provider/model/dimensions, and the user can re-embed current entries. Old vectors should not be compared across embedding spaces. Migration needs freshness/cost planning and eventual cleanup of obsolete derived data.

### Q150. Is approximate nearest-neighbor indexing implemented?

Do not claim HNSW or IVFFlat indexing from the presence of pgvector. The current vector column is variable-dimensional, and no such index is established here. Large-scale ANN would require compatible dimension-specific indexing, query-plan checks, recall evaluation, and benchmarking.

## 16. Hybrid retrieval and notebook-grounded answers

### Q151. What is RAG in this project?

Retrieval-augmented generation first retrieves authorized notebook passages, then asks a model to synthesize an answer from those sources. The retrieval-only action returns evidence without generation. Good retrieval is necessary, but cannot guarantee the model interprets evidence correctly.

### Q152. Why combine text and semantic search?

Text search handles exact terminology and names; embeddings can find conceptual matches with different wording. Combining rankings can improve coverage without assuming their numeric scores share a scale. This needs evaluation rather than a blanket claim that hybrid always wins.

### Q153. How does PostgreSQL full-text retrieval work here?

It applies plainto_tsquery and to_tsvector with the simple configuration to active owner/world-scoped Entry.plain_text, ranks with ts_rank, and takes up to 12 entries. For each, it selects a chunk using overlap with query terms.

### Q154. How does semantic retrieval work here?

The API embeds the question with a 30-second bound, filters compatible fresh chunks from active owned entries/current revisions, orders by cosine distance below 0.45, and takes up to 12 chunks. It verifies source offsets before returning evidence.

### Q155. Explain the rank-fusion formula accurately.

The code adds 1/(60 + rank) using zero-based ranks and returns up to eight entry-level passages. Text and semantic evidence contribute to that score. Multiple semantic chunks for one entry can add multiple contributions, so it is RRF-style fusion rather than a pure one-vote-per-entry implementation.

### Q156. What is a limitation of the current fusion behavior?

Entries with several matching chunks may gain extra semantic votes, and the selected representative passage may remain the lexical one. Compare this with best-chunk-per-entry fusion or explicit diversity/reranking using a labeled query set before changing it.

### Q157. How do you prevent stale citations?

Chunk revision must match the entry's current revision, stale must be false, and the current text slice must equal stored chunk content. Edits invalidate derived records. These checks stop an old passage from silently masquerading as current writing.

### Q158. What happens if embedding retrieval fails?

The API returns available PostgreSQL text results with an explicit semantic-unavailable message. If no evidence matches, it says there is insufficient notebook evidence instead of inventing an answer. Generated synthesis has its own provider/error boundary.

### Q159. How are Find evidence and Answer with citations different?

Find evidence returns exact retrieved passages. Answer with citations invokes structured generation over those passages and returns claims with supporting quotes. The second operation adds synthesis, provider cost, and interpretation risk rather than improving source truth automatically.

### Q160. How would you evaluate retrieval quality?

Build a labeled set of realistic questions with relevant entries/passages. Measure recall@k, precision@k, ranking quality, citation freshness, and cross-owner leakage. Compare text-only, vector-only, and hybrid retrieval across names, paraphrases, empty evidence, and changed revisions.

## 17. Generation, citations, and hallucination controls

### Q161. How is generation integrated?

The adapter calls an OpenAI-compatible /chat/completions endpoint with a configured model and strict JSON-schema response format. Pydantic validates the returned structure. This is an implemented API choice; it should not be described as a Responses API integration.

### Q162. What does structured output guarantee?

It constrains shape when supported and is revalidated locally, including forbidden extra fields. It does not prove truth, relevance, source quality, or entailment. Valid JSON can contain a perfectly structured false conclusion.

### Q163. How does the evidence catalog reduce fabricated citations?

The server prepares allowed quote snippets and IDs from source text. The model selects those IDs, and the server resolves actual text/source references. This reduces invented quotes and references compared with accepting arbitrary model-written citation strings.

### Q164. What checks run on a generated report?

Validation bounds claims and evidence counts, verifies referenced sources, checks that quotes occur in source text, rejects invalid/empty content, and enforces a per-source quote budget. Reports are rejected on malformed or incomplete generation rather than silently presented as valid.

### Q165. What is the quote budget and why deduplicate quotes?

The validator limits unique quoted words per source to 25; repeated use of the same quote should not evade or incorrectly inflate that budget. Budgeting supports bounded quotation, but is not a comprehensive legal assessment of every source or use.

### Q166. Can a real quote still support a false answer?

Yes. A quote may be irrelevant, selectively extracted, contradicted elsewhere, or misinterpreted. Substring verification proves attribution only. Source-context review, entailment checks, conflict detection, and human judgment are still necessary.

### Q167. How does the app handle refusals or truncated model output?

The adapter checks response completion/refusal conditions, parses JSON, and validates schemas. It rejects invalid results with controlled errors. It does not save partial generated text as a successfully validated report or overwrite the writer's entry.

### Q168. How is prompt injection addressed?

Instructions distinguish untrusted notebook/source text from system instructions, and output must pass strict evidence checks. These are layered mitigations, not proof of complete resistance. Malicious content can still influence conclusions, search plans, or wording within valid output.

### Q169. Why not fine-tune a model for this application?

The main need is retrieval of changing private content and current public references, which fits RAG and structured generation. Fine-tuning would not automatically update knowledge or ensure attribution. It introduces training data, evaluation, privacy, and operational costs without demonstrated need.

### Q170. How do you keep generation from changing the user's canon?

Generated reports and connection suggestions are separate records. Users inspect evidence and explicitly accept suggestions. The app does not silently rewrite authored entries or promote research to canon; freshness and authorization are checked at acceptance.

## 18. Public research and AI product boundaries

### Q171. What was the intended research experience?

A writer can ask about anything relevant to their work, such as the Mughal Empire, within the application. They receive public sources, cited claims, supporting excerpts, uncertainty, and follow-up options without needing to select existing notebook text first.

### Q172. How are quick and deep research different?

Quick research makes one search with up to five results. Deep research makes an overview search, plans up to three focused searches, and keeps up to 18 deduplicated sources. It is a bounded workflow with explicit cost and scope limits.

### Q173. Is this a custom web crawler?

No. Tavily supplies search results and raw content. The backend stores bounded excerpts and fetched text and does not implement a general browser crawler. Do not claim universal website access, paywall support, or exhaustive historical coverage.

### Q174. How are research sources normalized?

The merge function accepts HTTPS URLs without embedded credentials, drops fragments, normalizes trailing slashes, and deduplicates the resulting URL keys. Query strings remain, so semantically identical tracking URLs can still appear separately. It is not complete canonicalization or source-independence detection.

### Q175. What limits source text sent to generation?

Stored search excerpts are capped at 1,500 characters and fetched text at 12,000. The combined source_text supplied to synthesis is capped at 8,500 characters per source. Truncation bounds cost but can remove context relevant to assessing a claim.

### Q176. How does the user retain control of external research?

Saving a draft does not search externally; the visible approved question becomes the research input. Queries and retrieved sources are recorded. The user reviews results and can start a follow-up. This boundary matters because search queries themselves may contain sensitive information.

### Q177. What if search succeeds but generation is unavailable?

The workflow can preserve source excerpts with explicit wording that they are search evidence rather than a generated synthesis. Missing generation must not be disguised as a complete validated report. Deep planning itself also requires generation and can fail when unavailable.

### Q178. How do you assess historical research quality?

Prefer primary, archival, museum, and scholarly sources; compare dates, perspectives, and disagreements. Citation count is not source independence. The current system can expose evidence and gaps, but historical authority and corroboration still require review and evaluation.

### Q179. What is Pattern Mirror, and is it an LLM feature?

It is primarily deterministic analysis of recurring terms across entries, entry-type coverage, recent writing days, and an exercise suggestion. Its English-oriented token rules and stopwords limit multilingual quality. It is not a psychological diagnosis or objective creativity assessment.

### Q180. What remains to make the AI system more mature?

Add labeled evaluations, per-user cost budgets, provider/model regression tests, improved multilingual chunking, semantic support checks, source diversity scoring, and retention controls. Existing bounded workflows and evidence checks are useful foundations, not a finished research-quality benchmark.

## 19. Durable workers, retries, and workflow correctness

### Q181. Why use a background worker?

Analysis and research can outlast an interactive request and require progress, retry, cancellation, and recovery. Persisting jobs before execution decouples acceptance from completion. The worker must be running; otherwise jobs can remain queued without indicating that the AI itself is broken.

### Q182. Why LangGraph and PostgreSQL checkpoints?

LangGraph models steps and resumable state, while PostgreSQL checkpoints survive process restarts. The workflow record adds product-facing status and leases. Durable checkpoints reduce repeated completed work, but do not guarantee every provider request executes exactly once.

### Q183. Why not Celery and Redis?

The current scope can use the existing PostgreSQL service for queue records and checkpoints, reducing infrastructure. Celery/Redis may offer richer scheduling and worker operations at scale. The choice trades simplicity for custom responsibility around leases, fairness, and queue observability.

### Q184. How does a worker claim a job safely?

It selects an eligible row with FOR UPDATE SKIP LOCKED, updates status to running, assigns a new lease token, and increments attempts in a transaction. Other workers skip locked rows rather than processing the same claim concurrently.

### Q185. What prevents an old worker from writing after a lease is reclaimed?

Guarded stages verify the current running status and matching lease token before updating results. A replaced token fences the earlier worker from valid persistence. It cannot retract an external API request already sent by that worker.

### Q186. How are crashes and retries handled?

Running jobs older than a three-minute lease window can be reclaimed, with at most three attempts before failure. Retry eligibility is delayed through timestamps. A manual retry resets failed/cancelled workflow state; it still requires valid current inputs and available providers.

### Q187. What is the idempotency key based on?

An owner-scoped hashed key includes the operation's relevant identity, revision, and provider/model configuration. A unique database constraint prevents duplicate enqueue records for that key. This does not automatically make external model/search billing idempotent.

### Q188. Is workflow cancellation immediate?

It changes persisted status, and guarded boundaries stop subsequent authorized work. A currently running provider call may finish and incur charges. Immediate cancellation would need transport cancellation support and still could not guarantee the provider had done no work.

### Q189. What concurrency is actually implemented?

One worker loop claims and executes a job at a time. Deep research uses asyncio.gather for bounded follow-up searches within that job. Multiple-worker coordination is designed through row locks and leases, but production scaling behavior has not been benchmarked.

### Q190. What workflow failure modes deserve further testing?

Crashes between a side effect and checkpoint, provider latency exceeding the lease, overlapping retries, stale input, cancellation races, checkpoint retention, and queue starvation. A three-minute lease is a configuration assumption that must be revisited for longer-running steps.

## 20. Testing, debugging, and observability

### Q191. What kinds of tests does the project have?

Backend pytest tests exercise API/domain behavior with PostgreSQL, and frontend Jest tests cover actions/forms. Browser checks have exercised user flows. Ruff, ESLint, TypeScript, and a production build add static verification. Each catches different failures; none alone proves correctness.

### Q192. What was most recently verified?

Recorded local checks after the auth migration include 36 backend tests, 28 frontend tests, linting, type/build checks, and browser auth flows. These are dated local results, not an assertion that remote CI or production has passed the same checks.

### Q193. Which tests demonstrate tenant isolation?

Use two accounts and submit one account's resource IDs through the other's API/session. Cover documents, attachments, links, events, workflows, suggestions, and exports. An unauthenticated 401 test alone does not demonstrate authorization between authenticated users.

### Q194. How would you test autosave concurrency?

Start two updates using the same expected revision and assert only one succeeds, the other receives 409, and content/history/links remain coherent. Separately test delayed responses, navigation during saving, failed retries, and retention of unsaved client text.

### Q195. How can AI tests be deterministic?

Mock provider boundaries with valid, malformed, refused, truncated, and irrelevant responses. Assert evidence and schema invariants. Keep opt-in live smoke checks separate; deterministic tests do not establish real model quality, provider compatibility, or successful billing configuration.

### Q196. Why is a simulated upload insufficient for full integration proof?

It exercises interface progress and contract handling while bypassing real credentials, storage policy, quota and network behaviour. A complete ImageKit check uploads fictional bytes, verifies private authenticated read-back and rejects another owner. Remote lifecycle cleanup remains a separate implementation gap even after upload succeeds.

### Q197. What browser auth cases matter?

Signup, login failure/success, verification, reset expiry/reuse, old-session revocation, logout, forged cookies, private route access, and migrated identity preservation. Google consent/callback and real external SMTP remain additional environment-dependent tests.

### Q198. What should you log and measure?

Request IDs, route/error categories, save latency/conflict rates, queue age, workflow duration/attempts, provider latency/error rates, and token/cost estimates where available. These are proposed production observability priorities, not an already deployed monitoring stack. Redact secrets and private text.

### Q199. How would you debug an AI job stuck queued?

Check the correct Compose project and worker profile, worker logs, database connectivity, workflow status/timestamps, provider readiness, and claim eligibility. Avoid blindly enqueueing duplicate jobs. A valid API key does not compensate for a stopped worker or stale input.

### Q200. How would you debug a save that appears lost?

Inspect UI save state, request ordering, expected/current revision, server response, and persisted revision history. Reproduce navigation and failure timing with a safe fixture. Preserve the local draft first, and avoid logging or pasting a user's private journal as debugging evidence.

## 21. Docker, configuration, CI, deployment, and scaling

### Q201. How do you start the local application?

From the project root, after configuring the documented environment and installing/starting Docker, use the local override and AI profile. The frontend startup runs its authentication migration. Consult current service logs for failures rather than assuming every container is healthy.

```powershell
cd K:\ai-projects-for-portfolio\new
docker --context desktop-linux compose -f docker-compose.yml -f docker-compose.journal-local.yml --profile ai up -d --build
docker --context desktop-linux compose -f docker-compose.yml -f docker-compose.journal-local.yml --profile ai ps
```

Frontend: http://localhost:3002; backend: http://localhost:8002; local Mailhog: http://localhost:8025. The configured host database ports are 5434 for the application and 5433 for tests. These are local deployment choices, not service-internal port numbers.

### Q202. Which environment variables are needed?

Use examples/configuration files for the complete contract; this table groups the important names. Required legacy backend secret fields still exist in Settings even when Better Auth is the selected mode. Never paste real values into source control or interview material.

| Scope | Important variables | Purpose |
| --- | --- | --- |
| Backend core | DATABASE_URL, TEST_DATABASE_URL, AUTH_MODE, FRONTEND_URL, CORS_ORIGINS | Storage, test isolation, auth selection, web origin |
| Backend compatibility | ACCESS_SECRET_KEY, RESET_PASSWORD_SECRET_KEY, VERIFICATION_SECRET_KEY | Required backend settings/legacy compatibility; not the current opaque-session bridge |
| Next.js auth | BETTER_AUTH_URL, BETTER_AUTH_SECRET, AUTH_DATABASE_URL | Public auth origin, stable secret, server-side PostgreSQL connection |
| Google | GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET | Optional OAuth provider |
| Auth email | AUTH_SMTP_HOST, AUTH_SMTP_PORT, AUTH_SMTP_SECURE, AUTH_SMTP_REQUIRE_TLS, AUTH_SMTP_USER, AUTH_SMTP_PASSWORD, AUTH_MAIL_FROM | SMTP delivery configuration |
| Embeddings | EMBEDDING_API_KEY, EMBEDDING_MODEL, EMBEDDING_DIMENSIONS | Optional compatible embedding configuration |
| Generation | GENERATION_API_BASE_URL, GENERATION_API_KEY, GENERATION_MODEL | Optional structured generation |
| Research | TAVILY_API_KEY | Optional public search |
| Images | IMAGEKIT_PRIVATE_KEY, IMAGEKIT_URL_ENDPOINT, IMAGEKIT_UPLOAD_FOLDER | Private server upload and authenticated delivery |
| Worker/media | WORKER_POLL_SECONDS, PRIVATE_DATA_DIR | Queue polling and private file location |

### Q203. What is the difference between host and container networking?

localhost inside a container means that container, not the developer's machine or another service. Containers use Compose names such as db:5432 and backend:8000. Browser-facing URLs use published host ports. Mixing these explains many connection and OAuth-origin failures.

### Q204. Is the local Docker setup production-ready?

It is a development setup with reload/watch behavior and local services. Production requires built artifacts, HTTPS, stable origins, secrets, authenticated SMTP, private networking, persistent storage, resource limits, and controlled migrations. Existing deployment templates are not evidence that a public deployment exists.

### Q205. How would you deploy this system?

Proposed design: build/version frontend and backend images, run the worker separately, use managed PostgreSQL with pgvector support, protect private media storage, configure HTTPS ingress and secrets, migrate deliberately, then run smoke and recovery checks. Choose a provider based on actual requirements.

### Q206. What does CI currently attempt to verify?

The workflow defines backend migration/lint/tests/OpenAPI generation, frontend generated-client/lint/tests/build/type checks, a provider-free demo smoke check, and backup verification. Its environment still contains legacy auth setup, so validate/update the pipeline after migration before claiming a green remote run.

### Q207. How should backups and restoration work?

Back up PostgreSQL including auth and checkpoint tables, private media, and protected configuration. The restore tool compares restored table content using counts and hashes. Earlier verification predates Better Auth; run a complete post-migration restore plus login/media checks before claiming current recovery is proven.

### Q208. Explain RPO and RTO for this application.

RPO is acceptable data loss measured in time; RTO is acceptable recovery duration. They require backup frequency, offsite copies, retention, and timed restore drills. No measured production RPO/RTO is established here; offer targets only as proposed requirements.

### Q209. How would you scale to many users?

Measure first. Add pagination and appropriate composite/search indexes, manage DB pools, control AI concurrency, add per-user quotas, and scale app/worker instances carefully. Consider ANN indexing and object storage when justified. Do not invent a throughput figure without load tests.

### Q210. What costs would you monitor?

Database/hosting, persistent media, egress, embedding requests, generation input/output, and Tavily searches. Deep research multiplies provider operations. Bound concurrency and context, track per-user usage, and cache only with correct privacy/freshness scope. No measured monthly production cost is established.

## 22. Practical exercises, difficult follow-ups, and honest ownership

### Q211. Write a query for the latest five revisions of an owned entry.

Join through the owned entry rather than trusting a submitted entry ID. This is a conceptual parameterized SQL example; use the application's database driver/ORM parameter syntax when implementing it.

```sql
SELECT r.id, r.number, r.title, r.provenance, r.created_at
FROM revisions AS r
JOIN entries AS e ON e.id = r.entry_id
WHERE e.id = :entry_id AND e.owner_id = :owner_id
ORDER BY r.number DESC
LIMIT 5;
```

For further pages, use a cursor condition such as r.number < :before_revision. The current sidebar does client-side disclosure instead of this backend pagination.

### Q212. Write a backlinks query and explain its security filter.

Filter both ends to authorized entries and the same world; do not assume an edge alone grants access. Indexes on source/target entry IDs support graph lookups.

```sql
SELECT source.id, source.title, link.label
FROM entry_links AS link
JOIN entries AS source ON source.id = link.source_entry_id
JOIN entries AS target ON target.id = link.target_entry_id
WHERE target.id = :entry_id
  AND target.owner_id = :owner_id
  AND source.owner_id = :owner_id
  AND source.world_id = target.world_id
  AND source.is_archived = FALSE
  AND target.is_archived = FALSE;
```

### Q213. Show pseudocode for a safe save transaction.

```text
begin transaction
  load entry by ID and owner, locking the row
  if absent: reject
  if expected revision differs: conflict
  validate document and link targets
  compute the next revision
  update current entry
  append revision snapshot
  synchronize outgoing links
  record applicable activity and invalidate derived data
commit
return persisted revision and content
```

Explain rollback, lock duration, and why remote AI calls should not run inside this transaction. This is explanatory pseudocode rather than a verbatim function listing.

### Q214. How would you design account deletion?

Treat it as additional product/security work: reauthenticate, define retention, revoke sessions, delete domain/auth records, remove private files and remote assets, clean checkpoints, and document backup expiry. Foreign-key cascades alone do not erase every external or historical copy.

### Q215. How would you prevent one user from consuming all AI capacity?

Proposed controls include per-user queue limits, fair scheduling, concurrency caps, daily budgets, request-size limits, and abuse monitoring. Current bounded research and auth rate limits do not constitute comprehensive AI billing protection or queue fairness.

### Q216. What would change for multilingual writing?

Evaluate model support, Unicode segmentation, text-search configuration, chunk boundaries, word counting, and UI language. Current ASCII/English-oriented term extraction and simple matching limit some features. Do not infer complete multilingual support from a multilingual embedding model alone.

### Q217. What was technically difficult, and how should you answer?

Choose work you can demonstrate: stale autosaves, session migration without changing ownership, exact-source citations, or durable worker recovery. Explain the invariant, failure case, implementation, and test. Do not invent a personal incident or claim sole authorship of work you cannot explain.

### Q218. What would you improve first?

Validate real Google/ImageKit/SMTP flows, run current full restoration and remote CI with the required auth environment, then evaluate OpenAI retrieval thresholds on realistic questions. Pagination, monitoring and cost controls should follow measured needs. Current documentation has been consolidated; do not cite old delivery checklists as outstanding implementation work.

### Q219. What should you never overclaim in an interview?

Do not claim public deployment, measured traffic/scale, zero hallucinations, exactly-once provider calls, a complete offline editor, RLS, HNSW indexing, automatic remote-media deletion, fully verified OAuth or completed retrieval evaluation without evidence. Explain the actual private ImageKit delivery controls and their limits instead of treating all remote URLs as private.

### Q220. How would you close a project discussion?

“The main engineering theme is protecting the writer's source of truth while adding connected and AI-assisted workflows. I can demonstrate saving, history, ownership, and evidence handling locally. The next release work is production validation, recovery verification, evaluation, and operational visibility.” Adapt it to the interview and your actual role.

## Code map for follow-up questions

| Topic | Source to inspect |
| --- | --- |
| Domain model and constraints | [models.py](fastapi_backend/app/models.py) |
| Notebook ownership, saving, history, links, attachments | [notebook.py](fastapi_backend/app/routes/notebook.py) |
| Retrieval, events, research API, workflows, suggestions | [insights.py](fastapi_backend/app/routes/insights.py) |
| Embedding protocol, OpenAI adapter, chunking | [embeddings.py](fastapi_backend/app/embeddings.py) |
| Structured generation and report validation | [generation.py](fastapi_backend/app/generation.py) |
| Tavily requests and source normalization | [research.py](fastapi_backend/app/research.py) |
| Queue claiming, leases, workflow graphs | [worker.py](fastapi_backend/commands/worker.py) |
| Backend settings | [config.py](fastapi_backend/app/config.py) |
| Backend authentication strategy | [users.py](fastapi_backend/app/users.py) |
| Current auth setup and limitations | [authentication.md](docs/worldbuilding/authentication.md) |
| Better Auth configuration | [auth.ts](nextjs-frontend/lib/auth.ts) |
| Server-to-backend session bridge | [auth-session.ts](nextjs-frontend/lib/auth-session.ts) |
| Auth identity migration | [auth-migrate.ts](nextjs-frontend/scripts/auth-migrate.ts) |
| Auth environment example | [.env.auth.example](nextjs-frontend/.env.auth.example) |
| Editor autosave, documents, image interaction | [notebook-editor.tsx](nextjs-frontend/app/dashboard/notebook-editor.tsx) |
| Frontend notebook actions | [notebook-actions.ts](nextjs-frontend/app/dashboard/notebook-actions.ts) |
| Notebook tools and research interface | [notebook-tools.tsx](nextjs-frontend/app/dashboard/notebook-tools.tsx) |
| Day One conversion | [dayone_import.py](fastapi_backend/app/dayone_import.py) |
| Import CLI | [import_dayone.py](fastapi_backend/commands/import_dayone.py) |
| Backend tests | [tests](fastapi_backend/tests) |
| Frontend tests | [__tests__](nextjs-frontend/__tests__) |
| Local service configuration | [docker-compose.yml](docker-compose.yml), [local override](docker-compose.journal-local.yml) |
| CI configuration | [ci.yml](.github/workflows/ci.yml) |
| Backup verification | [backup-verify.ps1](scripts/backup-verify.ps1) |

## Demonstration and rehearsal checklist

Use fictional or consented sample data. Keep credentials and personal journals out of screenshots and interview screen shares.

1. Open the provider-free demo or a dedicated demonstration account.
2. Create a world and an entry; show autosave and a persisted reload.
3. Add a second entry, link a selected alias, show preview and backlink.
4. Edit twice, show the latest-five revision controls, compare, and restore.
5. Add/edit an authored event and explain fictional versus actual dates.
6. Show an inline image and movement; explain the ImageKit live-validation and media-retention limits.
7. Show settings, writing goal, Firelight, and reduced-motion reasoning.
8. Explain auth/session revocation without revealing tokens or passwords.
9. Demonstrate retrieval and optional generation only with configured providers and intentional disclosure.
10. Run a small public research question, show sources/quotes/query trail, and explain the bounded deep mode.
11. Show workflow progress and describe stopped-worker and provider-failure behavior.
12. Finish with tests, deployment boundaries, backup coverage, and the next improvements.

Before an interview, recheck current versions, test results, credential-dependent behavior, and deployment status. This handbook records a point in time; the implementation and evidence should remain the source of truth.

