"""Render the explicitly public sample as a readable, cited Markdown collection."""
import json
from pathlib import Path


def render(node):
    if node.get("type") == "image":
        attrs = node["attrs"]
        return f"![{attrs.get('alt', 'Illustrative photo')}]({attrs['src']})\n\n"
    if node.get("type") == "text":
        value = node.get("text", "")
        for mark in node.get("marks", []):
            if mark["type"] == "link":
                href = mark["attrs"]["href"]
                if href.startswith("entry:"):
                    href = "#entry-" + href[6:]
                value = f"[{value}]({href})"
        return value
    value = "".join(render(child) for child in node.get("content", []))
    return value + ("\n\n" if node.get("type") == "paragraph" else "")


def main():
    source = Path("shared-data/personal-world.json")
    payload = json.loads(source.read_text(encoding="utf-8"))
    assert payload["version"] == "personal-stories-v1" and payload["world"]["name"] == "personal"
    text = "# personal — Thirty Days of Stories and Discovery\n\n"
    text += "**Sample calendar: 18 September–17 October 2026.**\n\n" + payload["disclaimer"] + "\n\n"
    text += "Includes 30 dated journals, 11 shelf notes and 9 completed curated research notes. Reviews are linked and interpreted; no review articles, book extracts or film dialogue are copied wholesale. Images are illustrative stock photos, not film stills or personal photographs.\n\n"
    for kind in ["journal", "note"]:
        text += "## Daily journals\n\n" if kind == "journal" else "## Linked shelf notes\n\n"
        for entry in payload["entries"]:
            if entry["entry_type"] != kind:
                continue
            label = f"Day {entry['day']:02d} — " if entry["day"] else ""
            text += f"<a id=\"entry-{entry['id']}\"></a>\n\n### {label}{entry['title']}\n\n{entry['date']} · {entry['tone']}\n\n"
            text += render(entry["content"])
    text += "## Completed research notes\n\n"
    for note in payload["research"]:
        text += f"### {note['title']}\n\n{note['method']} · 17 October 2026\n\n**Finding:** {note['finding']}\n\n**Try it:** {note['application']}\n\n**Limits:** {note['uncertainty']}\n\n"
        for key in note["sources"]:
            ref = payload["sources"][key]
            text += f"- [{ref['title']}]({ref['url']}) — {ref['author']}.\n"
        text += "\n"
    output = Path("shared-data/personal-journal.md")
    output.write_text(text, encoding="utf-8")
    print("Rendered the public collection with journal dates, working internal anchors, source links and credited images.")


if __name__ == "__main__":
    main()
