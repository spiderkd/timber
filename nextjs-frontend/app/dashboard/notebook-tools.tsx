"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { EntryRead, EventRead, ExploreRead, GroundedReport, MirrorRead, ResearchRead, WorkflowRead } from "@/app/openapi-client/types.gen";
import { BookOpen, ExternalLink, Search, ScrollText, X } from "lucide-react";
import * as api from "./notebook-actions";
import { WorldChat } from "./world-chat";

type Tab = "Chat with your world" | "Research" | "Explore" | "Pattern Mirror";

function CitedReport({ report, prefix }: { report: GroundedReport; prefix: string }) {
  return <div className="cited-report">{report.claims.map((claim, index) => <section key={index}><h3>{claim.heading}</h3><p>{claim.text} {[...new Set(claim.evidence.map(item => item.source))].map(source => <a className="citation" key={source} href={`#${prefix}-source-${source}`} aria-label={`Read source ${source}`}>[{source}]</a>)}</p><details><summary>Supporting evidence</summary>{claim.evidence.map((citation, n) => <blockquote key={n}>“{citation.quote}” <a href={`#${prefix}-source-${citation.source}`}>[{citation.source}]</a></blockquote>)}</details></section>)}{!report.claims.length && <p>No factual answer could be supported by the available sources.</p>}<section className="research-uncertainty"><h3>Evidence gaps & uncertainty</h3><p>{report.uncertainty || "Check source context before relying on this synthesis."}</p></section>{report.writing_exercise && <details><summary>Optional writing exercise · fictional</summary><p>{report.writing_exercise}</p></details>}</div>;
}

function familyLayout<T extends { id: string }>(nodes: T[], edges: { source_entry_id: string; target_entry_id: string }[]) {
  const ids = new Set(edges.flatMap(edge => [edge.source_entry_id, edge.target_entry_id]));
  const visible = nodes.filter(node => ids.has(node.id));
  const degree = new Map(visible.map(node => [node.id, edges.filter(edge => edge.target_entry_id === node.id).length]));
  const rank = new Map(visible.map(node => [node.id, 0]));
  const queue = visible.filter(node => degree.get(node.id) === 0).map(node => node.id);
  let visited = 0;
  while (queue.length) {
    const id = queue.shift()!;
    visited++;
    for (const edge of edges.filter(edge => edge.source_entry_id === id)) {
      rank.set(edge.target_entry_id, Math.max(rank.get(edge.target_entry_id) || 0, (rank.get(id) || 0) + 1));
      degree.set(edge.target_entry_id, (degree.get(edge.target_entry_id) || 0) - 1);
      if (degree.get(edge.target_entry_id) === 0) queue.push(edge.target_entry_id);
    }
  }
  const cycle = visited !== visible.length;
  const positions = new Map<string, { x: number; y: number }>();
  const levels = Math.max(0, ...rank.values()) + 1;
  const height = Math.max(480, levels * 110 + 60);
  if (!cycle) for (let level = 0; level < levels; level++) {
    const row = visible.filter(node => rank.get(node.id) === level);
    row.forEach((node, index) => positions.set(node.id, { x: 720 * (index + 1) / (row.length + 1), y: 60 + level * 110 }));
  }
  return { visible, positions, cycle, height };
}

