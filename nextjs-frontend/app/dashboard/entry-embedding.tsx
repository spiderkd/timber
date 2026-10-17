"use client";

import { useEffect, useRef, useState } from "react";
import { Sparkles } from "lucide-react";
import type { EntryRead } from "@/app/openapi-client/types.gen";
import * as api from "./notebook-actions";

export function EntryEmbedding({ entry, dirty, save }: { entry: EntryRead; dirty: boolean; save: () => Promise<EntryRead | undefined> }) {
  const [message, setMessage] = useState("");
  const [pending, setPending] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const mounted = useRef(true);
  const submitting = useRef(false);
  const [submittingNow, setSubmittingNow] = useState(false);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    async function check() {
      const [status, jobs] = await Promise.all([api.loadChatStatus(entry.world_id), api.loadWorkflows(entry.world_id)]);
      if (cancelled) return;
      const run = jobs.ok ? jobs.data.find(job => job.entry_id === entry.id && job.kind === "analysis") : undefined;
      const waiting = !!run && ["queued", "running"].includes(run.status);
      setPending(waiting);
      if (!status.ok) setMessage(status.message);
      else if (dirty) setMessage("Save and embed to refresh chat");
      else if (status.data.ready_entry_ids.includes(entry.id)) setMessage("Ready for world chat");
      else if (waiting) setMessage(run.status === "queued" ? "Embedding queued" : "Embedding…");
      else if (run?.status === "failed") setMessage("Embedding failed · click to retry");
      else if (!status.data.embeddings_configured) setMessage("Set up OpenAI embeddings first");
      else setMessage("Needs embedding for world chat");
      if (waiting) timer = setTimeout(() => { void check(); }, 4000);
    }
    if (entry.status === "canon") void check();
    return () => { cancelled = true; clearTimeout(timer); };
  }, [entry.id, entry.world_id, entry.revision_number, entry.status, dirty, refresh]);
  async function embed() {
    if (pending || submitting.current) return;
    submitting.current = true; setSubmittingNow(true);
    setPending(true); setMessage("Saving before embedding…");
    try {
      const saved = await save();
      if (!saved) { if (mounted.current) setMessage("Save this entry before embedding"); return; }
      const result = await api.embedEntry(saved.id);
      if (!mounted.current) return;
      setMessage(result.ok ? result.data.status === "completed" ? "Already embedded" : "Embedding queued" : result.message);
      setRefresh(value => value + 1);
    } catch { if (mounted.current) setMessage("Embedding couldn't start. Please retry."); }
    finally { submitting.current = false; if (mounted.current) { setPending(false); setSubmittingNow(false); } }
  }
  return <div className="entry-embedding"><button className="export-button" disabled={pending || submittingNow || entry.status !== "canon"} onClick={() => void embed()} title={entry.status !== "canon" ? "Mark this entry Canon to add it to world chat" : "Embed the latest saved version for world chat"}><Sparkles size={13} />{pending || submittingNow ? "Embedding…" : "Embed this"}</button><span role="status">{entry.status === "canon" ? message : "Canon entries join world chat"}</span></div>;
}
