# 3. Exact vector search in Postgres

**Status:** accepted

## Context

The collection has 20 contracts and about 900 passages. Each visitor may add three contracts. Searches are
limited to contracts the visitor may see, and usually to one contract.

## Options

1. A separate vector database.
2. pgvector with an approximate index (HNSW).
3. pgvector with an exact scan.

## Decision

Option 3. Every query filters by visibility and often by contract. An approximate index finds neighbours first
and filters afterwards, so it can return too few results for a narrow filter. An exact scan has no such failure
and nothing to tune.

Measured with `EXPLAIN (ANALYZE, BUFFERS)`, median of 7 runs on an Apple silicon laptop. The large copy repeats
the collection 50 times, with noise added to the vectors.

| Query | 20 contracts, 902 passages | 1,000 contracts, 45,100 passages |
|---|---|---|
| Vector search, one contract | 0.1 ms | 0.5 ms |
| Vector search, all contracts | 1.9 ms | 89 ms |
| Keyword search, one contract | 0.2 ms | 0.8 ms |
| Keyword search, all contracts | 4.0 ms | 139 ms |

What the indexes are worth on the large copy:

- `UNIQUE (document_id, strategy, ordinal)` serves the search in one contract. Without it, the vector search
  takes 14 ms instead of 0.5 ms, and the contract list with its passage counts takes 7 s instead of 7 ms.
- The GIN index on `search` helps questions with rare words: "What happens to escrow of source code?" takes
  5 ms instead of 55 ms. For a question with common contract words the planner ignores it, because the words
  are joined with OR and nearly every passage matches. On the real collection it saves less than a millisecond.
  It stays because writing it costs little (about 0.01 s for 900 passages).

## Costs

The time of a search over all contracts grows with the collection.

## Revisit when

A search over all contracts passes 100 ms, somewhere below 50,000 passages. The first step would be to rank contracts
before passages. After that, HNSW with iterative scans, measured for recall against the exact result.
