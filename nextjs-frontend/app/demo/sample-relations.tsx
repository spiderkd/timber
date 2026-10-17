"use client";

import { useMemo, useState } from "react";

type Page = { id: string; title: string; entry_type: string; related_ids: string[] };
type Evidence = { entry_id: string; title: string; passage: string; start: number; end: number };
export type SampleRelation = { id: string; source_entry_id: string; target_entry_id: string; kind: string; changes: { day: number; status: string; note: string; evidence: Evidence }[] };

export function relationsThroughDay(relations: SampleRelation[], day: number) {
  return relations.flatMap(relation => {
    const history = relation.changes.filter(change => change.day <= day);
    return history.length ? [{ ...relation, history, current: history.at(-1)! }] : [];
  });
}

export function SampleRelations({ entries, relations, day, maxDay, setDay, navigate }: { entries: Page[]; relations?: SampleRelation[]; day: number; maxDay: number; setDay: (day: number) => void; navigate: (id: string) => void }) {
  const [person, setPerson] = useState("");
  const pages = useMemo(() => new Map(entries.map(entry => [entry.id, entry])), [entries]);
  const characters = entries.filter(entry => entry.entry_type === "character");
  const visible = relationsThroughDay(relations || [], day).filter(relation => !person || relation.source_entry_id === person || relation.target_entry_id === person);
  return <section className="document demo-tool" aria-label="Sample relations"><p className="demo-date">Relations · authored connections with evidence</p><h1>{relations ? "Trust changes one encounter at a time." : "Follow the connections between pages."}</h1><p>{relations ? "Choose a published day to see only relationship changes established by then. These are authored story states, not AI scores or predictions. A proposed alliance is not a romance." : "These links were written into the public collection. They are authored reading connections, not inferred personal relationships."}</p>{relations ? <><div className="demo-relation-controls"><label>Story through day<select aria-label="Story through day" value={day} onChange={event => setDay(Number(event.target.value))}>{Array.from({ length: maxDay }, (_, index) => <option key={index + 1} value={index + 1}>Day {index + 1}</option>)}</select></label><label>Character<select aria-label="Filter relations by character" value={person} onChange={event => setPerson(event.target.value)}><option value="">All characters</option>{characters.map(entry => <option key={entry.id} value={entry.id}>{entry.title}</option>)}</select></label></div><p aria-live="polite">{visible.length} {visible.length === 1 ? "relationship" : "relationships"} established through Day {day}.</p><div className="demo-relations">{visible.map(relation => <article key={relation.id}><div className="demo-relation-pair"><button onClick={() => navigate(relation.source_entry_id)}>{pages.get(relation.source_entry_id)?.title}</button><span aria-label="related to">↔</span><button onClick={() => navigate(relation.target_entry_id)}>{pages.get(relation.target_entry_id)?.title}</button></div><small>{relation.kind} · last change Day {relation.current.day}</small><h2>{relation.current.status}</h2><p>{relation.current.note}</p><details><summary>Trace {relation.history.length} recorded {relation.history.length === 1 ? "change" : "changes"}</summary>{relation.history.map(change => <blockquote key={change.day}><strong>Day {change.day} · {change.status}</strong><p>“{change.evidence.passage}”</p><button onClick={() => navigate(change.evidence.entry_id)}>Read Day {change.day}: {change.evidence.title}</button></blockquote>)}</details></article>)}</div>{!visible.length && <p>No recorded relationship for this character by this day. Later scenes remain unwritten.</p>}<p className="demo-disclosure">Reference profiles describe the published batch through Day {maxDay}. Relationship evidence follows the selected day. Local prose edits do not regenerate the authored relationship record.</p></> : <div className="demo-relations">{entries.filter(entry => entry.entry_type !== "journal").map(entry => <article key={entry.id}><button onClick={() => navigate(entry.id)}>{entry.title}</button><p>{entries.filter(item => item.related_ids.includes(entry.id)).length} incoming page connections</p>{entry.related_ids.map(id => <button className="backlink" key={id} onClick={() => navigate(id)}>{pages.get(id)?.title}</button>)}</article>)}</div>}</section>;
}

