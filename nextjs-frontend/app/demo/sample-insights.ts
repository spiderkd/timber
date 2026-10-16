type Page = { id: string; title: string; entry_type: string; plain_text: string };
const stop = new Set("about after again also another because been before being book books could each even every feels felt first from have into just journal keep like more most much myself need notes only other page people reading really same sample shelf some still story stories than that their them then there these they thing think this those through time very want were what when where which while will with work works would writing your".split(" "));
for (const word of "actually almost already always anything around back better both cannot different does doing done enough feel give given gives going good here itself know later little made make makes many might must never nothing often once part perhaps quite read seem seems should since something sometimes take tell things thinking thought thoughts today together trying used useful using well without years".split(" ")) stop.add(word);

/** Count each recurring word once per journal, with exact, navigable evidence. */
export function reflectOnSample(entries: Page[]) {
  const journals = entries.filter(entry => entry.entry_type === "journal");
  const terms = new Map<string, { entry_id: string; title: string; passage: string; start: number; end: number }[]>();
  for (const entry of journals) {
    // Exclude authored navigation and photo-credit blocks from reflection.
    const body = entry.plain_text.split("\n\nOn my shelf:")[0].replace(/^Illustrative photo:.*$/gm, credit => " ".repeat(credit.length));
    const seen = new Set<string>();
    for (const match of body.matchAll(/\b[a-z]{4,}\b/gi)) {
      const term = match[0].toLowerCase();
      if (stop.has(term) || seen.has(term)) continue;
      seen.add(term);
      const start = Math.max(0, match.index - 70), end = Math.min(body.length, match.index + term.length + 150);
      const evidence = { entry_id: entry.id, title: entry.title, passage: entry.plain_text.slice(start, end), start, end };
      terms.set(term, [...(terms.get(term) || []), evidence]);
    }
  }
  return {
    journals: journals.length,
    entryTypes: Object.entries(entries.reduce<Record<string, number>>((counts, entry) => { counts[entry.entry_type] = (counts[entry.entry_type] || 0) + 1; return counts; }, {})),
    themes: [...terms].filter(([, evidence]) => evidence.length >= 2).sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0])).slice(0, 8).map(([term, evidence]) => ({ term, count: evidence.length, evidence })),
  };
}
