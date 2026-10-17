# Feature walkthrough

## Explore without an account

Open `/demo` for personal or `/demo/iron-ember` for the complete fantasy chronicle. Switch worlds in the sidebar. Read an entry, follow a linked page or hover/focus its link for a preview. Try editing; reloading restores the published version. Samples are safe fictional/curated data, not an account with access to private writing.

Idea Atlas suggested questions display precomputed real semantic passages and distances. Embeddings shows the published model/counts and distinguishes local drafts from indexed text. Custom guest questions use labelled text matching. Relations in Iron & Ember can be limited to a story day and character; the full reference profiles contain published-arc spoilers. Research shows attributed notes and limitations. Story Plan lists all thirty completed fantasy entries; the calendar shows thirty fictional dates.

## Write privately

Register, read verification email in local Mailhog, and sign in. Create a world and a journal, character, location, faction, magic-system or note entry. Write and wait for **Saved**, then reload to confirm persistence. Use account/settings controls for the daily goal; Firelight is a browser preference, and reduced motion disables its animation.

Select text such as a character alias and attach an entry link, or type `[[` and explicitly choose the destination. Duplicate titles show disambiguating information. Follow the link and return through Backlinks. Rename the destination to demonstrate that UUID identity preserves the connection.

Make several edits, open the latest-five revision list, reveal older revisions, compare a revision and restore it. Restore creates a new revision. On conflicts or failures, retain/download the draft instead of overwriting another session's saved version.

## Images and export

Choose an image, then click **Upload image** with ImageKit configured. Watch transfer, provider storage and save states. Insert/move the image inside the editor and verify persistence after reload. Add a caption and source. Private uploads use authenticated delivery; an arbitrary HTTPS image URL remains externally hosted.

Download Markdown for readable active content or JSON for the full world record. Media references are not image-byte backups. See [import](day-one-import.md) and [backup](self-hosting.md#backup-and-restore) for recovery boundaries.

## Chat with your world and research

With OpenAI configured and the worker running, change an entry from Draft to **Canon**. This queues its saved revision for embedding automatically; creating a nonempty canon entry does the same. Subsequent edits do not automatically send text again: click **Embed this** beside JSON and Markdown to save and embed the latest revision. Missing configuration does not block saving canon. Existing canon can be indexed with the same button.

Open **Chat with your world**. The canon shelf shows how many entries are ready. Ask a question and follow up in the same conversation. Each generated answer cites source pages and exposes exact passages; clicking a source opens its entry. Chat retrieves only current embedded canon in the selected world, excluding drafts, archived pages, other worlds and stale revisions. Recent conversation provides context, never evidence. Questions and matching passages go to the configured providers. Chat remains in the open tools window and can be cleared; it is not a saved chat archive. Connection suggestions have been removed from this screen; authored relationships remain in Explore.

Open Research and ask an independent topic question; selected notebook text is optional. **Save draft** stays private. **Research topic** approves the visible question for public search. Quick mode uses one search; deep mode can add focused searches. Follow workflow progress, then inspect the saved report's sources, exact supporting quotations, uncertainty, query trail and follow-ups. Download Markdown. Research sends the question/public evidence, not the optional associated private passage.

A stopped worker leaves jobs queued. Missing credentials or exhausted retries should be reported as workflow failures, not presented as completed reports. Citation attribution is inspectable but does not establish historical truth.

## Connections, events and reflection

Open Explore to add explicit relationships. `parent of` relationships support the family layout and cycle detection. Add a timeline event with a fictional date/order, save it, then edit it; the add form clears after a successful save. Fictional chronology is separate from database edit timestamps.

Request Pattern Mirror for recurring words/evidence, unrepresented types and writing days. It is descriptive reflection, not a model-generated personality assessment or creativity score.

For a private demonstration, use a dedicated fictional account. The optional [local walkthrough video](hearth-walkthrough.webm) records an earlier fictional QA run; its provider labels may predate the OpenAI/ImageKit migration. Current setup is in [providers](provider-migration.md). Keep personal journals, tokens and secrets out of recordings.
