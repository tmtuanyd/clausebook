"""Documents and their pages.

Every read takes the visitor's `owner` value and goes through `VISIBLE`, so
the rule "public contracts plus your own uploads that have not expired" is
written once and cannot be forgotten in a query.
"""

from dataclasses import dataclass
from datetime import datetime

import asyncpg

from clausebook.domain.document import PageText, Word

VISIBLE = "(d.owner IS NULL OR (d.owner = $1 AND d.expires_at > now()))"


@dataclass(frozen=True, slots=True)
class DocumentRow:
    id: str
    title: str
    kind: str
    parties: list[str]
    page_count: int
    clause_count: int
    expires_at: datetime | None


_COLUMNS = """
    d.id, d.title, d.kind, d.parties, d.page_count, d.expires_at,
    (SELECT count(*)::int FROM chunks c WHERE c.document_id = d.id AND c.strategy = 'clause')
        AS clause_count
"""


async def list_visible(pool: asyncpg.Pool, owner: str | None) -> list[DocumentRow]:
    rows = await pool.fetch(
        f"SELECT {_COLUMNS} FROM documents d WHERE {VISIBLE} ORDER BY d.owner NULLS LAST, d.title",
        owner,
    )
    return [DocumentRow(**dict(row)) for row in rows]


async def get_visible(
    pool: asyncpg.Pool, owner: str | None, document_id: str
) -> DocumentRow | None:
    row = await pool.fetchrow(
        f"SELECT {_COLUMNS} FROM documents d WHERE {VISIBLE} AND d.id = $2", owner, document_id
    )
    return DocumentRow(**dict(row)) if row else None


async def get_file(pool: asyncpg.Pool, owner: str | None, document_id: str) -> bytes | None:
    """The PDF of an upload. Public contracts are served as static files by the web app."""
    data: bytes | None = await pool.fetchval(
        f"SELECT d.file FROM documents d WHERE {VISIBLE} AND d.id = $2", owner, document_id
    )
    return data


async def pages_between(
    pool: asyncpg.Pool, document_id: str, start: int, end: int
) -> tuple[PageText, ...]:
    """The pages that contain a character range. The caller has already checked access."""
    rows = await pool.fetch(
        """
        SELECT number, width, height, text_start, text, words FROM pages
        WHERE document_id = $1 AND text_start < $3 AND text_start + length(text) > $2
        ORDER BY number
        """,
        document_id,
        start,
        end,
    )
    return tuple(
        PageText(
            number=row["number"],
            width=row["width"],
            height=row["height"],
            start=row["text_start"],
            text=row["text"],
            words=tuple(Word(*word) for word in row["words"]),
        )
        for row in rows
    )


async def delete_expired(pool: asyncpg.Pool) -> int:
    status = await pool.execute("DELETE FROM documents WHERE expires_at <= now()")
    await pool.execute("DELETE FROM answers WHERE expires_at <= now()")
    return int(status.split()[-1])


async def delete_own(pool: asyncpg.Pool, owner: str, document_id: str) -> bool:
    """Delete an upload and the answers that quote it."""
    async with pool.acquire() as connection, connection.transaction():
        await connection.execute(
            "DELETE FROM answers WHERE owner = $1 AND payload->'searched' ? $2",
            owner,
            document_id,
        )
        status = await connection.execute(
            "DELETE FROM documents WHERE owner = $1 AND id = $2", owner, document_id
        )
    return status == "DELETE 1"