export function NotebookTools({ worldId, worldName, entries, entryId, passage, initialTab, close, navigate }: { worldId: string; worldName: string; entries: EntryRead[]; entryId?: string; passage: string; initialTab: Tab; close: () => void; navigate: (id: string) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [tab, setTab] = useState<Tab>(initialTab);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [explore, setExplore] = useState<ExploreRead>();
  const [mirror, setMirror] = useState<MirrorRead>();
  const [runs, setRuns] = useState<WorkflowRead[]>([]);
  const [briefs, setBriefs] = useState<ResearchRead[]>([]);
  const [draftBrief, setDraftBrief] = useState<ResearchRead>();
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState<"quick" | "deep">("deep");
  const [includePassage, setIncludePassage] = useState(false);
  const [activeBrief, setActiveBrief] = useState<string>();
  const [familyOnly, setFamilyOnly] = useState(false);
  const [editingEvent, setEditingEvent] = useState<EventRead>();
  const [eventMessage, setEventMessage] = useState("");
  const eventForm = useRef<HTMLFormElement>(null);
  async function saveEvent(form: HTMLFormElement) {
    const data = new FormData(form);
    setEventMessage("");
    const payload = { title: String(data.get("title")).trim(), fictional_date: String(data.get("date")) || null, sort_order: Number(data.get("order")), description: String(data.get("description")) || null, entry_id: editingEvent?.entry_id ?? null };
    const result = await action(() => editingEvent ? api.updateEvent(worldId, editingEvent.id, payload) : api.createEvent(worldId, payload.title, payload.fictional_date || "", payload.sort_order, payload.description || ""));
    if (result) { setEditingEvent(undefined); form.reset(); setEventMessage(editingEvent ? "Event updated." : "Event saved. Ready for another."); }
  }

  const refresh = useCallback(async () => {
    const [graph, jobs, research] = await Promise.all([api.loadExplore(worldId), api.loadWorkflows(worldId), api.loadResearch(worldId)]);
    if (graph.ok) setExplore(graph.data); else setError(graph.message);
    if (jobs.ok) setRuns(jobs.data);
    if (research.ok) setBriefs(research.data);
  }, [worldId]);

  useEffect(() => { dialog.current?.showModal(); void refresh(); }, [refresh]);
  useEffect(() => {
    if (!runs.some(run => ["queued", "running"].includes(run.status))) return;
    const timer = setTimeout(() => { void refresh(); }, 5000);
    return () => clearTimeout(timer);
  }, [runs, refresh]);

  async function action<T>(request: () => Promise<{ ok: true; data: T } | { ok: false; message: string }>) {
    setBusy(true); setError("");
    try { const result = await request(); if (!result.ok) { setError(result.message); return undefined; } await refresh(); return result.data; }
    catch { setError("The request could not be completed. Please try again."); return undefined; }
    finally { setBusy(false); }
  }
  async function startResearch(searchNow: boolean) {
    setBusy(true); setError("");
    try {
      const created = await api.createResearch(worldId, includePassage ? entryId : undefined, includePassage ? passage : "", question.trim(), mode);
      if (!created.ok) { setError(created.message); return; }
      setActiveBrief(created.data.id);
      setDraftBrief(created.data);
      if (searchNow) {
        const approved = await api.approveResearch(created.data.id, created.data.question);
        if (!approved.ok) setError(approved.message);
        else setDraftBrief(undefined);
      }
      await refresh();
    } catch { setError("Research could not be started. Your question remains here; try again."); }
    finally { setBusy(false); }
  }
  const viewedBrief = briefs.find(brief => brief.id === activeBrief) || briefs[0];
  function downloadBrief(brief: ResearchRead) {
    const text = `# ${brief.question}\n\n${brief.sourced_facts || ""}\n\n## Evidence gaps\n${brief.uncertainty || ""}\n\n## Sources\n${brief.sources.map((source, index) => `[${index + 1}] ${String(source.title)}\n${String(source.url)}\nRetrieved: ${String(source.retrieved_at)}`).join("\n\n")}`;
    const url = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
    const link = document.createElement("a"); link.href = url; link.download = "research-report.md"; link.click(); URL.revokeObjectURL(url);
  }
  const title = (id: string) => entries.find(entry => entry.id === id)?.title || "Archived page";
  const allNodes = explore?.entries || [];
  const edges = familyOnly ? (explore?.relationships || []).filter(edge => edge.relationship_type.toLowerCase() === "parent of") : [...(explore?.links || []), ...(explore?.relationships || [])];
  const family = familyLayout(allNodes, edges);
  const nodes = familyOnly ? family.visible : allNodes;
  const circular = new Map(nodes.map((node, index) => [node.id, { x: 360 + 260 * Math.cos(2 * Math.PI * index / Math.max(1, nodes.length)), y: 240 + 170 * Math.sin(2 * Math.PI * index / Math.max(1, nodes.length)) }]));

  const positions = familyOnly && !family.cycle ? family.positions : circular;

  return <dialog ref={dialog} className="notebook-tools" aria-labelledby="notebook-tools-title" onCancel={close} onClose={close}>
    <header><div><span className="tools-world">{tab === "Research" ? "The research desk" : tab === "Chat with your world" ? "At the writing table" : "Your world, connected"}</span><h2 id="notebook-tools-title">{tab}</h2></div><button onClick={close} aria-label="Close notebook tools"><X size={18} /> Close</button></header>
    <nav aria-label="World tools">{(["Chat with your world", "Research", "Explore", "Pattern Mirror"] as Tab[]).map(name => <button key={name} aria-pressed={tab === name} onClick={() => setTab(name)}>{name}</button>)}</nav>
    {error && <p className="notebook-banner" role="alert">{error}</p>}
    <section hidden={tab !== "Chat with your world"}><WorldChat worldId={worldId} worldName={worldName} entries={entries} active={tab === "Chat with your world"} navigate={navigate} /></section>
    {tab === "Research" && <>
      <div className="research-workspace"><aside className="research-compose"><h3>Follow your curiosity.</h3><p>History, cultures, places, or how something works. Research any topic without leaving your writing desk.</p>
      <form onSubmit={event => { event.preventDefault(); void startResearch(true); }}><label htmlFor="research-question">What would you like to understand?</label><textarea id="research-question" value={question} onChange={event => setQuestion(event.target.value)} placeholder="How did the Mughal Empire govern its provinces under Akbar? Compare administration, taxation, and everyday life." minLength={3} maxLength={2000} required />
      <fieldset className="research-modes"><legend>Research depth</legend><label><input type="radio" name="research-mode" value="quick" checked={mode === "quick"} onChange={() => setMode("quick")} /><span><strong>Quick look</strong><small>One search · up to 5 sources</small></span></label><label><input type="radio" name="research-mode" value="deep" checked={mode === "deep"} onChange={() => setMode("deep")} /><span><strong>Deep research</strong><small>Up to 4 searches · up to 18 sources</small></span></label></fieldset>
      {passage && entryId && <details><summary>Link a private notebook passage</summary><label><input type="checkbox" checked={includePassage} onChange={event => setIncludePassage(event.target.checked)} /> Save this passage alongside the report</label><blockquote>{passage}</blockquote><small>The passage stays private and is not sent to research providers.</small></details>}
      <p className="privacy-note">Research topic sends this question to Tavily and the generation provider. Deep research also searches related questions derived from it. Notebook pages are not included. Provider credits apply; deep research uses more.</p>
      <div className="research-actions"><button className="primary-action" disabled={busy || question.trim().length < 3}><Search size={16} /> {busy ? "Starting…" : "Research topic"}</button><button type="button" disabled={busy || question.trim().length < 3} onClick={() => void startResearch(false)}>Save draft</button></div></form>
      {draftBrief && <section><h3>Saved private draft</h3><p>{draftBrief.question}</p><small>{draftBrief.mode === "deep" ? "Deep research" : "Quick look"}</small><button disabled={busy} onClick={() => void action(() => api.approveResearch(draftBrief.id, draftBrief.question)).then(run => run && setDraftBrief(undefined))}>Approve saved question and research</button></section>}
      <section className="research-library"><h3><BookOpen size={17} /> Your research shelf</h3>{briefs.map(brief => <button key={brief.id} aria-pressed={viewedBrief?.id === brief.id} onClick={() => { setActiveBrief(brief.id); if (brief.status === "draft") setDraftBrief(brief); }}><strong>{brief.question}</strong><small>{brief.mode === "deep" ? "Deep" : "Quick"} · {brief.status}</small></button>)}{!briefs.length && <p>Your reports will be saved here, ready to return to.</p>}</section></aside>
      <section className="research-reading" aria-live="polite">{!viewedBrief ? <div className="research-empty"><ScrollText size={38} /><h3>A little knowledge opens a whole world.</h3><p>Ask a question to gather sources, compare evidence, and build a cited report. No text selection needed.</p><button onClick={() => setQuestion("How did the Mughal Empire govern its provinces under Akbar? Compare administration and taxation using scholarly or museum sources.")}>Try a Mughal history question</button></div> : <>
        <header><div><small>{viewedBrief.mode === "deep" ? "Deep research" : "Quick look"} · {viewedBrief.status}</small><h3>{viewedBrief.question}</h3></div>{viewedBrief.status === "completed" && <button onClick={() => downloadBrief(viewedBrief)}>Download report</button>}</header>
        {["queued", "running"].includes(viewedBrief.status) && <p role="status" className="research-progress">Gathering and comparing evidence… {String(runs.find(run => run.result_data.brief_id === viewedBrief.id || run.entry_id === viewedBrief.entry_id && run.kind === "research" && run.status === "running")?.result_data.stage || "Your research is queued. You can close this desk and keep writing.")}</p>}
        {viewedBrief.status === "failed" && <p role="alert">Research needs attention. Review the workflow message below and retry when ready.</p>}
        {viewedBrief.report ? <><p className="research-disclaimer">AI synthesis from the sources below. Citation numbers and supporting quotes are checked; interpretation can still be mistaken.</p><CitedReport report={viewedBrief.report} prefix={viewedBrief.id} /></> : viewedBrief.sourced_facts && <><h3>Collected source excerpts</h3><p className="preserve-lines">{viewedBrief.sourced_facts}</p><p>{viewedBrief.uncertainty}</p></>}
        {viewedBrief.sources.length > 0 && <section className="research-sources"><h3>Sources · {viewedBrief.sources.length}</h3><p>Read the saved excerpts and fetched text here. Original pages are available when you need their full context.</p>{viewedBrief.sources.map((source, index) => <details key={index} id={`${viewedBrief.id}-source-${index + 1}`}><summary>[{index + 1}] {String(source.title)}</summary><a href={String(source.url)} target="_blank" rel="noreferrer">Open original source <ExternalLink size={13} /></a><small className="source-url">{String(source.url)} · retrieved {String(source.retrieved_at).slice(0, 10)}</small><blockquote>{String(source.excerpt || "")}</blockquote>{Boolean(source.fetched_text) && <details><summary>Read saved source text</summary><div className="fetched-source">{String(source.fetched_text)}</div></details>}</details>)}</section>}
        {(viewedBrief.search_queries || []).length > 0 && <details><summary>Search trail</summary><ol>{(viewedBrief.search_queries || []).map((item, index) => <li key={index}>{item}</li>)}</ol></details>}
        {viewedBrief.status === "completed" && <button onClick={() => { setQuestion(`${viewedBrief.question}\nFollow-up: `); document.getElementById("research-question")?.focus(); }}>Ask a follow-up</button>}
      </>}</section></div>
    </>}
    {tab === "Explore" && <>
      <p>Saved page links and explicit relationships. Fictional chronology is independent of writing timestamps.</p>
      <label><input type="checkbox" checked={familyOnly} onChange={event => setFamilyOnly(event.target.checked)} /> Family relationships only</label>
      {familyOnly && family.cycle && <p role="alert">The parent relationships contain a cycle. Showing the relationship map until it is corrected.</p>}
      <svg className="world-map" viewBox={`0 0 720 ${familyOnly && !family.cycle ? family.height : 480}`} role="img" aria-label={familyOnly ? "Family relationship map" : "World relationship map"}>
        <defs><marker id="relationship-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#79917e" /></marker></defs>
        {edges.map(edge => { const source = positions.get(edge.source_entry_id); const target = positions.get(edge.target_entry_id); return source && target ? <line key={edge.id} x1={source.x} y1={source.y} x2={target.x} y2={target.y} stroke="#a8bba9" markerEnd="url(#relationship-arrow)" /> : null; })}
        {nodes.map(node => { const point = positions.get(node.id)!; return <g key={node.id}><circle cx={point.x} cy={point.y} r={8} fill="#48715a" /><text x={point.x} y={point.y + 24} textAnchor="middle" fontSize={12} fill="#20362b">{node.title.slice(0, 28)}</text></g>; })}
      </svg>
      <section><h3>{familyOnly ? "Family tree" : "Relationships"}</h3>{edges.map(edge => <p key={edge.id}><button onClick={() => navigate(edge.source_entry_id)}>{title(edge.source_entry_id)}</button> {"relationship_type" in edge ? edge.relationship_type : "links to"} <button onClick={() => navigate(edge.target_entry_id)}>{title(edge.target_entry_id)}</button>{"relationship_type" in edge && <button disabled={busy} onClick={() => void action(() => api.removeRelationship(worldId, edge.id))}>Remove</button>}</p>)}{familyOnly && !edges.length && <p>Add a “parent of” relationship to build a family tree.</p>}</section>
      <form onSubmit={event => { event.preventDefault(); const data = new FormData(event.currentTarget); void action(() => api.createRelationship(worldId, String(data.get("source")), String(data.get("target")), String(data.get("type")))); }}><h3>Add relationship</h3><label>From<select name="source" required>{entries.map(entry => <option key={entry.id} value={entry.id}>{entry.title}</option>)}</select></label><label>Relationship<input name="type" placeholder="parent of" required maxLength={80} /></label><label>To<select name="target" required>{entries.map(entry => <option key={entry.id} value={entry.id}>{entry.title}</option>)}</select></label><button disabled={busy || entries.length < 2}>Save relationship</button></form>
      <section className="timeline-events"><h3>Fictional timeline</h3>{explore?.events.map(event => <article key={event.id}><h4>{event.fictional_date || "Undated"} · {event.title}</h4><p>{event.description}</p><div className="event-actions">{event.entry_id && <button onClick={() => navigate(event.entry_id!)}>Open page</button>}<button disabled={busy} onClick={() => { setEditingEvent(event); setEventMessage(""); requestAnimationFrame(() => { eventForm.current?.scrollIntoView({ block: "nearest" }); eventForm.current?.querySelector<HTMLInputElement>('input[name="title"]')?.focus(); }); }}>Edit event</button><button disabled={busy} onClick={async () => { const result = await action(async () => { const response = await api.removeEvent(worldId, event.id); return response.ok ? { ok: true as const, data: true } : response; }); if (result && editingEvent?.id === event.id) setEditingEvent(undefined); }}>Remove event</button></div></article>)}</section>
      <form ref={eventForm} key={editingEvent?.id || "new-event"} className="timeline-form" onSubmit={event => { event.preventDefault(); void saveEvent(event.currentTarget); }}><h3>{editingEvent ? "Edit event" : "Add authored event"}</h3>{eventMessage && <p role="status">{eventMessage}</p>}<fieldset disabled={busy}><label>Title<input name="title" maxLength={240} defaultValue={editingEvent?.title || ""} required /></label><label>Fictional date<input name="date" placeholder="Year 12, first winter" maxLength={120} defaultValue={editingEvent?.fictional_date || ""} /></label><label>Chronology order<input name="order" type="number" step="any" defaultValue={editingEvent?.sort_order ?? 0} required /></label><label>Description<textarea name="description" defaultValue={editingEvent?.description || ""} /></label><div className="event-actions"><button>{editingEvent ? "Save changes" : "Save event"}</button>{editingEvent && <button type="button" onClick={() => { setEditingEvent(undefined); setEventMessage(""); }}>Cancel edit</button>}</div></fieldset></form>
    </>}
    {tab === "Pattern Mirror" && <>
      <p>A descriptive reflection on recurring words, entry types, and writing days. No creativity scores.</p><button disabled={busy} onClick={() => void action(() => api.loadMirror(worldId)).then(result => result && setMirror(result))}>Reflect on this world</button>
      {mirror && <section><p>You wrote on {mirror.writing_days} days in the last 30 days (UTC).</p><h3>Recurring words</h3>{mirror.themes.map((theme, index) => <article key={index}><h4>{String(theme.term)} · {String(theme.entries)} entries</h4>{(theme.evidence as { entry_id: string; title: string; passage: string }[]).map((evidence, index) => <blockquote key={index}><button onClick={() => navigate(evidence.entry_id)}>{evidence.title}</button><p>{evidence.passage}</p></blockquote>)}</article>)}<h3>Entry types</h3>{Object.entries(mirror.entry_types).map(([type, count]) => <p key={type}>{type.replaceAll("_", " ")}: {count}</p>)}<p>Unexplored types: {mirror.neglected_types.join(", ").replaceAll("_", " ") || "All types are represented."}</p><h3>One exercise</h3><p>{mirror.exercise}</p></section>}
    </>}
    {(["Chat with your world", "Research"] as Tab[]).includes(tab) && <details className="world-workflows"><summary>Background workflows</summary>{runs.map(run => <article key={run.id}><p>{run.kind} · {run.status} · attempt {run.attempts}/3 · {String(run.result_data.stage || "waiting")}</p>{run.error && <p>{run.error}</p>}{["queued", "running"].includes(run.status) && <button disabled={busy} onClick={() => void action(() => api.controlWorkflow(run.id, "cancel"))}>Cancel</button>}{["failed", "cancelled"].includes(run.status) && <button disabled={busy} onClick={() => void action(() => api.controlWorkflow(run.id, "retry"))}>Retry</button>}</article>)}{!runs.length && <p>No queued workflows. Start the worker when enabling providers.</p>}</details>}
  </dialog>;
}
