"""A real database and the real search models; only the language model is replaced."""

import asyncio
import os
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import httpx
import pytest
import pytest_asyncio
import uvicorn
from fastapi import FastAPI

from clausebook.cli import migrate
from clausebook.config import LOCAL_DATABASE_URL, Settings
from clausebook.db.pool import create_pool
from clausebook.embeddings import Embedder
from clausebook.http.app import create_app
from clausebook.llm.base import Finished, ModelError, TextPiece, usage_of
from clausebook.services.ingestion import IngestionService, load_manifest

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ("bluefly-ibm", "xpresspa-calm")


@dataclass
class ScriptedModel:
    """Writes what the test tells it to, and records how it was used."""

    name: str = "claude-opus-5-6"
    output: str = ""
    error: ModelError | None = None
    pause: float = 0.0
    prompts: list[str] = field(default_factory=list)
    closed_early: bool = False

    async def generate(self, system: str, prompt: str) -> AsyncGenerator[TextPiece | Finished]:
        self.prompts.append(prompt)
        finished = False
        try:
            for index in range(0, len(self.output), 12):
                await asyncio.sleep(self.pause)
                yield TextPiece(self.output[index : index + 12])
            if self.error:
                raise self.error
            finished = True
            yield Finished(usage_of(self.name, 1_000, 100))
        finally:
            self.closed_early = not finished


@pytest.fixture(scope="session")
def database_url() -> str:
    return os.environ.get(
        "TEST_DATABASE_URL",
        urlunsplit(urlsplit(LOCAL_DATABASE_URL)._replace(path="/clausebook_test")),
    )


@pytest_asyncio.fixture(scope="session")
async def database(database_url: str) -> AsyncIterator[asyncpg.Pool]:
    admin = await asyncpg.connect(urlunsplit(urlsplit(database_url)._replace(path="/postgres")))
    name = urlsplit(database_url).path[1:]
    await admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    await admin.execute(f'CREATE DATABASE "{name}"')
    await admin.close()
    await asyncio.to_thread(migrate, database_url)

    settings = settings_for(database_url)
    async with await create_pool(database_url) as pool:
        ingestion = IngestionService(pool, Embedder(settings.model_cache_dir), settings)
        for document in load_manifest(settings.data_dir):
            if document.id in CONTRACTS:
                path = ROOT / "data" / "contracts" / f"{document.id}.pdf"
                await ingestion.add_public(document, path, with_baseline=False)
        yield pool


@pytest_asyncio.fixture
async def clean(database: asyncpg.Pool) -> asyncpg.Pool:
    """The database without anything that a test may have left behind."""
    await database.execute("TRUNCATE answers, daily_usage, review_decisions, review_cells")
    await database.execute("DELETE FROM documents WHERE owner IS NOT NULL")
    return database


def settings_for(database_url: str, **changes: object) -> Settings:
    return Settings.model_validate(
        {"database_url": database_url, "model_cache_dir": ROOT / "api" / ".models", **changes}
    )


@pytest.fixture
def model() -> ScriptedModel:
    return ScriptedModel()


@asynccontextmanager
async def running(app: FastAPI) -> AsyncIterator[str]:
    """Serve on a real socket. An in-memory client cannot stream or disconnect."""
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="error"))
    task = asyncio.create_task(server.serve())
    while not server.started:
        if task.done():
            task.result()
        await asyncio.sleep(0.02)
    port = server.servers[0].sockets[0].getsockname()[1]
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        await task


@pytest_asyncio.fixture
async def service_url(
    clean: asyncpg.Pool, database_url: str, model: ScriptedModel
) -> AsyncIterator[str]:
    app = create_app(settings_for(database_url, questions_per_visitor_per_day=3), model)
    async with running(app) as url:
        yield url


@pytest_asyncio.fixture
async def visitor(service_url: str) -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(base_url=service_url, timeout=30) as client:
        yield client


@pytest_asyncio.fixture
async def stranger(service_url: str) -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(base_url=service_url, timeout=30) as client:
        yield client
