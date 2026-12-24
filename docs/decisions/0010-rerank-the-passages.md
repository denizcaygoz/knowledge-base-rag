# 0010: Order the passages with a reranking model

Status: accepted, 2026-12-24

## Context

The search compares a vector of the question with vectors of the passages. Every vector was made without
knowing the other text, so it holds only the general meaning. With 70 development questions, 10 of the 74
needed passages were not among the first five results, and 5 were not among the first ten. The language model
never saw those five.

Three ideas were tested one after the other: other chunk sizes, an additional keyword search, and reranking. The
rule for adopting one was fixed before the first measurement:

- Recall@5 rises by at least 5 points, and Recall@10 does not fall.
- At least twice as many questions get better as worse.
- The number of correct answers does not fall.
- If two are equal, the simpler one stays.

## Decision

The search returns 30 passages. The reranking model bge-reranker-v2-m3 reads the question together with each of
them and gives a score. The language model gets the best 10.

```text
question -> search with role filter -> 30 passages -> reranking model -> best 10 -> language model
```

- The chunks stay as they are, one per section. No keyword search is added.
- The reranking model gets only what the search returns, so the role filter also applies to it.
- It runs in `llama-server`, the program that Ollama brings along for its own models. Ollama itself has no
  interface for reranking. The backend starts and stops it.
- Without the model file or after a failure, the passages stay in the order of the search. The answer still
  comes, and the Inspector says which order was used.

## Measured on 2026-12-24

| | Needed passages in the first 5 | In the first 10 | Correct and complete answers |
|---|---:|---:|---:|
| Search by meaning alone | 64 of 74 | 69 of 74 | 51 of 70 |
| With bge-reranker-v2-m3 | 71 of 74 | 72 of 74 | 53 of 70 |
| With Qwen3-Reranker 0.6B | 68 of 74 | 71 of 74 | not graded |

In the final measurement with the 30 held-out questions, both orders found 27 of 28 passages among the first five. The
gain does not show there, because the search alone was already that good. All results and the failed cases are in
`eval/experiments/README.md`.

## Alternatives

| Option | For | Against |
|---|---|---|
| Smaller chunks, or windows of a fixed length | More places for different passages | Measured: no variant reaches the rule |
| Keyword search in addition | Finds exact names and codes | Measured: helps 5 questions and harms 6 |
| Qwen3-Reranker 0.6B | From the same family as the other models | Finds 3 passages fewer and takes twice as long |
| A Python library for reranking | Does not depend on Ollama's files | Needs PyTorch, several gigabytes for one small model |

## Consequences

- A question takes about 0.2 seconds longer. The model needs about 0.5 GB of video memory and frees most of it
  after five minutes without a question.
- The gain in the answers is small: 9 answers got better and 7 got worse. None of these 7 lost a needed passage.
  The language model reacts to the order and to the other passages around the right one.
- `llama-server` is an internal part of Ollama. An update can rename or remove it. The system then works without
  the new order, and the health check shows it.
- The model is a third download, 636 MB, published under Apache 2.0.
