import sample from "../app/demo/personal-world.json";

describe("published personal sample data", () => {
  it("contains thirty distinct consecutive journal dates and eleven shelf notes", () => {
    const journals = sample.entries.filter(entry => entry.entry_type === "journal");
    expect(sample.world.name).toBe("personal");
    expect(journals).toHaveLength(30);
    expect(sample.entries.filter(entry => entry.entry_type === "note")).toHaveLength(11);
    expect(new Set(journals.map(entry => entry.date)).size).toBe(30);
    const dates = journals.map(entry => Date.parse(entry.date)).sort((a, b) => a - b);
    dates.slice(1).forEach((date, index) => expect(date - dates[index]).toBe(86400000));
    expect(journals.every(entry => entry.plain_text.split(/\s+/).length >= 140)).toBe(true);
  });

  it("keeps every connection inside the declared public collection", () => {
    const ids = new Set(sample.entries.map(entry => entry.id));
    expect(ids.size).toBe(sample.entries.length);
    for (const entry of sample.entries) for (const target of entry.related_ids) expect(ids.has(target)).toBe(true);
    for (const note of sample.research) for (const target of note.related_ids) expect(ids.has(target)).toBe(true);
  });

  it("provides attributed completed research with visible limitations", () => {
    expect(sample.research).toHaveLength(9);
    expect(Object.keys(sample.sources)).toHaveLength(12);
    for (const note of sample.research) {
      expect(note.status).toBe("completed");
      expect(note.method).toContain("Curated");
      expect(note.uncertainty.length).toBeGreaterThan(40);
      for (const key of note.sources) {
        const source = sample.sources[key as keyof typeof sample.sources];
        expect(source.url).toMatch(/^https:\/\//);
        expect(source.author.length).toBeGreaterThan(2);
      }
    }
  });

  it("only publishes cached semantic passages that exactly match the public source text", () => {
    expect(sample.embeddings.status).toBe("completed");
    expect(sample.embeddings.entries).toBe(41);
    expect(sample.embeddings.provider).toBe("openai");
    expect(sample.embeddings.dimensions).toBe(1536);
    expect(sample.search_examples).toHaveLength(8);
    for (const question of sample.search_examples) {
      expect(question.matches.length).toBeGreaterThan(0);
      expect(new Set(question.matches.map(match => match.entry_id)).size).toBe(question.matches.length);
      for (const match of question.matches) {
        const entry = sample.entries.find(item => item.id === match.entry_id);
        expect(entry).toBeDefined();
        expect(entry!.plain_text.slice(match.start, match.end)).toBe(match.passage);
        expect(Number.isFinite(match.distance)).toBe(true);
      }
    }
  });

  it("contains no account records, secrets or raw embedding vectors", () => {
    function inspect(value: unknown) {
      if (Array.isArray(value)) return value.forEach(inspect);
      if (!value || typeof value !== "object") return;
      for (const [key, item] of Object.entries(value)) {
        expect(key).not.toMatch(/^(api_key|token|email|password|hashed_password|owner_id|embedding|vectors)$/i);
        inspect(item);
      }
    }
    inspect(sample);
    expect(JSON.stringify(sample)).not.toMatch(/\bsk-[A-Za-z0-9_-]{15,}/);
    expect(sample.disclaimer).toContain("Fictional");
  });
});
