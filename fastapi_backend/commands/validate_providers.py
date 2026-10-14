"""Explicit paid-provider smoke check using only a public historical question.

Run: python -m commands.validate_providers --live [--deep]
No private notebook data, credentials, or provider error bodies are printed.
"""
import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from app.embeddings import get_embedding_provider
from app.generation import generation_ready, synthesize
from app.research import merge_sources, plan_followups, search_public, source_text


async def main(deep=False):
    result = {"checked_at": datetime.now(timezone.utc).isoformat()}
    try:
        provider = get_embedding_provider()
        vector = await asyncio.wait_for(provider.embed(["A warm lantern lights a quiet writing desk."], query=True), timeout=60)
        result["embeddings"] = {"ok": True, "model": provider.model, "dimensions": len(vector[0])}
    except Exception as error:
        result["embeddings"] = {"ok": False, "error_type": type(error).__name__}
    question = "How did Mughal emperor Akbar administer his provinces and taxation? Use scholarly, museum or primary sources, and distinguish dates and uncertainty."
    try:
        sources = await search_public(question, deep=deep)
        queries = await plan_followups(question, sources) if deep and generation_ready() else []
        groups = await asyncio.gather(*(search_public(query, deep=True) for query in queries))
        sources = merge_sources(sources, *groups)
        result["research"] = {"ok": bool(sources), "searches": 1 + len(queries), "sources": len(sources)}
        report = await synthesize(question, [{"id": index + 1, "title": source["title"], "url": source["url"], "text": source_text(source)} for index, source in enumerate(sources)])
        result["generation"] = {"ok": True, "validated_claims": len(report.claims)}
        # Portable portfolio sample: short checked quotations and source metadata only.
        output = Path("shared-data/provider-validation.json")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps({"validation": result, "question": question, "report": report.model_dump(), "sources": [{key: source[key] for key in ["url", "title", "retrieved_at"]} for source in sources], "search_queries": [question, *queries]}, indent=2), encoding="utf-8")
    except Exception as error:
        result["generation"] = {"ok": False, "error_type": type(error).__name__}
        safe_reasons = {"Generation did not return a complete supported answer", "Too many claims", "Every factual paragraph needs supporting evidence", "Citation references an unknown source", "Citation quote does not occur in its source", "Too much quoted source text"}
        if type(error) is ValueError and str(error) in safe_reasons:
            result["generation"]["reason"] = str(error)
        # Never stringify exceptions: their body/request may contain credentials.
    print(json.dumps(result, indent=2))
    return all(result.get(name, {}).get("ok") for name in ["embeddings", "research", "generation"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Allow paid provider requests")
    parser.add_argument("--deep", action="store_true", help="Up to four searches and two generation calls")
    args = parser.parse_args()
    if not args.live:
        parser.error("Pass --live to explicitly enable provider usage")
    raise SystemExit(0 if asyncio.run(main(args.deep)) else 1)
