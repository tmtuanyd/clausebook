"""Run an evaluation and store its result in data/evals: `uv run python -m evals retrieval`."""

import argparse
import asyncio
import json
import platform
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from clausebook.config import get_settings
from clausebook.db.pool import create_pool
from clausebook.embeddings import Embedder, Reranker
from clausebook.services.retrieval import RetrievalService
from evals import retrieval
from evals.dataset import load_questions


def save(path: Path, result: dict[str, Any]) -> None:
    stamped = {
        "ran_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "machine": f"{platform.system()} {platform.machine()}",
        **result,
    }
    path.write_text(json.dumps(stamped, indent=2, ensure_ascii=False) + "\n")
    print(f"saved {path}")


async def main() -> None:
    parser = argparse.ArgumentParser(prog="evals")
    parser.add_argument("suite", choices=["retrieval"])
    arguments = parser.parse_args()
    settings = get_settings()
    async with await create_pool(settings.database_url) as pool:
        embedder = Embedder(settings.model_cache_dir)
        search = RetrievalService(pool, embedder, Reranker(settings.model_cache_dir))
        questions = await load_questions(pool, settings.data_dir)
        match arguments.suite:
            case "retrieval":
                save(
                    settings.data_dir / "evals" / "retrieval.json",
                    await retrieval.evaluate(search, questions),
                )


asyncio.run(main())
