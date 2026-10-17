import fantasy from "../app/demo/iron-ember/world.json";
import personal from "../app/demo/personal-world.json";
import { relationsThroughDay } from "../app/demo/sample-relations";

describe("sequential Iron & Ember public batch", () => {
  it("publishes thirty consecutive 300–400 word journals with complete continuity", () => {
    const journals = fantasy.entries.filter(entry => entry.entry_type === "journal");
    expect(journals.map(entry => entry.day)).toEqual(Array.from({ length: 30 }, (_, index) => index + 1));
    expect(fantasy.story.published_days).toBe(30);
    expect(fantasy.outline.filter(day => day.status === "unwritten")).toHaveLength(0);
    for (const [index, entry] of journals.entries()) {
      const narrative = entry.content.content.slice(0, -1).map(node => node.content.map(text => text.text).join("")).join("\n\n");
      expect(narrative.split(/\s+/).length).toBe(entry.story!.word_count);
      expect(entry.story!.word_count).toBeGreaterThanOrEqual(300);
      expect(entry.story!.word_count).toBeLessThanOrEqual(400);
      expect(entry.story!.previous_entry_id).toBe(index ? journals[index - 1].id : null);
      expect(entry.story!.continuity_version).toBe(index + 1);
    }
  });

  it("keeps fantasy links, research and embeddings separate from personal", () => {
    const ids = new Set(fantasy.entries.map(entry => entry.id));
    expect(ids.size).toBe(54);
    for (const entry of personal.entries) expect(ids.has(entry.id)).toBe(false);
    for (const entry of fantasy.entries) for (const target of entry.related_ids) expect(ids.has(target)).toBe(true);
    expect(fantasy.research).toHaveLength(5);
    expect(Object.keys(fantasy.sources)).toHaveLength(5);
    for (const note of fantasy.research) {
      expect(note.method).toContain("Curated");
      expect(note.uncertainty.length).toBeGreaterThan(70);
      for (const target of note.related_ids) expect(ids.has(target)).toBe(true);
      for (const key of note.sources) expect(fantasy.sources[key as keyof typeof fantasy.sources].url).toMatch(/^https:\/\//);
    }
    expect(fantasy.embeddings.status).toBe("completed");
    expect(fantasy.embeddings.entries).toBe(54);
    expect(fantasy.embeddings.model).toBe("text-embedding-3-small");
    expect(fantasy.embeddings.dimensions).toBe(1536);
    for (const example of fantasy.search_examples) {
      expect(example.matches).toHaveLength(6);
      for (const match of example.matches) {
        const entry = fantasy.entries.find(item => item.id === match.entry_id)!;
        expect(entry.entry_type).toBe("journal");
        expect(entry.plain_text.slice(match.start, match.end)).toBe(match.passage);
        expect(Number.isFinite(match.distance)).toBe(true);
      }
    }
  });

  it("shows only relationships established by the selected day and preserves exact evidence", () => {
    expect(relationsThroughDay(fantasy.relationships, 1)).toHaveLength(3);
    expect(relationsThroughDay(fantasy.relationships, 5)).toHaveLength(7);
    expect(relationsThroughDay(fantasy.relationships, 30)).toHaveLength(12);
    for (let day = 1; day <= 30; day++) {
      for (const relation of relationsThroughDay(fantasy.relationships, day)) {
        expect(relation.current.day).toBeLessThanOrEqual(day);
        expect(relation.history.every(change => change.day <= day)).toBe(true);
        for (const change of relation.history) {
          const entry = fantasy.entries.find(item => item.id === change.evidence.entry_id)!;
          expect(entry.day).toBe(change.day);
          expect(entry.plain_text.slice(change.evidence.start, change.evidence.end)).toBe(change.evidence.passage);
        }
      }
    }
    expect(relationsThroughDay(fantasy.relationships, 0)).toEqual([]);
  });

  it("publishes no provider credentials, login records or raw vectors", () => {
    function inspect(value: unknown) {
      if (Array.isArray(value)) return value.forEach(inspect);
      if (!value || typeof value !== "object") return;
      for (const [key, item] of Object.entries(value)) {
        expect(key).not.toMatch(/^(api_key|token|email|password|hashed_password|owner_id|embedding|vectors)$/i);
        inspect(item);
      }
    }
    inspect(fantasy);
  });
});

