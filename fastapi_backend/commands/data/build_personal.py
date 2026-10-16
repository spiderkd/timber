"""Build a public-only sample fixture from reviewed, human-readable journal text."""
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
import re
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).parent
DATASET = "personal-stories-v1"


def stable_id(key):
    return str(uuid5(NAMESPACE_URL, f"hearth-and-timber:{DATASET}:{key}"))


def text_node(text, href=None):
    node = {"type": "text", "text": text}
    if href:
        node["marks"] = [{"type": "link", "attrs": {"href": href, "target": "_blank" if href.startswith("https:") else None}}]
    return node


def plain_text(document):
    def walk(node):
        if node.get("type") == "text":
            return node.get("text", "")
        return "".join(walk(child) for child in node.get("content", []))
    return "\n\n".join(walk(node) for node in document["content"] if walk(node))


def build():
    catalog = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
    raw = (ROOT / "journals.md").read_text(encoding="utf-8")
    sections = re.split(r"(?m)^## Day ", raw)[1:]
    assert len(sections) == 30
    entries = []
    first_date = date(2026, 10, 17) - timedelta(days=29)
    for section in sections:
        header, body = section.split("\n\n", 1)
        lines = header.splitlines()
        number, title = lines[0].split(" — ", 1)
        day = int(number)
        metadata = dict(line.split(":", 1) for line in lines[1:])
        works = [item.strip() for item in metadata["Works"].split(",") if item.strip()]
        source_keys = [item.strip() for item in metadata["Sources"].split(",") if item.strip()]
        image_key = metadata.get("Image", "").strip()
        if day == 6:
            image_key = "sky"
        if day in {8, 12, 16, 24}:
            image_key = "cinema"
        image = catalog["images"].get(image_key)
        paragraphs = body.strip().split("\n\n")
        assert 140 <= len(body.split()) <= 350, (day, len(body.split()))
        nodes = []
        for index, paragraph in enumerate(paragraphs):
            nodes.append({"type": "paragraph", "content": [text_node(paragraph)]})
            if index == 0 and image:
                nodes.append({"type": "image", "attrs": {"src": image["url"], "alt": image["alt"], "title": image["credit"]}})
                nodes.append({"type": "paragraph", "content": [text_node("Illustrative photo: "), text_node(image["credit"], image["source_url"])]})
        related = [stable_id("work:" + work) for work in works]
        if day > 1:
            related.append(stable_id(f"day:{day-1}"))
        links = [text_node("On my shelf: ")]
        for index, work in enumerate(works):
            if index:
                links.append(text_node(" · "))
            links.append(text_node(catalog["works"][work]["title"].split(" — ")[0], f"entry:{stable_id('work:'+work)}"))
        if day > 1:
            links.extend([text_node(" · "), text_node("Previous journal", f"entry:{stable_id(f'day:{day-1}')}" )])
        nodes.append({"type": "paragraph", "content": links})
        for key in source_keys:
            source = catalog["sources"][key]
            nodes.append({"type": "paragraph", "content": [text_node("Review context: "), text_node(source["title"], source["url"])]})
        content = {"type": "doc", "content": nodes}
        entries.append({"id": stable_id(f"day:{day}"), "key": f"day:{day}", "title": title, "entry_type": "journal", "date": (first_date + timedelta(days=day-1)).isoformat(), "day": day, "tone": metadata["Tone"].strip(), "work_keys": works, "source_keys": source_keys, "related_ids": related, "content": content, "plain_text": plain_text(content), "image": image})
    for key, work in catalog["works"].items():
        paragraphs = [work["reaction"], work["body"]]
        nodes = [{"type": "paragraph", "content": [text_node(paragraph)]} for paragraph in paragraphs]
        for source_key in work["sources"]:
            source = catalog["sources"][source_key]
            nodes.append({"type": "paragraph", "content": [text_node("Read the context: "), text_node(source["title"], source["url"])]})
        for target in work["related"]:
            nodes.append({"type": "paragraph", "content": [text_node("Related shelf note: "), text_node(catalog["works"][target]["title"], f"entry:{stable_id('work:'+target)}")]})
        content = {"type": "doc", "content": nodes}
        entries.append({"id": stable_id("work:"+key), "key": "work:"+key, "title": work["title"], "entry_type": "note", "date": "2026-10-17", "day": None, "tone": work["format"], "work_keys": [key], "source_keys": work["sources"], "related_ids": [stable_id("work:"+target) for target in work["related"]], "content": content, "plain_text": plain_text(content), "image": None})
    research = [{**item, "id": stable_id("research:"+item["key"]), "related_ids": [stable_id(f"day:{day}") for day in item["days"]], "status": "completed", "method": "Curated review and blog research", "retrieved_at": "2026-10-17T12:00:00Z"} for item in catalog["research"]]
    payload = {"version": DATASET, "world": {"id": stable_id("world"), "name": "personal", "description": "Thirty Days of Stories and Discovery — a public fictional reading journal based on supplied tastes.", "date_start": first_date.isoformat(), "date_end": "2026-10-17"}, "entries": entries, "sources": catalog["sources"], "research": research, "search_examples": [{"question": question, "matches": []} for question in catalog["questions"]], "embeddings": {"status": "pending", "provider": "openai", "model": "text-embedding-3-small", "dimensions": 1536, "entries": 0, "chunks": 0}, "disclaimer": "Fictional sample narration based on supplied tastes. Dates are illustrative. Reviews inform attributed context; they do not represent everyone's opinion. Edits stay in this tab and reset on reload."}
    ids = {entry["id"] for entry in entries}
    assert len(ids) == 41
    assert all(target in ids for entry in entries for target in entry["related_ids"])
    payload["content_sha256"] = hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()
    output = ROOT / "personal-world.json"
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"journals": 30, "shelf_notes": 11, "research_notes": len(research), "sources": len(catalog["sources"]), "images": sum(bool(entry["image"]) for entry in entries), "journal_words": sum(len(entry["plain_text"].split()) for entry in entries if entry["entry_type"] == "journal")}))


if __name__ == "__main__":
    build()
