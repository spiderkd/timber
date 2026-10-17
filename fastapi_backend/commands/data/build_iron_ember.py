"""Build a complete public fantasy chronicle from validated sequential day files."""
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from commands.data.build_personal import plain_text, text_node

ROOT = Path(__file__).parent / "iron_ember"
DATASET = "iron-ember-v1"
PUBLISHED_DAYS = 30


def uid(key):
    return str(uuid5(NAMESPACE_URL, f"hearth-and-timber:{DATASET}:{key}"))


TITLES = [
    "The Heir of Iron and Ember", "A City Beneath the Clockwork Sky", "The Stables of Living Thunder", "The Twelve Houses of the Crown", "The Dragon That Chose No Master",
    "The Chariot Forged for Kings", "The Ember Lance Oath", "The Ceremony of Scales and Souls", "The First Draconic Covenant", "The Masquerade of Golden Fangs",
    "The Library of Forbidden Names", "The Blacksmith of Broken Stars", "Beneath the Kingdom's Iron Veins", "The Ruins Where Dragons Were Gods", "The Lady of the Silver Gale",
    "The Council of Hollow Crowns", "The Machine That Ate a Dragon", "The Memory Hidden Inside the Flame", "The Grand Chariot Trials", "The Knife Behind the Throne",
    "When the Dragon Banners Burned", "The Battle Above Blackwater Bridge", "The Price of a Dragon's Heart", "The Heir Condemned by His Own House", "The Covenant Before the First Crown",
    "The Rebellion of Brass and Blood", "The Night the Sky Caught Fire", "The Throne of Ash and Silence", "The Dragon and the Man Become One", "A New Crown for a Broken World",
]
DAY_REFS = [
    ["caelan", "elara", "alistair", "keep", "ashbourne"],
    ["caelan", "elara", "mira", "cinderfall", "veins", "chariot"],
    ["caelan", "veyrath", "stables", "covenant"],
    ["caelan", "elara", "alistair", "seraphine", "aurel", "houses", "ashbourne"],
    ["caelan", "veyrath", "alistair", "keep", "covenant"],
]
LOCATIONS = ["Ashbourne Keep", "Cinderfall", "Imperial Dragon Stables", "Ashbourne Keep", "The sealed lower roost"]
TONES = ["Dutiful, privately uneasy", "Observant, embarrassed by privilege", "Frightened, attentive", "Sceptical, politically alert", "Vulnerable, cautiously protective"]


LATER_DAYS = json.loads((ROOT / "later-days.json").read_text(encoding="utf-8"))
assert [item["day"] for item in LATER_DAYS] == list(range(6, PUBLISHED_DAYS + 1))
DAY_REFS.extend(item["refs"] for item in LATER_DAYS)
LOCATIONS.extend(item["location"] for item in LATER_DAYS)
TONES.extend(item["tone"] for item in LATER_DAYS)


