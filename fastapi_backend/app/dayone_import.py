"""Lossless source retention and editable Day One rich-text conversion.

Archive contents are data only. This module never contacts an AI or cloud API.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import PurePosixPath
import re
from zipfile import ZipFile


def source_date(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def read_archive(path):
    with ZipFile(path) as archive:
        members = archive.infolist()
        if sum(item.file_size for item in members) > 250 * 1024 * 1024:
            raise ValueError("Journal export exceeds the import size limit")
        for item in members:
            name = PurePosixPath(item.filename)
            if name.is_absolute() or ".." in name.parts or "\\" in item.filename or ":" in item.filename:
                raise ValueError("Unsafe archive member")
        if archive.getinfo("Journal.json").file_size > 8 * 1024 * 1024:
            raise ValueError("Journal metadata exceeds the import size limit")
        source = json.loads(archive.read("Journal.json"))
        entries = source.get("entries", [])
        if not entries or len(entries) > 10000 or len({item["uuid"] for item in entries}) != len(entries):
            raise ValueError("The export needs distinct entry identifiers")
        media = {}
        for entry in entries:
            source_date(entry["creationDate"])
            source_date(entry.get("modifiedDate", entry["creationDate"]))
            for photo in entry.get("photos", []):
                digest, extension = photo["md5"].lower(), photo["type"].lower()
                if not re.fullmatch(r"[0-9a-f]{32}", digest) or extension not in {"png", "jpg", "jpeg", "gif", "webp"}:
                    raise ValueError("Unsupported photo metadata")
                payload = archive.read(f"photos/{digest}.{extension}")
                if hashlib.md5(payload, usedforsecurity=False).hexdigest() != digest:
                    raise ValueError("A photo failed its source checksum")
                signatures = {"png": payload.startswith(b"\x89PNG\r\n\x1a\n"), "jpg": payload.startswith(b"\xff\xd8"), "jpeg": payload.startswith(b"\xff\xd8"), "gif": payload.startswith((b"GIF87a", b"GIF89a")), "webp": payload.startswith(b"RIFF") and payload[8:12] == b"WEBP"}
                if not signatures[extension]:
                    raise ValueError("Photo bytes do not match their declared format")
                media[photo["identifier"]] = (extension, payload)
    return source, media


def convert_entry(entry: dict, image_urls: dict[str, str]) -> tuple[str, dict, str]:
    """Day One run attributes and embedded photos -> Tiptap nodes.

    Keep original text/richText in the retained archive; the editable document
    preserves text runs, paragraph breaks, headings, emphasis and photo order.
    """
    rich = json.loads(entry.get("richText") or "{}")
    runs = rich.get("contents")
    if not isinstance(runs, list):
        runs = [{"text": re.sub(r"!\[.*?\]\(dayone-moment://[^)]+\)", "", entry.get("text", "")), "attributes": {}}]
    blocks, current, line = [], [], {}

    def flush(force=False):
        nonlocal current, line
        if not current and not force:
            return
        level = line.get("header")
        node = {"type": "heading", "attrs": {"level": level}} if isinstance(level, int) and 1 <= level <= 6 else {"type": "paragraph"}
        if current:
            node["content"] = current
        blocks.append(node)
        current, line = [], {}

    for run in runs:
        attributes = run.get("attributes") or {}
        for fragment in re.split(r"(\n)", run.get("text") or ""):
            if fragment == "\n":
                line = attributes.get("line") or line
                flush(True)
            elif fragment:
                line = attributes.get("line") or line
                marks = [{"type": mark} for source, mark in [("bold", "bold"), ("italic", "italic"), ("underline", "underline"), ("strikethrough", "strike"), ("code", "code")] if attributes.get(source)]
                link = attributes.get("link")
                if isinstance(link, str) and link.startswith(("https://", "http://")):
                    marks.append({"type": "link", "attrs": {"href": link}})
                current.append({"type": "text", "text": fragment, **({"marks": marks} if marks else {})})
        for item in run.get("embeddedObjects", []):
            if item.get("type") == "photo":
                flush()
                identifier = item.get("identifier")
                if identifier not in image_urls:
                    raise ValueError("An embedded photo is missing from the export")
                blocks.append({"type": "image", "attrs": {"src": image_urls[identifier], "alt": "Imported journal photo", "title": None}})
            else:
                raise ValueError("Unsupported embedded object; import stopped to avoid data loss")
    flush()
    if not blocks:
        blocks = [{"type": "paragraph"}]
    document = {"type": "doc", "content": blocks}
    text = "\n\n".join("".join(node.get("text", "") for node in block.get("content", [])) for block in blocks)
    first_line = next((line.strip() for line in text.splitlines() if line.strip()), "")
    title = first_line[:240] or source_date(entry["creationDate"]).strftime("Journal · %B %d, %Y")
    return title, document, text
