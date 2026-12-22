"""Measure the search on its own. No model is called, so this is free and repeatable."""

import statistics
import time
from collections.abc import Sequence
from dataclasses import replace
from typing import Any

from clausebook.domain.models import Passage
from clausebook.services.retrieval import DEFAULT, RetrievalService, SearchConfig
from evals.dataset import ACROSS_ALL, Question, Span

DEPTHS = (1, 3, 5, 8)

_ROUTED = "Clauses, contract routing"
CONFIGS = (
    SearchConfig(
        "Fixed-length chunks, vector search",
        strategy="fixed",
        keywords=False,
        route_by_name=False,
        rerank=False,
    ),
    SearchConfig("Clauses, vector search", keywords=False, route_by_name=False, rerank=False),
    SearchConfig("Clauses, hybrid search", route_by_name=False, rerank=False),
    SearchConfig(f"{_ROUTED}, keyword search", vectors=False, rerank=False),
    SearchConfig(f"{_ROUTED}, vector search", keywords=False, rerank=False),
    SearchConfig(f"{_ROUTED}, hybrid search", rerank=False),
    SearchConfig(f"{_ROUTED}, vector search, reranking", keywords=False),
    SearchConfig(f"{_ROUTED}, hybrid search, reranking"),
)


def recall(spans: Sequence[Span], passages: Sequence[Passage], document_id: str) -> float:
    """The share of expert passages that are at least half covered by what was retrieved."""
    ranges = [(p.start, p.end) for p in passages if p.document_id == document_id]
    return statistics.mean(_covered(span, ranges) >= 0.5 for span in spans)


def _covered(span: Span, ranges: list[tuple[int, int]]) -> float:
    found = {
        offset
        for start, end in ranges
        for offset in range(max(start, span.start), min(end, span.end))
    }
    return len(found) / (span.end - span.start)


async def evaluate(retrieval: RetrievalService, questions: Sequence[Question]) -> dict[str, Any]:
    answerable = [question for question in questions if question.spans]
    results = []
    for config in CONFIGS:
        await retrieval.search(None, "warm up", config=config, limit=1)
        scores: dict[str, dict[int, list[float]]] = {
            split: {depth: [] for depth in DEPTHS} for split in ("dev", "test")
        }
        times = []
        for question in answerable:
            started = time.perf_counter()
            result = await retrieval.search(None, question.text, config=config, limit=max(DEPTHS))
            times.append((time.perf_counter() - started) * 1000)
            for depth in DEPTHS:
                scores[question.split][depth].append(
                    recall(question.spans, result.passages[:depth], question.document_id)
                )
        results.append(
            {
                "name": config.name,
                "used_by_app": replace(config, name=DEFAULT.name) == DEFAULT,
                "recall": {
                    split: {str(k): round(statistics.mean(v), 4) for k, v in depths.items()}
                    for split, depths in scores.items()
                },
                "latency_ms": {
                    "p50": round(statistics.median(times), 1),
                    "p95": round(statistics.quantiles(times, n=20)[-1], 1),
                },
            }
        )
        print(config.name, results[-1]["recall"], results[-1]["latency_ms"])
    return {
        "across_all_contracts": await _evaluate_across_all(retrieval, questions),
        "questions": {s: sum(q.split == s for q in answerable) for s in ("dev", "test")},
        "contracts": {
            s: len({q.document_id for q in questions if q.split == s}) for s in ("dev", "test")
        },
        "configs": results,
    }


async def _evaluate_across_all(
    retrieval: RetrievalService, questions: Sequence[Question]
) -> list[dict[str, Any]]:
    """Ask about every contract at once, as the application does it: two passages from each."""
    results = []
    for config in (replace(DEFAULT, name="Without reranking", rerank=False), DEFAULT):
        scores: dict[str, list[float]] = {"dev": [], "test": []}
        times = []
        for topic, text in ACROSS_ALL.items():
            started = time.perf_counter()
            result = await retrieval.search(None, text, config=config)
            times.append((time.perf_counter() - started) * 1000)
            for question in questions:
                if question.topic == topic and question.spans and question.id.endswith("/legal"):
                    scores[question.split].append(
                        recall(question.spans, result.passages, question.document_id)
                    )
        results.append(
            {
                "name": config.name,
                "recall": {split: round(statistics.mean(v), 4) for split, v in scores.items()},
                "p50_ms": round(statistics.median(times), 1),
            }
        )
        print("across all:", results[-1])
    return results