def build():
    catalog = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
    references = {item["key"]: item for item in catalog["references"]}
    entries = []
    first = date(2026, 9, 18)
    ledger = (ROOT / "continuity.md").read_text(encoding="utf-8")
    for day in range(1, PUBLISHED_DAYS + 1):
        title, body = (ROOT / f"day-{day:02}.md").read_text(encoding="utf-8").strip().split("\n\n", 1)
        assert title == "# " + TITLES[day-1]
        word_count = len(body.split())
        assert 300 <= word_count <= 400, (day, word_count)
        nodes = [{"type": "paragraph", "content": [text_node(paragraph)]} for paragraph in body.split("\n\n")]
        related = [uid("reference:" + key) for key in DAY_REFS[day-1]]
        links = [text_node("On my shelf: ")]
        for index, key in enumerate(DAY_REFS[day-1]):
            if index:
                links.append(text_node(" · "))
            links.append(text_node(references[key]["title"], "entry:" + uid("reference:" + key)))
        if day > 1:
            related.append(uid(f"day:{day-1}"))
            links.extend([text_node(" · "), text_node("Previous journal", "entry:" + uid(f"day:{day-1}"))])
        nodes.append({"type": "paragraph", "content": links})
        content = {"type": "doc", "content": nodes}
        section = ledger.split(f"## After Day {day}", 1)[1].split("\n## ", 1)[0]
        updates = [line[2:] for line in section.splitlines() if line.startswith("- ")]
        entries.append({"id": uid(f"day:{day}"), "key": f"day:{day}", "title": TITLES[day-1], "entry_type": "journal", "date": (first + timedelta(days=day-1)).isoformat(), "day": day, "tone": TONES[day-1], "work_keys": DAY_REFS[day-1], "source_keys": [], "related_ids": related, "content": content, "plain_text": plain_text(content), "image": None, "story": {"in_world_date": f"{day} Emberwane, 812 A.C.", "location": LOCATIONS[day-1], "word_count": word_count, "status": "published", "previous_entry_id": uid(f"day:{day-1}") if day > 1 else None, "continuity_version": day, "updates": updates}})
    for item in references.values():
        nodes = [{"type": "paragraph", "content": [text_node(item["body"]) ]}]
        links = [text_node("On my shelf: ")]
        for index, key in enumerate(item["related"]):
            if index:
                links.append(text_node(" · "))
            links.append(text_node(references[key]["title"], "entry:" + uid("reference:" + key)))
        nodes.append({"type": "paragraph", "content": links})
        content = {"type": "doc", "content": nodes}
        entries.append({"id": uid("reference:" + item["key"]), "key": "reference:" + item["key"], "title": item["title"], "entry_type": item["type"], "date": (first + timedelta(days=PUBLISHED_DAYS - 1)).isoformat(), "day": None, "tone": f"World reference · spoilers through Day {PUBLISHED_DAYS}", "work_keys": [item["key"]], "source_keys": [], "related_ids": [uid("reference:" + key) for key in item["related"]], "content": content, "plain_text": plain_text(content), "image": None})
    changes = json.loads((ROOT / "relations.json").read_text(encoding="utf-8"))
    for relation in changes:
        relation["id"] = uid("relation:" + relation["source"] + ":" + relation["target"])
        relation["source_entry_id"] = uid("reference:" + relation.pop("source"))
        relation["target_entry_id"] = uid("reference:" + relation.pop("target"))
        for change in relation["changes"]:
            entry = entries[change["day"] - 1]
            start = entry["plain_text"].index(change["quote"])
            change["evidence"] = {"entry_id": entry["id"], "title": entry["title"], "passage": change.pop("quote"), "start": start}
            change["evidence"]["end"] = start + len(change["evidence"]["passage"])
    research = [{**item, "id": uid("research:" + item["key"]), "related_ids": [uid(f"day:{day}") for day in item["days"]], "status": "completed", "method": "Curated museum and heritage-source research", "retrieved_at": "2026-10-17T12:00:00Z"} for item in catalog["research"]]
    payload = {"version": DATASET, "world": {"id": uid("world"), "name": "Iron & Ember", "description": "The Dragon-Chariot Chronicles: a sequential fantasy journal in the Empire of Ashen Crown.", "date_start": first.isoformat(), "date_end": (first + timedelta(days=PUBLISHED_DAYS - 1)).isoformat()}, "entries": entries, "sources": catalog["sources"], "research": research, "relationships": changes, "outline": [{"day": day, "title": title, "status": "published" if day <= PUBLISHED_DAYS else "unwritten"} for day, title in enumerate(TITLES, 1)], "story": {"planned_days": 30, "published_days": PUBLISHED_DAYS, "batch_size": 5, "setting": "Victorian-inspired industrial city and medieval fantasy; original world, not a historical reconstruction.", "reflection_prompt": "Compare the obedience Caelan promises on Day 1 with the shared responsibilities he accepts on Day 30. Which concrete choices make the change believable?"}, "search_examples": [{"question": question, "matches": []} for question in catalog["questions"]], "embeddings": {"status": "pending", "provider": "openai", "model": "text-embedding-3-small", "dimensions": 1536, "entries": 0, "chunks": 0}, "disclaimer": "Original AI-written fantasy sample. Dates and characters are fictional. All 30 days are published. Reference profiles summarize the complete arc and contain spoilers. Historical research is external context, not knowledge automatically held by Caelan. Visitor edits stay in this tab."}
    ids = {entry["id"] for entry in entries}
    assert len(ids) == PUBLISHED_DAYS + len(references) == 54
    assert len(changes) == 12
    assert all(relation["source_entry_id"] in ids and relation["target_entry_id"] in ids for relation in changes)
    assert all([change["day"] for change in relation["changes"]] == sorted({change["day"] for change in relation["changes"]}) for relation in changes)
    assert all(target in ids for entry in entries for target in entry["related_ids"])
    payload["content_sha256"] = hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()
    (ROOT / "world.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    manuscript = "# Iron & Ember — The complete Dragon-Chariot Chronicles\n\n" + payload["disclaimer"] + "\n\n"
    for day in range(1, PUBLISHED_DAYS + 1):
        manuscript += f"## Day {day} · {day} Emberwane, 812 A.C.\n\n" + (ROOT / f"day-{day:02}.md").read_text(encoding="utf-8").replace("# ", "### ", 1) + "\n\n"
    manuscript += "## Historical research and fictional applications\n\n"
    for note in research:
        manuscript += f"### {note['title']}\n\n{note['finding']}\n\n**Fictional application:** {note['application']}\n\n**Limits:** {note['uncertainty']}\n\n"
        for key in note["sources"]:
            ref = catalog["sources"][key]
            manuscript += f"- [{ref['title']}]({ref['url']}) — {ref['author']}\n"
        manuscript += "\n"
    (ROOT / "journal.md").write_text(manuscript, encoding="utf-8")
    for batch in range(6):
        first_day, last_day = batch * 5 + 1, batch * 5 + 5
        batch_text = f"# Iron & Ember — Batch {batch + 1}: Days {first_day}–{last_day}\n\nOriginal fictional journal; each entry was written after its preceding continuity record.\n\n"
        for day in range(first_day, last_day + 1):
            batch_text += f"## Day {day} · {day} Emberwane, 812 A.C.\n\n" + (ROOT / f"day-{day:02}.md").read_text(encoding="utf-8").replace("# ", "### ", 1) + "\n\n"
        (ROOT / f"batch-{batch+1:02}.md").write_text(batch_text, encoding="utf-8")
    print(json.dumps({"journals": PUBLISHED_DAYS, "reference_pages": len(references), "research_notes": len(research), "relations": len(changes), "journal_words": sum(item.get("story", {}).get("word_count", 0) for item in entries)}))


if __name__ == "__main__":
    build()
