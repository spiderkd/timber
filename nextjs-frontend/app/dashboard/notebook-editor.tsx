/* eslint-disable @next/next/no-img-element -- User attachments may use arbitrary HTTPS hosts; render directly without a server image proxy. */
"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { EditorContent, useEditor, type Editor } from "@tiptap/react";
import { createPortal } from "react-dom";
import StarterKit from "@tiptap/starter-kit";
import Placeholder from "@tiptap/extension-placeholder";
import Image from "@tiptap/extension-image";
import { ArrowDown, ArrowUp, BookOpen, Bold, Check, Compass, Feather, Flame, ImagePlus, Italic, Link2, List, Network, Plus, Search, ScrollText, Settings, Sparkles, Underline } from "lucide-react";
import type { ActivityRead, AttachmentRead, EntryRead, EntryType, LinkRead, RevisionRead, WorldRead } from "@/app/openapi-client/types.gen";
import * as api from "./notebook-actions";
import { EntryEmbedding } from "./entry-embedding";
import { NotebookTools } from "./notebook-tools";
import { uploadImage } from "./upload-image";
import { AccountSettings } from "./account-settings";

const emptyDoc = { type: "doc", content: [{ type: "paragraph" }] };
const types: EntryType[] = ["journal", "character", "location", "faction", "magic_system", "note"];
type Draft = Pick<EntryRead, "title" | "entry_type" | "status" | "content" | "plain_text">;
type DocNode = { type?: string; text?: string; attrs?: Record<string, unknown>; marks?: { type: string; attrs?: Record<string, unknown> }[]; content?: DocNode[] };
function imageSources(node: DocNode): string[] {
  return [...(node.type === "image" && typeof node.attrs?.src === "string" ? [node.attrs.src] : []), ...(node.content || []).flatMap(imageSources)];
}
function journalDate(entry: EntryRead) {
  const zone = entry.import_metadata?.timeZone;
  try { return new Intl.DateTimeFormat(undefined, { dateStyle: "long", timeZone: typeof zone === "string" ? zone : undefined }).format(new Date(entry.created_at)); }
  catch { return new Date(entry.created_at).toLocaleDateString(); }
}
function markdown(node: DocNode): string {
  if (node.type === "image") return `![${String(node.attrs?.alt || "Photo")}](${String(node.attrs?.src || "")})\n\n`;
  if (node.type === "text") {
    let text = (node.text || "").replace(/([\\`*_[\]<>])/g, "\\$1");
    for (const mark of node.marks || []) {
      if (mark.type === "bold") text = `**${text}**`;
      if (mark.type === "italic") text = `*${text}*`;
      if (mark.type === "strike") text = `~~${text}~~`;
      if (mark.type === "code") text = "`" + (node.text || "") + "`";
      if (mark.type === "link") text = `[${text}](${mark.attrs?.href || ""})`;
    }
    return text;
  }
  const children = (node.content || []).map(markdown);
  if (node.type === "hardBreak") return "  \n";
  if (node.type === "heading") return "#".repeat(Number(node.attrs?.level || 2)) + " " + children.join("") + "\n\n";
  if (node.type === "bulletList") return children.map(text => `- ${text.trim().replaceAll("\n", "\n  ")}`).join("\n") + "\n\n";
  if (node.type === "orderedList") return children.map((text, index) => `${Number(node.attrs?.start || 1) + index}. ${text.trim().replaceAll("\n", "\n   ")}`).join("\n") + "\n\n";
  if (node.type === "blockquote") return children.join("").trim().split("\n").map(line => `> ${line}`).join("\n") + "\n\n";
  if (node.type === "codeBlock") return "```" + (node.attrs?.language || "") + "\n" + (node.content || []).map(child => child.text || "").join("") + "\n```\n\n";
  if (node.type === "horizontalRule") return "---\n\n";
  return children.join("") + (node.type === "paragraph" ? "\n\n" : "");
}
const label = (type: string) => type.replaceAll("_", " ");

function wikiSelection(editor: Editor) {
  const { from, to, $from } = editor.state.selection;
  const before = $from.parent.textBetween(0, $from.parentOffset, " ");
  const match = before.match(/\[\[([^[\]]*)$/);
  return match && from === to ? { from: from - match[0].length, to, query: match[1] } : undefined;
}

function download(name: string, content: string, mime = "application/json") {
  const url = URL.createObjectURL(new Blob([content], { type: mime }));
  const anchor = document.createElement("a"); anchor.href = url; anchor.download = name; anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function NotebookEditor() {
  const [tools, setTools] = useState<"Chat with your world" | "Research" | "Explore" | "Pattern Mirror">();
  const [selectedPassage, setSelectedPassage] = useState("");
  const [worlds, setWorlds] = useState<WorldRead[]>([]);
  const [world, setWorld] = useState<WorldRead>();
  const [entries, setEntries] = useState<EntryRead[]>([]);
  const [selected, setSelected] = useState<EntryRead>();
  const [draft, setDraft] = useState<Draft>();
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [contextError, setContextError] = useState("");
  const [offline, setOffline] = useState(false);
  const [version, setVersion] = useState(0);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const [atmosphere, setAtmosphere] = useState(true);
  useEffect(() => { try { setAtmosphere(localStorage.getItem("notebook-atmosphere") !== "off"); } catch { /* Browser storage is optional. */ } }, []);
  const [links, setLinks] = useState<LinkRead[]>([]);
  const [backlinks, setBacklinks] = useState<LinkRead[]>([]);
  const [revisions, setRevisions] = useState<RevisionRead[]>([]);
  const [revisionLimit, setRevisionLimit] = useState(5);
  const [comparison, setComparison] = useState<RevisionRead>();
  const [attachments, setAttachments] = useState<AttachmentRead[]>([]);
  const [activity, setActivity] = useState<ActivityRead[]>([]);
  const [goal, setGoal] = useState(300);
  const [wiki, setWiki] = useState<{ from: number; to: number; query: string }>();
  const [showLinkPicker, setShowLinkPicker] = useState(false);
  const [linkQuery, setLinkQuery] = useState("");
  const [showImage, setShowImage] = useState(false);
  const [imageUrl, setImageUrl] = useState("");
  const [caption, setCaption] = useState("");
  const [sourceUrl, setSourceUrl] = useState("");
  const [imageFile, setImageFile] = useState<File>();
  const [uploadProgress, setUploadProgress] = useState<number>();
  const [uploadStatus, setUploadStatus] = useState("");
  const [imageSelected, setImageSelected] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [linkText, setLinkText] = useState("");
  const linkSelection = useRef<{ from: number; to: number } | undefined>(undefined);
  const [preview, setPreview] = useState<{ id: string; left: number; top: number }>();
  const previewTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const imagePosition = useRef<number | undefined>(undefined);
  const operation = useRef(false);
  const current = useRef<EntryRead | undefined>(undefined);
  const draftRef = useRef<Draft | undefined>(undefined);
  const edited = useRef(0);
  const persisted = useRef(0);
  const flight = useRef<Promise<boolean> | undefined>(undefined);
  const blocked = useRef(false);
  const loadingContent = useRef(false);
  const alive = useRef(true);
  const navigateLink = useRef<((id: string) => Promise<void>) | undefined>(undefined);

  const change = useCallback((patch: Partial<Draft>) => {
    if (!draftRef.current || operation.current) return;
    draftRef.current = { ...draftRef.current, ...patch };
    edited.current += 1;
    setDraft(draftRef.current); setVersion(edited.current);
  }, []);

  const editor = useEditor({
    extensions: [StarterKit.configure({ link: { protocols: ["entry"], openOnClick: false, HTMLAttributes: { class: "wiki-link" } } }), Image.configure({ allowBase64: false, HTMLAttributes: { class: "journal-photo" } }), Placeholder.configure({ placeholder: "Begin where the world is alive…" })],
    immediatelyRender: false,
    content: emptyDoc,
    editorProps: {
      attributes: { class: "document-prose", "aria-label": "Entry content" },
      handleClick: (_view, _position, event) => {
        const anchor = (event.target as HTMLElement).closest("a");
        const href = anchor?.getAttribute("href");
        if (href?.startsWith("entry:")) { event.preventDefault(); void navigateLink.current?.(href.slice(6)); return true; }
        return false;
      },
    },
    onSelectionUpdate: ({ editor }) => { setWiki(wikiSelection(editor)); setImageSelected(editor.isActive("image")); },
    onUpdate: ({ editor }) => {
      if (loadingContent.current) return;
      change({ content: JSON.parse(JSON.stringify(editor.getJSON())), plain_text: editor.getText() });
      setWiki(wikiSelection(editor));
    },
  });

  useEffect(() => { editor?.setEditable(!busy && !loading, false); }, [editor, busy, loading]);

  const refreshContext = useCallback(async (id: string) => {
    const result = await api.loadContext(id);
    if (!alive.current || current.current?.id !== id) return;
    if (!result.ok) { setContextError(result.message); return; }
    setContextError(""); setLinks(result.data.links); setBacklinks(result.data.backlinks); setRevisions(result.data.revisions); setAttachments(result.data.attachments);
  }, []);
  const refreshActivity = useCallback(async (worldId: string) => {
    const result = await api.loadActivity(worldId, -new Date().getTimezoneOffset());
    if (alive.current && result.ok) setActivity(result.data);
  }, []);

  const installEntry = useCallback((entry?: EntryRead) => {
    current.current = entry; draftRef.current = entry ? { title: entry.title, entry_type: entry.entry_type, status: entry.status, content: entry.content, plain_text: entry.plain_text } : undefined;
    edited.current = 0; persisted.current = 0; blocked.current = false;
    setSelected(entry); setDraft(draftRef.current); setVersion(0); setError(""); setComparison(undefined); setWiki(undefined); setShowLinkPicker(false); setShowImage(false);
    setLinks([]); setBacklinks([]); setRevisions([]); setRevisionLimit(5); setAttachments([]);
    setImageFile(undefined); setUploadProgress(undefined); setUploadStatus(""); setImageSelected(false); imagePosition.current = undefined; linkSelection.current = undefined; setLinkText(""); setPreview(undefined);
    loadingContent.current = true;
    editor?.commands.setContent(entry?.content?.type ? entry.content : emptyDoc, { emitUpdate: false });
    loadingContent.current = false;
    if (entry) void refreshContext(entry.id);
  }, [editor, refreshContext]);

  const flush = useCallback(async (): Promise<boolean> => {
    if (flight.current) return flight.current;
    if (blocked.current) return false;
    if (edited.current === persisted.current) return true;
    const job = async () => {
      setSaving(true);
      try {
        while (current.current && draftRef.current && edited.current !== persisted.current) {
          if (!draftRef.current.title.trim()) { setError("Give this entry a title before saving."); return false; }
          const snapshotVersion = edited.current;
          const snapshot = { ...draftRef.current };
          const entry = current.current;
          const result = await api.saveEntry(entry.id, { ...snapshot, expected_revision: entry.revision_number });
          if (!result.ok) { blocked.current = result.status === 409 || result.status === 401; setError(result.message); return false; }
          current.current = result.data; persisted.current = snapshotVersion;
          setSelected(result.data); setEntries(items => items.map(item => item.id === entry.id ? result.data : item)); setError("");
        }
        if (current.current) { void refreshContext(current.current.id); void refreshActivity(current.current.world_id); }
        return true;
      } catch { setError("The save request failed. Keep this tab open, then retry or download your draft."); return false; } finally { setSaving(false); }
    };
    flight.current = job();
    try { return await flight.current; } finally { flight.current = undefined; }
  }, [refreshActivity, refreshContext]);

  useEffect(() => {
    if (!version) return;
    const timer = setTimeout(() => { void flush(); }, 900);
    return () => clearTimeout(timer);
  }, [version, flush]);

  useEffect(() => {
    alive.current = true;
    const unload = (event: BeforeUnloadEvent) => { if (edited.current !== persisted.current || flight.current) { event.preventDefault(); event.returnValue = ""; } };
    const connection = () => setOffline(!navigator.onLine);
    connection(); window.addEventListener("beforeunload", unload); window.addEventListener("online", connection); window.addEventListener("offline", connection);
    return () => { alive.current = false; window.removeEventListener("beforeunload", unload); window.removeEventListener("online", connection); window.removeEventListener("offline", connection); };
  }, []);

  useEffect(() => {
    if (!editor) return;
    let cancelled = false;
    async function load() {
      const [result, writingGoal] = await Promise.all([api.loadWorlds(), api.loadGoal()]);
      if (cancelled) return;
      if (writingGoal.ok) setGoal(writingGoal.data.daily_goal ?? 300);
      if (!result.ok) { setError(result.message); setLoading(false); return; }
      setWorlds(result.data);
      const first = result.data[0]; setWorld(first);
      if (first) {
        const items = await api.loadEntries(first.id);
        if (cancelled) return;
        if (items.ok) { setEntries(items.data); installEntry(items.data[0]); } else setError(items.message);
        void refreshActivity(first.id);
      }
      setLoading(false);
    }
    void load();
    return () => { cancelled = true; };
  }, [editor, installEntry, refreshActivity]);

  function beginOperation() {
    if (operation.current) return false;
    operation.current = true;
    editor?.setEditable(false, false);
    setBusy(true);
    return true;
  }
  function endOperation() {
    operation.current = false;
    editor?.setEditable(true, false);
    setBusy(false);
  }
  async function openTools(tab: "Chat with your world" | "Research" | "Explore" | "Pattern Mirror") {
    const selection = editor?.state.selection;
    const passage = selection && editor ? editor.state.doc.textBetween(selection.from, selection.to, "\n") : "";
    if (!beginOperation()) return;
    try { if (await flush()) { setSelectedPassage(passage); setTools(tab); } } finally { endOperation(); }
  }
  async function switchWorld(id: string) {
    if (!beginOperation()) return;
    try {
      if (!await flush()) return;
      const result = await api.loadEntries(id);
      if (!result.ok) { setError(result.message); return; }
      setWorld(worlds.find(item => item.id === id)); setEntries(result.data); installEntry(result.data[0]); void refreshActivity(id);
    } finally { endOperation(); }
  }
  async function createWorld() {
    const name = window.prompt("World name"); if (!name?.trim()) return;
    if (!beginOperation()) return;
    try {
      if (!await flush()) return;
      const result = await api.addWorld(name.trim());
      if (!result.ok) { setError(result.message); return; }
      setWorlds(items => [...items, result.data]); setWorld(result.data); setEntries([]); installEntry(undefined); setActivity([]);
    } finally { endOperation(); }
  }
  async function createEntry() {
    if (!world) return;
    if (!beginOperation()) return;
    try {
      if (!await flush()) return;
      const result = await api.addEntry(world.id, { title: "Untitled entry", entry_type: "journal", content: emptyDoc, plain_text: "" });
      if (!result.ok) { setError(result.message); return; }
      setEntries(items => [result.data, ...items]); installEntry(result.data);
    } finally { endOperation(); }
  }
  async function openEntry(id: string) {
    const target = entries.find(item => item.id === id); if (!target || target.id === current.current?.id) return;
    if (!beginOperation()) return;
    try { if (await flush()) installEntry(target); } finally { endOperation(); }
  }
  navigateLink.current = openEntry;
  async function archive() {
    if (!selected || !window.confirm(`Archive “${draft?.title}”? It will remain in your JSON export.`)) return;
    if (!beginOperation()) return;
    try {
      if (!await flush() || !current.current) return;
      const result = await api.saveEntry(current.current.id, { is_archived: true, expected_revision: current.current.revision_number });
      if (!result.ok) { setError(result.message); return; }
      const remaining = entries.filter(item => item.id !== selected.id); setEntries(remaining); installEntry(remaining[0]);
    } finally { endOperation(); }
  }
  async function restore(number: number) {
    if (!beginOperation()) return;
    try {
      if (!await flush() || !current.current) return;
      const result = await api.restoreEntry(current.current.id, number, current.current.revision_number);
      if (!result.ok) { setError(result.message); return; }
      setEntries(items => items.map(item => item.id === result.data.id ? result.data : item)); installEntry(result.data);
    } finally { endOperation(); }
  }
  async function exportNotebook(format: "json" | "md") {
    if (!world) return;
    if (!beginOperation()) return;
    try {
      if (!await flush()) return;
      const result = await api.downloadWorld(world.id);
      if (!result.ok) { setError(result.message); return; }
      const content = format === "json" ? JSON.stringify(result.data, null, 2) : `# ${world.name}\n\n` + result.data.entries.filter(item => !item.is_archived).map(item => `## ${item.title}\n\n${markdown(item.content) || item.plain_text}\n\n` + (result.data.attachments ?? []).filter(image => image.entry_id === item.id && !imageSources(item.content).includes(image.secure_url)).map(image => `![${image.caption || "Image"}](${image.secure_url})\n${image.source_url ? `Source: ${image.source_url}\n` : ""}`).join("\n")).join("\n");
      download(`world-${world.id}.${format}`, content, format === "md" ? "text/markdown" : "application/json");
    } finally { endOperation(); }
  }
  function insertLink(target: EntryRead) {
    if (!editor) return;
    if (wiki) editor.chain().focus().insertContentAt({ from: wiki.from, to: wiki.to }, { type: "text", text: target.title, marks: [{ type: "link", attrs: { href: `entry:${target.id}` } }] }).run();
    else if (linkSelection.current && linkSelection.current.from !== linkSelection.current.to) editor.chain().focus().setTextSelection(linkSelection.current).setLink({ href: `entry:${target.id}` }).run();
    else editor.chain().focus().insertContent({ type: "text", text: target.title, marks: [{ type: "link", attrs: { href: `entry:${target.id}` } }] }).run();
    editor.chain().setTextSelection(editor.state.selection.to).unsetMark("link", { extendEmptyMarkRange: false }).run(); setWiki(undefined); setShowLinkPicker(false); linkSelection.current = undefined; setLinkText("");
  }
  async function addImage(file?: File) {
    if (!current.current || !editor) return;
    const entryId = current.current.id; if (!beginOperation()) return; setError("");
    let inserted: AttachmentRead | undefined;
    try {
      if (!await flush()) return;
      if (file) {
        if (!["image/png", "image/jpeg", "image/gif", "image/webp"].includes(file.type) || file.size > 10 * 1024 * 1024) throw new Error("Choose a PNG, JPEG, GIF, or WebP image up to 10 MB.");
        setUploadProgress(0); setUploadStatus("Sending image…");
        const data = new FormData(); data.append("file", file); data.append("caption", caption); data.append("source_url", sourceUrl);
        inserted = await uploadImage(`/api/entries/${entryId}/images`, data, setUploadProgress, () => { setUploadProgress(100); setUploadStatus("Saving privately to ImageKit…"); });
      } else {
        const result = await api.attachImage(entryId, { secure_url: imageUrl, caption: caption || null, source_url: sourceUrl || null });
        if (!result.ok) throw new Error(result.message);
        inserted = result.data;
      }
      const attachment = inserted;
      setAttachments(items => [...items, attachment]); setShowImage(false); setImageUrl(""); setCaption(""); setSourceUrl(""); setImageFile(undefined);
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Image upload failed."); } finally { endOperation(); setUploadProgress(undefined); setUploadStatus(""); }
    // End the operation first so the editor update is tracked by autosave.
    if (inserted && current.current?.id === entryId) {
      const position = Math.min(imagePosition.current ?? editor.state.selection.from, editor.state.doc.content.size);
      editor.chain().focus().insertContentAt(position, { type: "image", attrs: { src: inserted.secure_url, alt: inserted.caption || "Entry image", title: inserted.caption } }).run();
    }
  }

  function moveImage(direction: -1 | 1) {
    if (!editor || busy || !editor.isActive("image")) return;
    const { state } = editor;
    const blocks: { position: number; size: number }[] = [];
    state.doc.forEach((node, position) => blocks.push({ position, size: node.nodeSize }));
    const index = blocks.findIndex(block => block.position === state.selection.from);
    const neighbor = blocks[index + direction];
    const image = state.doc.nodeAt(state.selection.from);
    if (index < 0 || !neighbor || image?.type.name !== "image") return;
    const destination = direction < 0 ? neighbor.position : neighbor.position + neighbor.size - image.nodeSize;
    editor.view.dispatch(state.tr.delete(state.selection.from, state.selection.from + image.nodeSize).insert(destination, image));
    editor.commands.setNodeSelection(destination);
    editor.commands.focus();
  }

  const words = draft?.plain_text.trim().split(/\s+/).filter(Boolean).length || 0;
  const today = activity.at(-1)?.words || 0;
  const visible = entries.filter(entry => (filter === "all" || entry.status === filter) && `${entry.title} ${entry.plain_text}`.toLowerCase().includes(query.toLowerCase()));
  const targets = entries.filter(entry => entry.id !== selected?.id && entry.title.toLowerCase().includes((wiki?.query ?? linkQuery).toLowerCase()));
  const dirty = version !== persisted.current;
  const inlineImages = new Set(imageSources(draft?.content || {}));

  async function removeAttachment(image: AttachmentRead) {
    if (!selected || !beginOperation()) return;
    let removed = false;
    try {
      const result = await api.deleteImage(selected.id, image.id);
      if (result.ok) { setAttachments(items => items.filter(item => item.id !== image.id)); removed = true; }
      else setError(result.message);
    } finally { endOperation(); }
    if (removed && editor) {
      const positions: { from: number; to: number }[] = [];
      editor.state.doc.descendants((node, position) => { if (node.type.name === "image" && node.attrs.src === image.secure_url) positions.push({ from: position, to: position + node.nodeSize }); });
      for (const range of positions.reverse()) editor.commands.deleteRange(range);
    }
  }

  function toggleAtmosphere() { setAtmosphere(value => { const next = !value; try { localStorage.setItem("notebook-atmosphere", next ? "on" : "off"); } catch { /* Browser storage is optional. */ } return next; }); }
  function showPreview(target: EventTarget | null) {
    if (!(target instanceof Element)) return;
    const trigger = target.closest<HTMLElement>('a[href^="entry:"], [data-preview-entry]');
    const id = trigger?.dataset.previewEntry || trigger?.getAttribute("href")?.slice(6);
    if (!trigger || !id || !entries.some(entry => entry.id === id)) return;
    clearTimeout(previewTimer.current);
    const rect = trigger.getBoundingClientRect();
    const width = Math.min(330, window.innerWidth - 24);
    setPreview({ id, left: Math.max(12, Math.min(rect.left, window.innerWidth - width - 12)), top: Math.max(12, Math.min(rect.bottom + 8, window.innerHeight - 340)) });
  }
  function hidePreviewSoon() { clearTimeout(previewTimer.current); previewTimer.current = setTimeout(() => setPreview(undefined), 180); }
  useEffect(() => () => clearTimeout(previewTimer.current), []);
  const previewEntry = entries.find(entry => entry.id === preview?.id);

  return <div className="tavern-page" data-atmosphere={atmosphere ? "on" : "off"} onPointerOver={event => showPreview(event.target)} onPointerOut={hidePreviewSoon} onFocus={event => showPreview(event.target)} onBlur={hidePreviewSoon} onKeyDown={event => { if (event.key === "Escape") setPreview(undefined); }}>
    <header className="tavern-masthead"><div className="tavern-sign"><Feather size={25} /><div><p>Worldbuilding Notebook</p><span>A quiet table. A world of your own.</span></div></div><div className="masthead-actions"><button className="atmosphere-toggle" aria-pressed={atmosphere} onClick={toggleAtmosphere}><Flame size={17} /> Firelight <span>{atmosphere ? "On" : "Off"}</span></button><button className="settings-toggle" aria-label="Account and settings" onClick={async () => { if (!beginOperation()) return; try { if (await flush()) setSettingsOpen(true); } finally { endOperation(); } }} disabled={busy || loading}><Settings size={18} /><span>Settings</span></button></div></header>
    <div className="notebook-shell">
    <aside className="app-rail">
      <div className="brand"><span className="brand-mark"><Compass size={23} /></span><span>Your worlds<br /><small>Make yourself at home.</small></span></div>
      <select className="world-switcher" aria-label="Choose world" value={world?.id || ""} disabled={busy || loading} onChange={event => void switchWorld(event.target.value)}>{!world && <option value="">Choose a world</option>}{worlds.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
      <button className="nav-item" disabled={busy || loading} onClick={() => void createWorld()}><Plus size={17} /> New world</button>
      <nav aria-label="Notebook"><button className="nav-item active"><BookOpen size={17} /> Notebook</button>{(["Chat with your world", "Research", "Explore", "Pattern Mirror"] as const).map(tab => <button className="nav-item" key={tab} disabled={!world || busy} onClick={() => void openTools(tab)}>{tab === "Chat with your world" ? <Compass size={17} /> : tab === "Research" ? <ScrollText size={17} /> : tab === "Explore" ? <Network size={17} /> : <Sparkles size={17} />}{tab}</button>)}</nav>
      <div className="rail-hearth" aria-hidden="true" /><div className="rail-bottom"><a className="nav-item" href="/demo">Open sample world</a></div>
    </aside>
    <aside className="entry-rail">
      <div className="entry-heading"><h1>Entries</h1><button className="icon-button" aria-label="Create entry" disabled={!world || busy || loading} onClick={() => void createEntry()}><Plus size={18} /></button></div>
      <label className="search-box"><Search size={15} /><input value={query} onChange={event => setQuery(event.target.value)} placeholder="Search entries" /></label>
      <div className="filters">{["all", "draft", "canon"].map(item => <button key={item} onClick={() => setFilter(item)} className={`filter ${filter === item ? "active" : ""}`}>{label(item)}</button>)}</div>
      <div className="entry-list">{loading ? <p role="status">Loading notebook…</p> : visible.map(entry => <button key={entry.id} aria-pressed={selected?.id === entry.id} disabled={busy} onClick={() => void openEntry(entry.id)} className={`entry-row ${selected?.id === entry.id ? "selected" : ""}`}><span className="entry-dot" /><span className="entry-copy"><strong>{entry.id === selected?.id ? draft?.title : entry.title}</strong><small>{label(entry.entry_type)} · {entry.status}</small></span></button>)}{!loading && !visible.length && <p className="notebook-hint">{query ? "No entries match your search." : "Create an entry to begin."}</p>}</div>
      <button className="new-entry" disabled={!world || busy || loading} onClick={() => void createEntry()}><Plus size={16} /> New entry</button>
    </aside>
    <main className="writing-area">
      <header className="editor-header"><div className="breadcrumbs">{world?.name || "Your notebook"}<span>/</span>{label(draft?.entry_type || "journal")}</div><div className={`save-state ${!dirty && !error ? "saved" : ""}`} role="status">{offline ? "Offline" : busy ? "Working…" : saving ? "Saving…" : error ? "Save needs attention" : dirty ? "Unsaved changes" : <><Check size={14} /> Saved</>}{selected && <EntryEmbedding key={selected.id} entry={selected} dirty={dirty} save={async () => await flush() ? current.current : undefined} />}<button className="export-button" disabled={!world || busy} onClick={() => void exportNotebook("json")}>JSON</button><button className="export-button" disabled={!world || busy} onClick={() => void exportNotebook("md")}>Markdown</button></div></header>
      {offline && <div className="notebook-banner">You are offline. Keep this tab open, or download your draft before leaving.</div>}
      {error && <div className="notebook-banner" role="alert">{error}<div><button onClick={() => void flush()}>Retry save</button>{draft && <button onClick={() => download("unsaved-draft.json", JSON.stringify({ entry_id: selected?.id, ...draft }, null, 2))}>Download draft</button>}<button onClick={() => { if (!dirty || window.confirm("Discard unsaved edits and reload? Download your draft first.")) window.location.reload(); }}>Reload saved version</button></div></div>}
      {selected && draft ? <>
        <section className="document">
          <input className="entry-title" aria-label="Entry title" disabled={busy || loading} maxLength={240} value={draft.title} onChange={event => change({ title: event.target.value })} />
          {selected.import_metadata?.source === "day_one" && <div className="journal-import-meta"><time dateTime={selected.created_at}>{journalDate(selected)}</time>{selected.import_metadata.starred === true && <span>Starred</span>}{selected.import_metadata.isPinned === true && <span>Pinned</span>}{(Array.isArray(selected.import_metadata.tags) ? selected.import_metadata.tags : []).map((tag, index) => <span key={index}>{String(tag)}</span>)}<small>Imported from Day One</small></div>}
          <div className="document-meta"><select aria-label="Entry type" disabled={busy || loading} value={draft.entry_type} onChange={event => change({ entry_type: event.target.value as EntryType })}>{types.map(type => <option key={type} value={type}>{label(type)}</option>)}</select><select aria-label="Canon status" disabled={busy || loading} value={draft.status} onChange={event => change({ status: event.target.value as "draft" | "canon" })}><option value="draft">Draft</option><option value="canon">Canon</option></select><button disabled={busy} onClick={() => void archive()}>Archive</button></div>
          <div className="editor-toolbar" aria-label="Formatting">
            <button className="tool-button" aria-label="Bold" onClick={() => editor?.chain().focus().toggleBold().run()}><Bold size={16} /></button>
            <button className="tool-button" aria-label="Italic" onClick={() => editor?.chain().focus().toggleItalic().run()}><Italic size={16} /></button>
            <button className="tool-button" aria-label="Underline" onClick={() => editor?.chain().focus().toggleUnderline().run()}><Underline size={16} /></button>
            <button className="tool-button" aria-label="Heading" onClick={() => editor?.chain().focus().toggleHeading({ level: 2 }).run()}>H</button>
            <button className="tool-button" aria-label="Bullet list" onClick={() => editor?.chain().focus().toggleBulletList().run()}><List size={16} /></button>
            <button className="tool-button" aria-label="Link to entry" onMouseDown={event => event.preventDefault()} onClick={() => { setLinkQuery(""); setWiki(undefined); const selection = editor?.state.selection; linkSelection.current = selection ? { from: selection.from, to: selection.to } : undefined; setLinkText(selection && editor ? editor.state.doc.textBetween(selection.from, selection.to, " ") : ""); setShowLinkPicker(value => !value); }}><Link2 size={16} /></button>
            <button className="tool-button" aria-label="Remove link" onClick={() => editor?.chain().focus().unsetLink().run()}>Unlink</button>
            <button className="tool-button" aria-label="Add image" disabled={busy} onClick={() => { imagePosition.current = editor?.state.selection.from; setShowImage(value => !value); }}><ImagePlus size={16} /></button>
          </div>
          {(wiki || showLinkPicker) && <div className="notebook-picker"><label>Choose a page{showLinkPicker && <input aria-label="Find link target" value={linkQuery} onChange={event => setLinkQuery(event.target.value)} />}</label><p>{linkText ? <>Link “{linkText}” to a page below. Your text stays the same.</> : "Select text before clicking Link to entry to use your own link label. Duplicate titles show type and ID."}</p>{targets.map(target => <button key={target.id} onClick={() => insertLink(target)}>{target.title} · {label(target.entry_type)} · {target.id.slice(0, 8)}<small>{target.plain_text.slice(0, 100)}</small></button>)}{!targets.length && <p>No matching pages in this world.</p>}<button onClick={() => { setWiki(undefined); setShowLinkPicker(false); linkSelection.current = undefined; setLinkText(""); }}>Close</button></div>}
          {showImage && <form className="notebook-picker image-picker" onSubmit={event => { event.preventDefault(); void addImage(); }}><label>Caption<input disabled={busy} value={caption} onChange={event => setCaption(event.target.value)} /></label><label>Source URL<input disabled={busy} type="url" value={sourceUrl} onChange={event => setSourceUrl(event.target.value)} /></label><label>Image URL<input disabled={busy} type="url" placeholder="https://…" value={imageUrl} onChange={event => setImageUrl(event.target.value)} /></label><button disabled={busy || !imageUrl} type="submit">Insert URL</button><div className="image-upload"><label>Upload with ImageKit<input type="file" accept="image/png,image/jpeg,image/gif,image/webp" disabled={busy} onChange={event => { setImageFile(event.target.files?.[0]); setError(""); }} /></label><button type="button" disabled={busy || !imageFile} onClick={() => imageFile && void addImage(imageFile)}>{uploadStatus ? "Uploading…" : "Upload image"}</button>{uploadProgress !== undefined && <div className="image-upload-progress" role="status"><label htmlFor="image-upload-progress">{uploadStatus} {uploadProgress}%</label><progress id="image-upload-progress" value={uploadProgress} max={100} /></div>}<p>Choose a PNG, JPEG, GIF, or WebP up to 10 MB. Progress measures transfer to this app; saving privately to ImageKit follows. The image is inserted at your cursor.</p></div></form>}
          {imageSelected && <div className="image-position-controls" role="group" aria-label="Image position"><span>Image position</span><button type="button" disabled={busy} onMouseDown={event => event.preventDefault()} onClick={() => moveImage(-1)}><ArrowUp size={15} />Move up</button><button type="button" disabled={busy} onMouseDown={event => event.preventDefault()} onClick={() => moveImage(1)}><ArrowDown size={15} />Move down</button><small>Or drag between paragraphs</small></div>}
          <EditorContent editor={editor} />
          {attachments.map(image => <figure className="notebook-image" key={image.id}>{!inlineImages.has(image.secure_url) && <img src={image.secure_url} alt={image.caption || "Entry attachment"} loading="lazy" />}<figcaption>{image.caption} {image.source_url && <a href={image.source_url} target="_blank" rel="noreferrer">Source</a>}<button disabled={busy} onClick={() => void removeAttachment(image)}>Remove</button></figcaption></figure>)}
        </section>
        <footer className="editor-footer"><span>{words} words</span><span>Revision {selected.revision_number}</span></footer>
      </> : <section className="document"><h2>{loading ? "Loading your notebook…" : world ? "Your world starts here." : "Create your first world."}</h2><p className="notebook-hint">Keep characters, places, and daily writing together.</p><button className="new-entry" disabled={busy || loading} onClick={() => void (world ? createEntry() : createWorld())}><Plus size={16} />{world ? "Create entry" : "Create world"}</button></section>}
    </main>
    <aside className="context-rail">
      {contextError && <p role="alert">{contextError}<button onClick={() => selected && void refreshContext(selected.id)}>Retry panels</button></p>}
      <section><h2>Connections</h2>{links.map(link => <button className="backlink" key={link.id} data-preview-entry={link.target_entry_id} disabled={busy} onClick={() => { setPreview(undefined); void openEntry(link.target_entry_id); }}>{link.title}</button>)}{!links.length && <p className="notebook-hint">Type [[ to link a page.</p>}</section>
      <section><h2>Backlinks</h2>{backlinks.map(link => <button className="backlink" key={link.id} data-preview-entry={link.source_entry_id} disabled={busy} onClick={() => { setPreview(undefined); void openEntry(link.source_entry_id); }}>{link.title}</button>)}{!backlinks.length && <p className="notebook-hint">No pages link here yet.</p>}</section>
      <section className="goal-card"><div className="goal-top"><h2>Writing today</h2><span>{today} / {goal}</span></div><div className="goal-track"><i style={{ width: `${Math.min(100, today / goal * 100)}%` }} /></div><p>{Math.max(0, goal - today)} words to your daily goal.</p></section>
      <section><h2>Last 31 days</h2><div className="heatmap" aria-label="Writing activity">{activity.map(day => <i key={day.date} title={`${day.date}: ${day.words} words`} className={day.words >= goal ? "high" : day.words ? "mid" : ""} />)}</div></section>
      <section className="revision-history"><h2>Revision history</h2>{revisions.slice(0, revisionLimit).map(revision => <button className="backlink" key={revision.id} onClick={() => setComparison(revision)}>Revision {revision.number}<span>{new Date(revision.created_at).toLocaleString()} · {revision.provenance}</span></button>)}{revisions.length > 5 && <div className="revision-pagination">{revisionLimit < revisions.length && <><button onClick={() => setRevisionLimit(limit => Math.min(limit + 5, revisions.length))}>See 5 more</button><button onClick={() => setRevisionLimit(revisions.length)}>See all ({revisions.length})</button></>}{revisionLimit > 5 && <button onClick={() => setRevisionLimit(5)}>Show latest 5</button>}</div>}{comparison && <div className="revision-comparison"><h3>Revision {comparison.number}</h3><strong>{comparison.title}</strong><pre>{comparison.plain_text || "Empty entry"}</pre><h3>Current draft</h3><strong>{draft?.title}</strong><pre>{draft?.plain_text || "Empty entry"}</pre><button disabled={busy || comparison.number === selected?.revision_number} onClick={() => void restore(comparison.number)}>Restore as new revision</button><button onClick={() => setComparison(undefined)}>Close</button></div>}</section>
    </aside>
    {tools && world && <NotebookTools worldId={world.id} worldName={world.name} entries={entries} entryId={selected?.id} passage={selectedPassage} initialTab={tools} close={() => setTools(undefined)} navigate={id => { setTools(undefined); void openEntry(id); }} />}
    {settingsOpen && <AccountSettings goal={goal} onGoal={setGoal} atmosphere={atmosphere} onAtmosphere={toggleAtmosphere} close={() => setSettingsOpen(false)} />}
    {preview && previewEntry && createPortal(<aside className="entry-preview" aria-label="Linked page preview" style={{ left: preview.left, top: preview.top }} onPointerOver={() => clearTimeout(previewTimer.current)} onPointerLeave={hidePreviewSoon} onFocus={() => clearTimeout(previewTimer.current)} onBlur={hidePreviewSoon} onKeyDown={event => { if (event.key === "Escape") setPreview(undefined); }}><header><span>{label(previewEntry.entry_type)} · {previewEntry.status}</span><button aria-label="Close preview" onClick={() => setPreview(undefined)}>×</button></header><h3>{previewEntry.title}</h3><small>{journalDate(previewEntry)}</small><p>{previewEntry.plain_text.slice(0, 360) || "This page is empty."}{previewEntry.plain_text.length > 360 ? "…" : ""}</p><button className="preview-open" disabled={busy} onClick={() => { setPreview(undefined); void openEntry(previewEntry.id); }}>Open page →</button></aside>, document.body)}
    </div>
  </div>;
}
