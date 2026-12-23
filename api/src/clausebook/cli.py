"""Commands for setting up and maintaining the service: `uv run clausebook --help`."""

import argparse
import asyncio
import json
from pathlib import Path

from alembic import command
from alembic.config import Config

from clausebook.config import Settings, get_settings
from clausebook.db import documents
from clausebook.db.pool import create_pool
from clausebook.embeddings import Embedder, Reranker
from clausebook.http.app import create_app
from clausebook.local_postgres import LocalPostgres
from clausebook.services.ingestion import IngestionService, load_manifest
from clausebook.services.review import ReviewCell, store_cells

_API_DIR = Path(__file__).resolve().parents[2]


def main() -> None:
    parser = argparse.ArgumentParser(prog="clausebook")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("db-start", help="start the bundled Postgres on port 54342")
    commands.add_parser("db-stop", help="stop the bundled Postgres")
    commands.add_parser("migrate", help="bring the database schema up to date")
    commands.add_parser("models", help="download the search models")
    commands.add_parser("purge", help="delete expired uploads")
    commands.add_parser("openapi", help="write openapi.json, from which the web client is made")
    seed = commands.add_parser("seed", help="index the contract collection")
    seed.add_argument(
        "--with-baseline",
        action="store_true",
        help="also store fixed-length chunks, which only the evals use",
    )
    arguments = parser.parse_args()

    settings = get_settings()
    local = LocalPostgres(_API_DIR / ".pgdata", port=54342)
    match arguments.command:
        case "db-start":
            local.start()
            print(f"Postgres is running: {local.url}")
        case "db-stop":
            local.stop()
        case "migrate":
            migrate(settings.database_url)
        case "models":
            Embedder(settings.model_cache_dir)
            Reranker(settings.model_cache_dir)
        case "purge":
            asyncio.run(_purge(settings))
        case "openapi":
            schema = create_app(settings, model=None).openapi()
            (_API_DIR / "openapi.json").write_text(json.dumps(schema, indent=2) + "\n")
        case "seed":
            asyncio.run(_seed(settings, with_baseline=arguments.with_baseline))


def migrate(database_url: str) -> None:
    config = Config(str(_API_DIR / "alembic.ini"))
    config.attributes["database_url"] = database_url
    command.upgrade(config, "head")


async def _purge(settings: Settings) -> None:
    async with await create_pool(settings.database_url) as pool:
        print(f"Deleted {await documents.delete_expired(pool)} expired uploads.")


async def _seed(settings: Settings, *, with_baseline: bool) -> None:
    embedder = Embedder(settings.model_cache_dir)
    if with_baseline:
        Reranker(settings.model_cache_dir)  # Downloaded now, so the evals do not time it.
    async with await create_pool(settings.database_url) as pool:
        ingestion = IngestionService(pool, embedder, settings)
        for document in load_manifest(settings.data_dir):
            path = settings.data_dir / "contracts" / f"{document.id}.pdf"
            changed = await ingestion.add_public(document, path, with_baseline=with_baseline)
            print(f"{'indexed' if changed else 'up to date':>10}  {document.title}")
        recorded = settings.data_dir / "recorded" / "review.json"
        if recorded.exists():
            cells = [ReviewCell.model_validate(cell) for cell in json.loads(recorded.read_text())]
            await store_cells(pool, cells)
            print(f"{'loaded':>10}  {len(cells)} recorded review cells")
