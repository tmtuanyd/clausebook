"""Combine rankings from different searches.

Keyword scores and cosine distances are not on the same scale, so adding them
needs tuned weights. Reciprocal rank fusion uses only the positions: a passage
that both searches place high wins, and no weight has to be tuned.
Cormack, Clarke and Büttcher, SIGIR 2009.
"""

from collections.abc import Sequence

RRF_K = 60


def fuse(rankings: Sequence[Sequence[str]], k: int = RRF_K) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for position, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1 / (k + position)
    return sorted(scores, key=lambda item: -scores[item])
