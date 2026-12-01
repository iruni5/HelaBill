r"""Retrieval hit@6 and refusal check on eval/assistant/questions.yaml (blueprint §7).

PowerShell, from application\HelaBill\backend:   uv run python ..\eval\assistant\score_retrieval.py
Without GEMINI_API_KEY retrieval is keyword-only, and the score says so.
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))


async def main() -> None:
    from app.core.config import get_settings
    from app.db.session import init_engine, sessionmaker
    from app.rag.retriever import get_embedder, retrieve

    settings = get_settings()
    init_engine(settings)
    questions = yaml.safe_load((Path(__file__).parent / "questions.yaml").read_text(encoding="utf-8"))
    hits = answerable = refused = unanswerable = 0
    rows = []
    mode = "keyword"
    async with sessionmaker()() as session:
        for item in questions["questions"]:
            results, mode = await retrieve(session, item["q"], embedder=get_embedder(settings))
            results = [r for r in results if r.score >= settings.knowledge_min_score]
            titles = [r.title for r in results]
            if item["expect"]:
                answerable += 1
                hit = any(item["expect"] in t for t in titles)
                hits += hit
            else:
                unanswerable += 1
                hit = not results
                refused += hit
            rows.append({"q": item["q"], "expect": item["expect"], "top": titles[:3], "ok": hit})
    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "retrieval_mode": mode,
        "hit_at_6": round(hits / max(1, answerable), 3),
        "refusal_accuracy": round(refused / max(1, unanswerable), 3),
        "answerable": answerable, "unanswerable": unanswerable, "rows": rows,
    }
    out = ROOT / "eval" / "results" / f"retrieval-{datetime.now(UTC):%Y-%m-%d}.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, indent=2))
    for row in rows:
        if not row["ok"]:
            print("MISS:", row["q"], "->", row["top"])


if __name__ == "__main__":
    asyncio.run(main())
