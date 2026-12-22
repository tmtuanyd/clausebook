"""Everything a request needs, built once at start-up and passed in explicitly."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

import asyncpg

from clausebook.config import Settings
from clausebook.db.pool import create_pool
from clausebook.embeddings import Embedder, Reranker
from clausebook.llm.anthropic_api import AnthropicModel
from clausebook.llm.base import LanguageModel
from clausebook.services.answering import AnsweringService
from clausebook.services.ingestion import IngestionService
from clausebook.services.limits import DailyLimits, SearchThrottle
from clausebook.services.retrieval import RetrievalService
from clausebook.services.review import ReviewService


@dataclass(frozen=True, slots=True)
class Services:
    settings: Settings
    pool: asyncpg.Pool
    model: LanguageModel | None
    limits: DailyLimits
    throttle: SearchThrottle
    ingestion: IngestionService
    retrieval: RetrievalService
    answering: AnsweringService
    review: ReviewService


def connect_model(settings: Settings) -> LanguageModel | None:
    """The configured model, or None: the app then shows recorded answers only."""
    if settings.anthropic_api_key:
        return AnthropicModel(
            settings.anthropic_api_key.get_secret_value(),
            settings.answer_model,
            settings.answer_effort,
            settings.model_timeout_seconds,
        )
    if settings.use_claude_login:
        # Imported here because the package is not installed in production.
        from clausebook.llm.claude_login import ClaudeLoginModel

        return ClaudeLoginModel(settings.answer_model, settings.answer_effort)
    return None


@asynccontextmanager
async def open_services(settings: Settings, model: LanguageModel | None) -> AsyncIterator[Services]:
    embedder = Embedder(settings.model_cache_dir)
    reranker = Reranker(settings.model_cache_dir)
    async with await create_pool(settings.database_url) as pool:
        limits = DailyLimits(pool, settings)
        retrieval = RetrievalService(pool, embedder, reranker)
        yield Services(
            settings=settings,
            pool=pool,
            model=model,
            limits=limits,
            throttle=SearchThrottle(),
            ingestion=IngestionService(pool, embedder, settings),
            retrieval=retrieval,
            answering=AnsweringService(pool, retrieval, model, limits, settings),
            review=ReviewService(pool, retrieval, model, limits),
        )
