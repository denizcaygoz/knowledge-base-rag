# 0002: Use PostgreSQL with pgvector

Status: accepted, 2026-12-20

## Context

We need vector search, a role filter, keyword search, conversations and traces. The dataset is
small: we expect fewer than 1,000 chunks.

## Decision

Store everything in PostgreSQL and use the pgvector extension for vector search. Use exact search,
without an approximate index.

## Alternatives

| Option | For | Against |
|---|---|---|
| Qdrant | Built for vector search, strong filtering | Conversations and traces would need a second database |
| sqlite-vec | Simplest setup, no server | Its authors describe it as pre-v1 and expect breaking changes |
| NumPy in memory | Enough for this size, easiest to understand | No persistence and no SQL filter |

## Consequences

- The role filter is an ordinary SQL condition in the same query as the search.
- [pgvector searches exactly by default](https://github.com/pgvector/pgvector), so no close match is
  missed. With far more data we would need an approximate index, and filtering would then need
  extra care.
- PostgreSQL's [built-in ranking functions](https://www.postgresql.org/docs/current/textsearch-controls.html)
  are `ts_rank` and `ts_rank_cd`, not BM25. We measured both, and neither
  improved the search, see `eval/experiments/README.md`.
- A test calculates one cosine similarity by hand in Python and compares it with the database.

Sources checked on 2026-12-20.
