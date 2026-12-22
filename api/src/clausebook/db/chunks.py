"""The two searches over passages: by keyword and by meaning."""

from dataclasses import dataclass
from typing import Literal

import asyncpg
import numpy as np
from numpy.typing import NDArray

from clausebook.db.documents import VISIBLE

Vector = NDArray[np.float32]
Strategy = Literal["clause", "fixed"]


@dataclass(frozen=True, slots=True)
class ChunkRow:
    id: str
    document_id: str
    document_title: str
    heading: str
    page: int
    text: str
    text_start: int
    text_end: int


_COLUMNS = """
    c.id, c.document_id, d.title AS document_title, c.heading, c.page, c.text,
    c.text_start, c.text_end
"""

# Questions are full of words the clause does not contain. websearch_to_tsquery
# would require all of them, so the words are joined with OR and the ranking
# decides. 32 divides the score by itself + 1, 1 dampens long passages.
_KEYWORD = f"""
    WITH question AS (
        SELECT replace(plainto_tsquery('english', $3)::text, '&', '|')::tsquery AS words
    )
    SELECT ranked.* FROM (
        SELECT {_COLUMNS},
            ts_rank_cd(c.search, question.words, 1) AS score,
            row_number() OVER (
                PARTITION BY c.document_id
                ORDER BY ts_rank_cd(c.search, question.words, 1) DESC, c.id
            ) AS place
        FROM chunks c JOIN documents d ON d.id = c.document_id, question
        WHERE {VISIBLE} AND c.strategy = $2 AND c.search @@ question.words
            AND (cardinality($4::text[]) = 0 OR c.document_id = ANY($4))
    ) ranked
    WHERE ranked.place <= $5 ORDER BY ranked.score DESC, ranked.id LIMIT $6
"""

# An exact scan: see docs/adr for why there is no approximate index at this size.
_VECTOR = f"""
    SELECT ranked.* FROM (
        SELECT {_COLUMNS},
            c.embedding <=> $3 AS distance,
            row_number() OVER (PARTITION BY c.document_id ORDER BY c.embedding <=> $3, c.id)
                AS place
        FROM chunks c JOIN documents d ON d.id = c.document_id
        WHERE {VISIBLE} AND c.strategy = $2
            AND (cardinality($4::text[]) = 0 OR c.document_id = ANY($4))
    ) ranked
    WHERE ranked.place <= $5 ORDER BY ranked.distance, ranked.id LIMIT $6
"""


async def search_keywords(
    pool: asyncpg.Pool,
    owner: str | None,
    strategy: Strategy,
    question: str,
    document_ids: list[str],
    per_document: int,
    limit: int,
) -> list[ChunkRow]:
    rows = await pool.fetch(_KEYWORD, owner, strategy, question, document_ids, per_document, limit)
    return [_chunk(row) for row in rows]


async def search_vectors(
    pool: asyncpg.Pool,
    owner: str | None,
    strategy: Strategy,
    embedding: Vector,
    document_ids: list[str],
    per_document: int,
    limit: int,
) -> list[ChunkRow]:
    rows = await pool.fetch(_VECTOR, owner, strategy, embedding, document_ids, per_document, limit)
    return [_chunk(row) for row in rows]


async def get_chunk(pool: asyncpg.Pool, owner: str | None, chunk_id: str) -> ChunkRow | None:
    row = await pool.fetchrow(
        f"SELECT {_COLUMNS} FROM chunks c JOIN documents d ON d.id = c.document_id"
        f" WHERE {VISIBLE} AND c.id = $2",
        owner,
        chunk_id,
    )
    return _chunk(row) if row else None


async def list_clauses(pool: asyncpg.Pool, owner: str | None, document_id: str) -> list[ChunkRow]:
    rows = await pool.fetch(
        f"SELECT {_COLUMNS} FROM chunks c JOIN documents d ON d.id = c.document_id"
        f" WHERE {VISIBLE} AND c.document_id = $2 AND c.strategy = 'clause' ORDER BY c.ordinal",
        owner,
        document_id,
    )
    return [_chunk(row) for row in rows]


def _chunk(row: asyncpg.Record) -> ChunkRow:
    return ChunkRow(**{name: row[name] for name in ChunkRow.__dataclass_fields__})
