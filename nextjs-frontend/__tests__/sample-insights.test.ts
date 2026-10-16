import { reflectOnSample } from "../app/demo/sample-insights";
import sample from "../app/demo/personal-world.json";

it("counts a recurring word once per journal and links exact original evidence", () => {
  const entries = [
    { id: "a", title: "First", entry_type: "journal", plain_text: "Wonder wonder wonder.\n\nOn my shelf: navigation navigation" },
    { id: "b", title: "Second", entry_type: "journal", plain_text: "Wonder invites discovery." },
    { id: "c", title: "Shelf", entry_type: "note", plain_text: "Discovery navigation." },
  ];
  const mirror = reflectOnSample(entries);
  expect(mirror.journals).toBe(2);
  expect(mirror.themes.map(theme => [theme.term, theme.count])).toEqual([["wonder", 2]]);
  for (const evidence of mirror.themes[0].evidence) {
    expect(entries.find(entry => entry.id === evidence.entry_id)!.plain_text.slice(evidence.start, evidence.end)).toBe(evidence.passage);
  }
});

it("reflects published journals without inventing writing activity or using shelf notes as evidence", () => {
  const mirror = reflectOnSample(sample.entries);
  expect(mirror.journals).toBe(30);
  expect(mirror.themes).toHaveLength(8);
  expect(mirror).not.toHaveProperty("writing_days");
  for (const theme of mirror.themes) {
    expect(new Set(theme.evidence.map(item => item.entry_id)).size).toBe(theme.count);
    for (const evidence of theme.evidence) {
      const entry = sample.entries.find(item => item.id === evidence.entry_id)!;
      expect(entry.entry_type).toBe("journal");
      expect(entry.plain_text.slice(evidence.start, evidence.end)).toBe(evidence.passage);
    }
  }
  expect(reflectOnSample([]).themes).toEqual([]);
});
