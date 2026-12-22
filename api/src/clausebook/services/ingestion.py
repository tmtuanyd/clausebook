"""From a PDF to searchable passages.

read words and boxes -> split along clauses -> embed -> store in one transaction

A document becomes visible only when all of it is stored.
"""

import hashlib
import json
import secrets
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import anyio
import anyio.to_process
import asyncpg
import structlog
from asyncpg.pool import PoolConnectionProxy

from clausebook.config import Settings
from clausebook.db import documents
from clausebook.db.chunks import Strategy, Vector
from clausebook.domain.clauses import Clause, split_clauses, split_fixed
from clausebook.domain.document import DocumentText
from clausebook.embeddings import Embedder
from clausebook.pdf import UnreadablePdfError, read_pdf
from clausebook.services.errors import ServiceError

log = structlog.get_logger()

PIPELINE_VERSION = 1
"""Raise this when reading or splitting changes, so that seeding rebuilds the documents."""

_READ_TIMEOUT_SECONDS = 25
_UPLOAD_LOCK = 7421
"""Any fixed number: it names the advisory lock that makes counting uploads safe."""

# PDFium is not thread-safe, and an uploaded PDF is hostile input for a large C++
# library. One separate process solves both: a crash or an endless loop costs that
# process, not the service.
_pdf_process = anyio.CapacityLimiter(1)


@dataclass(frozen=True, slots=True)
class NewDocument:
    id: str
    title: str
    kind: str
    parties: Sequence[str]
    owner: str | None = None
    expires_at: datetime | None = None


