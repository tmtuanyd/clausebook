"""Find the passages a question needs.

name the contracts -> search by keyword and by meaning -> fuse ranks -> take a share per contract

`SearchConfig` holds every choice as a switch, so the evals can turn each one
off and show what it is worth. `DEFAULT` is what the application uses.
"""

import asyncio
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

import asyncpg

from clausebook.db import chunks, documents
from clausebook.db.chunks import ChunkRow, Strategy
from clausebook.domain.fusion import fuse
from clausebook.domain.models import Passage
from clausebook.domain.routing import named_documents, without_names
from clausebook.embeddings import Embedder, Reranker

_CANDIDATES_PER_DOCUMENT = 20
_RERANKED = 80
"""Most passages read by the reranker for one question, shared between the contracts."""


@dataclass(frozen=True, slots=True)
class SearchConfig:
    name: str
    strategy: Strategy = "clause"
    keywords: bool = True
    vectors: bool = True
    route_by_name: bool = True
    rerank: bool = True


DEFAULT = SearchConfig("Clauses, contract routing, hybrid search, reranking")


@dataclass(frozen=True, slots=True)
class SearchResult:
    searched: list[str]
    passages: list[Passage]


class RetrievalService:
    def __init__(
        self, pool: asyncpg.Pool, embedder: Embedder, reranker: Reranker | None = None
    ) -> None:
        self._pool = pool
        self._embedder = embedder
        self._reranker = reranker

    async def search(
        self,
        owner: str | None,
        question: str,
        scope: Sequence[str] = (),
        config: SearchConfig = DEFAULT,
        limit: int | None = None,
    ) -> SearchResult:
        """Search the visitor's visible contracts, or only those in `scope`."""
        visible = [
            document
            for document in await documents.list_visible(self._pool, owner)
            if not scope or document.id in scope
        ]
        searched = [document.id for document in visible]
        if config.route_by_name:
            names = {d.id: [d.title, *d.parties] for d in visible}
            if named := named_documents(question, names):
                searched = named
                question = without_names(question, [name for id_ in named for name in names[id_]])
        if not searched:
            return SearchResult([], [])

        ranked = await self._rank(owner, question, searched, config)
        if limit is not None:
            return SearchResult(searched, ranked[:limit])
        return SearchResult(searched, _share(ranked, _share_per_document(len(searched))))

    async def _rank(
        self, owner: str | None, question: str, searched: list[str], config: SearchConfig
    ) -> list[Passage]:
        per_document = _CANDIDATES_PER_DOCUMENT
        limit = per_document * len(searched)

        async def by_keyword() -> list[ChunkRow]:
            if not config.keywords:
                return []
            return await chunks.search_keywords(
                self._pool, owner, config.strategy, question, searched, per_document, limit
            )

        async def by_meaning() -> list[ChunkRow]:
            if not config.vectors:
                return []
            embedding = await self._embedder.embed_question(question)
            return await chunks.search_vectors(
                self._pool, owner, config.strategy, embedding, searched, per_document, limit
            )

        keyword_rows, vector_rows = await asyncio.gather(by_keyword(), by_meaning())
        keyword_ranks = {row.id: rank for rank, row in enumerate(keyword_rows, start=1)}
        vector_ranks = {row.id: rank for rank, row in enumerate(vector_rows, start=1)}
        rows = {row.id: row for row in (*keyword_rows, *vector_rows)}
        ranked = [
            Passage(
                chunk_id=row.id,
                document_id=row.document_id,
                document_title=row.document_title,
                clause=row.heading,
                page=row.page,
                text=row.text,
                start=row.text_start,
                end=row.text_end,
                keyword_rank=keyword_ranks.get(row.id),
                vector_rank=vector_ranks.get(row.id),
            )
            for row in (
                rows[chunk_id] for chunk_id in fuse([list(keyword_ranks), list(vector_ranks)])
            )
        ]
        return await self._rerank(question, ranked) if config.rerank else ranked

    async def _rerank(self, question: str, ranked: list[Passage]) -> list[Passage]:
        """Read the question together with each of the best candidates and sort again."""
        if self._reranker is None:
            raise RuntimeError("this search configuration needs a reranker")
        documents_found = len({passage.document_id for passage in ranked})
        head = _share(ranked, _RERANKED // max(documents_found, _RERANKED // 30))
        texts = [f"{p.document_title}. {p.clause}\n{p.text}" for p in head]
        scores = await self._reranker.score(question, texts)
        by_score = sorted(zip(scores, head, strict=True), key=lambda pair: -pair[0])
        chosen = {passage.chunk_id for passage in head}
        return [passage for _, passage in by_score] + [
            passage for passage in ranked if passage.chunk_id not in chosen
        ]


def _share_per_document(documents_searched: int) -> int:
    """Fewer contracts get more passages each, which keeps the prompt at a similar size."""
    if documents_searched == 1:
        return 8
    return 4 if documents_searched <= 4 else 2


def _share(ranked: Sequence[Passage], per_document: int) -> list[Passage]:
    taken: defaultdict[str, int] = defaultdict(int)
    chosen = []
    for passage in ranked:
        if taken[passage.document_id] < per_document:
            taken[passage.document_id] += 1
            chosen.append(passage)
    return chosen
