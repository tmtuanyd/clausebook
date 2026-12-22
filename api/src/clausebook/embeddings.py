"""Local, open-source models for search. No API key is needed.

- BAAI/bge-small-en-v1.5 (MIT), quantised ONNX build, 384 dimensions
- Xenova/ms-marco-MiniLM-L-6-v2 (Apache-2.0), a cross-encoder for reranking

Inference is CPU work that would block the event loop, so callers use the
async methods, which run it in a worker thread.
"""

import asyncio
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder

from clausebook.db.chunks import Vector

EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
RERANK_MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"
_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
"""bge models are trained with this instruction on the question side only."""


class Embedder:
    def __init__(self, cache_dir: Path) -> None:
        self._model = TextEmbedding(EMBEDDING_MODEL, cache_dir=str(cache_dir))

    async def embed_passages(self, passages: Sequence[str]) -> list[Vector]:
        return await asyncio.to_thread(self._embed, list(passages))

    async def embed_question(self, question: str) -> Vector:
        vectors = await asyncio.to_thread(self._embed, [_QUERY_PREFIX + question])
        return vectors[0]

    def _embed(self, texts: list[str]) -> list[Vector]:
        return [vector.astype(np.float32) for vector in self._model.embed(texts, batch_size=16)]


class Reranker:
    def __init__(self, cache_dir: Path) -> None:
        self._model = TextCrossEncoder(RERANK_MODEL, cache_dir=str(cache_dir))

    async def score(self, question: str, passages: Sequence[str]) -> list[float]:
        return await asyncio.to_thread(
            lambda: [float(score) for score in self._model.rerank(question, list(passages))]
        )
