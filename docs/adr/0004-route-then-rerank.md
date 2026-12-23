# 4. Find the contract first, then rerank

**Status:** accepted

## Context

Contracts resemble each other. "What law governs the Bluefly agreement?" has twenty similar governing-law clauses
to choose from, and only one is right.

## Options

Each one is a switch in `SearchConfig`, so the evaluation can compare them: fixed-length or clause passages;
keyword, vector or both; limit the search to named contracts or not; rerank or not.

## Decision

Match party names from the question against the contracts and search only those. Remove the names from the query.
Search by keyword and by vector, join both rankings with reciprocal rank fusion, and let a small cross-encoder
sort the best candidates.

Share of the passages marked by lawyers that is found in the first 8 results (at least half of the passage has to be
covered), on the 8 development contracts (144 questions) and on the 12 held-out
contracts (232 questions). Decisions were made on the development contracts only.

| Configuration | Development | Held out |
|---|---|---|
| Fixed-length passages, vector | 0.641 | 0.589 |
| Clause passages, vector | 0.717 | 0.591 |
| Clause passages, hybrid | 0.600 | 0.476 |
| + contract routing, keyword only | 0.725 | 0.685 |
| + contract routing, vector only | 0.863 | 0.812 |
| + contract routing, hybrid | 0.830 | 0.798 |
| + routing and reranking, vector only | 0.871 | 0.830 |
| **+ routing and reranking, hybrid (used)** | **0.878** | **0.826** |

What this shows:

- Routing is the big step. It depends on the question naming a party, and every question in this evaluation
  does, so the gain is smaller for questions that do not. Without a named contract the used configuration scores
  0.694 on the held-out contracts.
- Clause passages gave nothing on held-out contracts. They are kept because a clause is what a reader wants to
  see and cite.
- Keyword search did not pay for itself on held-out contracts. It is kept for exact terms such as defined names
  and section numbers, which these questions do not contain. That is a judgement, not a result.

## Costs

The reranker takes most of the search time: about 0.1 s for one contract and 0.5 s across all of them. A contract that is described but not named ("the coffee deal") is not routed.

## Revisit when

There is a question set without contract names. It should decide whether keyword search stays.
