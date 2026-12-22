"""Run an evaluation and store its result in data/evals: `uv run python -m evals retrieval`."""

import argparse
import asyncio
import json
import platform
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from clausebook.config import Settings, get_settings
from clausebook.db.pool import create_pool
from clausebook.embeddings import Embedder, Reranker
from clausebook.llm.base import LanguageModel
from clausebook.services.answering import AnsweringService
from clausebook.services.container import connect_model
from clausebook.services.ingestion import IngestionService
from clausebook.services.limits import DailyLimits
from clausebook.services.retrieval import RetrievalService
from clausebook.services.review import ReviewService
from evals import answers, injection, recording, retrieval
from evals.dataset import load_questions

_JUDGE = "claude-sonnet-5-6"
"""A different model from the one that answers, so that it does not grade its own style."""


def save(path: Path, result: dict[str, Any]) -> None:
    stamped = {
        "ran_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "machine": f"{platform.system()} {platform.machine()}",
        **result,
    }
    path.write_text(json.dumps(stamped, indent=2, ensure_ascii=False) + "\n")
    print(f"saved {path}")


def _model(settings: Settings, name: str) -> LanguageModel:
    model = connect_model(settings.model_copy(update={"answer_model": name}))
    if model is None:
        raise SystemExit("This needs a model: set ANTHROPIC_API_KEY, or USE_CLAUDE_LOGIN=true.")
    return model


async def main() -> None:
    parser = argparse.ArgumentParser(prog="evals")
    parser.add_argument("suite", choices=["retrieval", "answers", "injection", "record"])
    parser.add_argument("--only", help="record a single example question")
    arguments = parser.parse_args()
    settings = get_settings()
    async with await create_pool(settings.database_url) as pool:
        embedder = Embedder(settings.model_cache_dir)
        search = RetrievalService(pool, embedder, Reranker(settings.model_cache_dir))
        limits = DailyLimits(pool, settings)
        model = None if arguments.suite == "retrieval" else _model(settings, settings.answer_model)
        answering = AnsweringService(pool, search, model, limits, settings)
        results = settings.data_dir / "evals"
        questions = await load_questions(pool, settings.data_dir)
        match arguments.suite:
            case "retrieval":
                save(
                    results / "retrieval.json",
                    await retrieval.evaluate(search, questions),
                )
            case "answers":
                save(
                    results / "answers.json",
                    await answers.evaluate(answering, _model(settings, _JUDGE), questions),
                )
            case "injection":
                ingestion = IngestionService(pool, embedder, settings)
                save(
                    results / "injection.json", await injection.evaluate(pool, ingestion, answering)
                )
            case "record":
                await recording.record_answers(answering, settings.data_dir, arguments.only)
                if not arguments.only:
                    review = ReviewService(pool, search, model, limits)
                    await recording.record_review(review, settings.data_dir)


# The guard is needed: the process that reads PDFs imports this module again.
if __name__ == "__main__":
    asyncio.run(main())