class IngestionService:
    def __init__(self, pool: asyncpg.Pool, embedder: Embedder, settings: Settings) -> None:
        self._pool = pool
        self._embedder = embedder
        self._settings = settings

    async def add_upload(self, owner: str, file_name: str, data: bytes) -> documents.DocumentRow:
        """Store a visitor's PDF. Uploading the same file twice returns the first copy."""
        limit = self._settings.max_upload_bytes
        if len(data) > limit:
            raise ServiceError(
                "file_too_large", f"This file is larger than {limit // 1_000_000} MB.", 413
            )
        await documents.delete_expired(self._pool)
        if existing := await self._find_copy(owner, data):
            return existing
        await self._check_upload_room(self._pool, owner)

        try:
            content = await self._read(data)
        except UnreadablePdfError as error:
            raise ServiceError("unreadable_pdf", str(error), 422) from error

        document = NewDocument(
            id=f"u-{secrets.token_hex(8)}",
            title=_title_from(file_name),
            kind="Your upload",
            parties=[],
            owner=owner,
            expires_at=datetime.now(UTC) + timedelta(hours=self._settings.upload_lifetime_hours),
        )
        await self._store(document, data, content, strategies=("clause",))
        stored = await self._find_copy(owner, data)
        if stored is None:
            raise RuntimeError("the uploaded document disappeared right after it was stored")
        return stored

    async def add_public(self, document: NewDocument, path: Path, *, with_baseline: bool) -> bool:
        """Store a contract of the shared collection. Returns False if it is up to date."""
        data = await anyio.Path(path).read_bytes()
        current = await self._pool.fetchrow(
            "SELECT content_sha256, pipeline_version, title, kind, parties,"
            " EXISTS (SELECT 1 FROM chunks WHERE document_id = $1 AND strategy = 'fixed') AS fixed"
            " FROM documents WHERE id = $1",
            document.id,
        )
        wanted = (_sha256(data), PIPELINE_VERSION, document.title, document.kind)
        if (
            current is not None
            and tuple(current)[:4] == wanted
            and current["parties"] == list(document.parties)
            and (current["fixed"] or not with_baseline)
        ):
            return False
        content = await self._read(data)
        strategies: tuple[Strategy, ...] = ("clause", "fixed") if with_baseline else ("clause",)
        await self._store(document, data, content, strategies)
        return True

    async def _read(self, data: bytes) -> DocumentText:
        try:
            with anyio.fail_after(_READ_TIMEOUT_SECONDS):
                return await anyio.to_process.run_sync(
                    read_pdf,
                    data,
                    self._settings.max_upload_pages,
                    cancellable=True,
                    limiter=_pdf_process,
                )
        except (TimeoutError, anyio.BrokenWorkerProcess) as error:
            raise UnreadablePdfError("This PDF could not be read. It may be damaged.") from error

    async def _store(
        self,
        document: NewDocument,
        data: bytes,
        content: DocumentText,
        strategies: tuple[Strategy, ...],
    ) -> None:
        text = content.text
        prepared: list[tuple[Strategy, list[Clause], list[Vector]]] = []
        for strategy in strategies:
            clauses = split_clauses(text) if strategy == "clause" else split_fixed(text)
            vectors = await self._embedder.embed_passages(
                [f"{_context(document, c)}\n{text[c.start : c.end]}" for c in clauses]
            )
            prepared.append((strategy, clauses, vectors))

        async with self._pool.acquire() as connection, connection.transaction():
            if document.owner is None:
                await connection.execute("DELETE FROM documents WHERE id = $1", document.id)
            else:
                await connection.execute("SELECT pg_advisory_xact_lock($1)", _UPLOAD_LOCK)
                await self._check_upload_room(connection, document.owner)
            stored = await connection.fetchval(
                """
                INSERT INTO documents
                    (id, owner, title, kind, parties, page_count, content_sha256,
                     pipeline_version, file, expires_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                ON CONFLICT ON CONSTRAINT one_copy_per_owner DO NOTHING
                RETURNING id
                """,
                document.id,
                document.owner,
                document.title,
                document.kind,
                list(document.parties),
                len(content.pages),
                _sha256(data),
                PIPELINE_VERSION,
                data if document.owner else None,
                document.expires_at,
            )
            if stored is None:  # The same visitor uploaded the same file at the same moment.
                return
            await connection.executemany(
                "INSERT INTO pages VALUES ($1, $2, $3, $4, $5, $6, $7)",
                [
                    (
                        document.id,
                        page.number,
                        page.width,
                        page.height,
                        page.start,
                        page.text,
                        [[w.start, w.end, w.x0, w.y0, w.x1, w.y1] for w in page.words],
                    )
                    for page in content.pages
                ],
            )
            for strategy, clauses, vectors in prepared:
                await connection.executemany(
                    """
                    INSERT INTO chunks
                        (id, document_id, strategy, ordinal, heading, text, text_start,
                         text_end, page, context, embedding)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                    """,
                    [
                        (
                            f"{document.id}:{strategy[0]}{ordinal}",
                            document.id,
                            strategy,
                            ordinal,
                            clause.heading,
                            text[clause.start : clause.end],
                            clause.start,
                            clause.end,
                            content.page_at(clause.start),
                            _context(document, clause),
                            vector,
                        )
                        for ordinal, (clause, vector) in enumerate(
                            zip(clauses, vectors, strict=True)
                        )
                    ],
                )
        log.info("document_stored", document_id=document.id, pages=len(content.pages))

    async def _find_copy(self, owner: str, data: bytes) -> documents.DocumentRow | None:
        document_id = await self._pool.fetchval(
            "SELECT id FROM documents WHERE owner = $1 AND content_sha256 = $2",
            owner,
            _sha256(data),
        )
        if document_id is None:
            return None
        return await documents.get_visible(self._pool, owner, document_id)

    async def _check_upload_room(
        self, executor: asyncpg.Pool | PoolConnectionProxy, owner: str
    ) -> None:
        counts = await executor.fetchrow(
            "SELECT count(*) AS total, count(*) FILTER (WHERE owner = $1) AS own"
            " FROM documents WHERE owner IS NOT NULL",
            owner,
        )
        if counts is None:
            return
        if counts["own"] >= self._settings.max_uploads_per_visitor:
            raise ServiceError(
                "upload_limit_reached",
                f"You already have {counts['own']} contracts here. Remove one to add another.",
                409,
            )
        if counts["total"] >= self._settings.max_uploads_total:
            raise ServiceError(
                "upload_limit_reached",
                "The demo is holding as many uploads as it can. Try again tomorrow.",
                503,
            )


def load_manifest(data_dir: Path) -> list[NewDocument]:
    manifest = json.loads((data_dir / "contracts" / "manifest.json").read_text())
    return [
        NewDocument(id=item["id"], title=item["title"], kind=item["kind"], parties=item["parties"])
        for item in manifest["contracts"]
    ]


def _context(document: NewDocument, clause: Clause) -> str:
    """Said once per passage, so that a clause can be found by the name of its contract."""
    return f"{document.title}. {clause.heading}".strip()


def _title_from(file_name: str) -> str:
    stem = Path(file_name.replace("\\", "/")).stem
    title = " ".join("".join(c if c.isprintable() else " " for c in stem).split())
    return title[:100] or "Untitled contract"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
