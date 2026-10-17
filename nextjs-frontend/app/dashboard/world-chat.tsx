"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { BookOpen, MessageCircle, Send, Sparkles } from "lucide-react";
import type { AnswerRead, ChatStatus, EntryRead } from "@/app/openapi-client/types.gen";
import * as api from "./notebook-actions";

type Turn = { id: number; question: string; answer: AnswerRead };
function answerText(answer: AnswerRead) {
  return (answer.report?.claims.map(claim => claim.text).join("\n\n") || answer.message).slice(0, 6000);
}

export function WorldChat({ worldId, worldName, entries, active, navigate }: { worldId: string; worldName: string; entries: EntryRead[]; active: boolean; navigate: (id: string) => void }) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState("");
  const [error, setError] = useState("");
  const [status, setStatus] = useState<ChatStatus>();
  const [statusError, setStatusError] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const sending = useRef(false);
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  const refresh = useCallback(async () => {
    const result = await api.loadChatStatus(worldId);
    if (!alive.current) return;
    if (result.ok) { setStatus(result.data); setStatusError(""); }
    else setStatusError(result.message);
  }, [worldId]);
  useEffect(() => {
    if (!active) return;
    void refresh();
    const timer = setInterval(() => { void refresh(); }, 5000);
    return () => clearInterval(timer);
  }, [active, refresh]);
  useEffect(() => { if (active && (turns.length || pending)) end.current?.scrollIntoView({ block: "nearest" }); }, [turns, pending, active]);

  async function send() {
    const text = question.trim();
    if (sending.current || text.length < 3) return;
    sending.current = true; setPending(text); setError("");
    const history = turns.flatMap(turn => [
      { role: "user" as const, content: turn.question },
      { role: "assistant" as const, content: answerText(turn.answer) },
    ]).slice(-12);
    try {
      const result = await api.chatWorld(worldId, text, history);
      if (!alive.current) return;
      if (result.ok) { setTurns(items => [...items, { id: Date.now(), question: text, answer: result.data }]); setQuestion(""); }
      else setError(result.message);
    } catch { if (alive.current) setError("Your message couldn't be sent. It is still here; try again."); }
    finally { sending.current = false; if (alive.current) { setPending(""); input.current?.focus(); } }
  }
  const canon = entries.filter(entry => entry.status === "canon" && !entry.is_archived);
  const ready = new Set(status?.ready_entry_ids || []);
  const canChat = !!status?.embedded_entries && !!status.generation_configured;

  return <div className="world-chat-layout">
    <section className="world-chat-conversation" aria-label="Chat with your world">
      <div className="world-chat-intro"><div><MessageCircle size={21} /><h3>A conversation with {worldName}</h3></div><p>Ask about people, places, events, or ideas in your canon. Every answer brings you back to the pages behind it.</p></div>
      <div className="world-chat-thread" role="log" aria-label="World conversation" aria-live="polite" aria-busy={!!pending}>
        {!turns.length && !pending && <div className="world-chat-empty"><BookOpen size={30} /><h4>Your world has a story to tell.</h4><p>Start with a question, then follow your curiosity. Follow-up questions remember this conversation.</p><div className="world-chat-prompts">{["What are the main events in this world?", "Which ideas keep appearing in my journals?", "What do we know about the people in this world?"].map(prompt => <button key={prompt} disabled={!!pending} onClick={() => { setQuestion(prompt); input.current?.focus(); }}>{prompt}</button>)}</div></div>}
        {turns.map((turn, index) => {
          const prefix = `world-chat-${turn.id}`;
          return <div className="world-chat-turn" key={turn.id}>
            <div className="world-chat-question"><span>You</span><p>{turn.question}</p></div>
            <div className="world-chat-answer"><span><Sparkles size={14} /> World companion · generated</span>
              {turn.answer.report?.claims.length ? turn.answer.report.claims.map((claim, number) => <div key={number}><h4>{claim.heading}</h4><p>{claim.text} {[...new Set(claim.evidence.map(item => item.source))].map(source => <a className="citation" key={source} href={`#${prefix}-source-${source}`} aria-label={`Read source ${source} for answer ${index + 1}`}>[{source}]</a>)}</p></div>) : <p>{turn.answer.report?.uncertainty || turn.answer.message}</p>}
              {!!turn.answer.report?.claims.length && turn.answer.report.uncertainty && <p className="world-chat-uncertainty">{turn.answer.report.uncertainty}</p>}
              {!!turn.answer.passages.length && <details className="world-chat-sources"><summary>{turn.answer.passages.length} source {turn.answer.passages.length === 1 ? "page" : "pages"} · inspect the evidence</summary>{turn.answer.passages.map((citation, source) => <div id={`${prefix}-source-${source + 1}`} key={`${citation.entry_id}:${citation.start}`}><button onClick={() => navigate(citation.entry_id)}>[{source + 1}] {citation.title} <span>↗</span></button><small>Canon · revision {citation.revision_number}</small><blockquote>{citation.passage}</blockquote></div>)}</details>}
            </div>
          </div>;
        })}
        {pending && <div className="world-chat-turn"><div className="world-chat-question"><span>You</span><p>{pending}</p></div><p className="world-chat-thinking" role="status">Finding the pages behind your question…</p></div>}
        <div ref={end} />
      </div>
      {error && <p className="notebook-banner" role="alert">{error}</p>}
      <form className="world-chat-compose" onSubmit={event => { event.preventDefault(); void send(); }}>
        <label htmlFor="world-chat-message">Ask your world</label><textarea id="world-chat-message" ref={input} value={question} onChange={event => setQuestion(event.target.value)} placeholder="What would you like to understand about your world?" minLength={3} maxLength={2000} required disabled={!!pending} onKeyDown={event => { if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); if (canChat) void send(); } }} />
        <div><small>{question.length}/2000 · Shift + Enter for a new line</small><button className="primary-action" disabled={!!pending || !canChat || question.trim().length < 3}><Send size={15} />{pending ? "Reading canon…" : "Send message"}</button></div>
        <p className="privacy-note">Your question and matching canon passages go to your configured AI providers. Recent conversation is used for follow-ups. Chat stays in this window; answers never change your canon.</p>
      </form>
    </section>
    <aside className="world-chat-library" aria-label="Canon sources"><h3><BookOpen size={17} /> Your canon</h3><p role="status">{status ? `${status.embedded_entries} of ${status.canon_entries} canon entries ready` : "Checking your canon…"}</p>
      {statusError && <p role="alert">{statusError}<button onClick={() => void refresh()}>Retry status</button></p>}
      {status && !status.embeddings_configured && <p>Configure OpenAI embeddings to make your canon available here.</p>}
      {status && !status.generation_configured && <p>Configure your generation provider to receive cited answers.</p>}
      {canon.length ? <ul>{canon.map(entry => <li key={entry.id}><button onClick={() => navigate(entry.id)}>{entry.title}</button><small>{ready.has(entry.id) ? "Ready for chat" : "Needs embedding · open entry"}</small></li>)}</ul> : <p>Open an entry and change Draft to Canon. Its saved text will be embedded automatically when embeddings are configured.</p>}
      <p className="privacy-note">After editing canon, use <strong>Embed this</strong> beside JSON and Markdown. Older revisions stay out of chat.</p>
      <button disabled={!!pending || !turns.length} onClick={() => { setTurns([]); setError(""); }}>Clear conversation</button>
    </aside>
  </div>;
}
