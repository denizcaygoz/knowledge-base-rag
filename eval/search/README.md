# Measuring the Search

Measured on 2026-12-23. The search returns passages. No language model writes an answer yet.

This is how the embedding model was chosen, with the first 20 questions. Newer results with 70 and with the 30 held-out
questions are in [eval/experiments](../experiments/README.md).

## Question

Which embedding model finds the passages that a question needs, and should it run on the graphics card
or on the processor?

## Method

- 28 documents, split into 295 chunks, one per numbered section.
- The 20 development questions from `eval/questions.toml`. The 10 held-out questions were not used.
- 16 of the 20 questions have an answer in the documents. They need 24 passages in total. For the other
  4, the documents that the role may read do not contain the answer.
- A passage counts as found when a returned chunk contains the quoted evidence, or another passage that
  is marked as equal in the question file.
- Every question was also searched with all three roles, to look for restricted text.

**Recall@K** is the share of the 24 passages among the first K results. **MRR** is 1 for a question whose
first correct passage is on place 1, 1/2 for place 2 and so on, averaged over the 16 questions.

The target, set before the measurement, was a Recall@5 of at least 80%.

## Results

| Model | Device | Recall@1 | Recall@5 | Recall@10 | MRR | Leaked passages |
|---|---|---:|---:|---:|---:|---:|
| Qwen3-Embedding 0.6B | Graphics card | 14 of 24 | 19 of 24 (79%) | 22 of 24 (92%) | 0.83 | 0 |
| Qwen3-Embedding 0.6B | Processor | 14 of 24 | 19 of 24 (79%) | 22 of 24 (92%) | 0.83 | 0 |
| nomic-embed-text v1.5 | Graphics card | 13 of 24 | 19 of 24 (79%) | 21 of 24 (88%) | 0.79 | 0 |
| nomic-embed-text v1.5 | Processor | 14 of 24 | 19 of 24 (79%) | 21 of 24 (88%) | 0.82 | 0 |

**The target was missed by one passage, with both models.** For 12 of the 16 questions, all needed
passages are among the first five results.

| Model | Device | Embed a question | Embed and store all chunks | Video memory |
|---|---|---:|---:|---:|
| Qwen3-Embedding 0.6B | Graphics card | 11 ms | 4 s | 1.7 GB |
| Qwen3-Embedding 0.6B | Processor | 98 ms | 75 s | 0 |
| nomic-embed-text v1.5 | Graphics card | 6 ms | 2 s | 0.3 GB |
| nomic-embed-text v1.5 | Processor | 18 ms | 18 s | 0 |

The database needs about 10 ms for a search, including the connection.

## Decision

**Qwen3-Embedding 0.6B on the graphics card**, chosen on 2026-12-23. Both models find the same number of
passages among the first five results. Qwen3 finds one more among the first ten, and it fits into the
video memory together with the language model. The lead is too small to call it the better model in
general.

## Failed cases

Places of the needed passages. A dash means that the passage is not among the first 20.

| Question | Qwen3 | Nomic | What goes wrong |
|---|---|---|---|
| Q02: vacation days in Lisbon in 2025 | 8 | 6 | The search prefers the policy of 2026. It does not understand that the year decides |
| Q07: what changed after incident INC-2026-014 | 3, –, – | 3, –, 14 | The new rules do not mention the incident. The connection between both documents is missing |
| Q08: customer logs in an AI assistant | 2, 9 | 13, 3 | Two documents are needed. Other sections of the same policies take the places |
| Q11: vacation days after joining on 1 April | 1, 6 | 1, 7 | Examples and general sections come before the calculation rule |

## A correction after the first run

In the first version, the record at the start of every document (number, version, dates, author) was a
chunk too. For Q07, four of the first five results of Qwen3 were such records. They contain no rules, and
the database has the same information elsewhere, so they are no longer chunks. Recall@5 of Qwen3 rose from
18 to 19 of 24, Nomic stayed at 19. The earlier results are in `results/first-version/`. Do not use the
indexing times in that folder: the graphics card run of Nomic took far longer than in a clean repetition.

## Old documents are left out

Later on the same day, the search got a second filter: superseded documents are found only if the question
names a time in which they were valid, see
[decision 0008](../../docs/decisions/0008-old-documents-only-for-their-time.md). The table above is from
before this change. With Qwen3 on the graphics card, the filter gives:

| | Recall@1 | Recall@5 | Recall@10 | MRR | Leaked passages |
|---|---:|---:|---:|---:|---:|
| Before | 14 of 24 | 19 of 24 (79%) | 22 of 24 (92%) | 0.83 | 0 |
| With the filter | 14 of 24 | 20 of 24 (83%) | 22 of 24 (92%) | 0.84 | 0 |

The target of 80% is now reached, by one passage. The second passage of Q11 moved into the first five,
because an old policy no longer takes its place. Q02, Q07 and Q08 still miss a passage there.

## A smaller context for the embedding model

On 2026-12-24 the context of Qwen3 was set to 2,048 tokens, because with the default it did not fit on the
graphics card together with the language model. All results of the search stayed the same. The video memory went
from 1.7 GB to 1.0 GB.

## What we learned

- The two models find almost the same. A difference of one passage in 24 is not a reliable difference.
- The graphics card and the processor give almost the same order. The device is a question of speed and
  memory only.
- The similarity alone cannot tell whether an answer exists. With both models, one question without an
  answer reached a higher value than the weakest question with an answer.
- Ten passages instead of five would include 22 of the 24 needed ones. The chunks are short, so this may
  fit easily. Whether the answers get better has to be measured with the language model.

## Limits

- 24 passages are few. One passage more or less changes the result by 4 percentage points.
- The correction above was made after looking at these questions, so the numbers are slightly
  optimistic. The held-out questions are for the final measurement.
- The questions and the documents have the same author.

## Run it again

```bash
make measure-search
```

This measures the chosen model on the graphics card and takes about 20 seconds. To compare both models
on both devices again, download the other one first with `ollama pull nomic-embed-text:v1.5`. Then run
this in `backend/`:

```bash
uv run python -m tools.measure_search qwen3-embedding:0.6b nomic-embed-text:v1.5
```

The command uses the development questions, which are 70 by now, and writes to `results/`. The place of every passage
and the first five results for the tables above are in `results/first-20-questions/`. For Qwen3 on the graphics card they
are in `results/before-period-filter/`, because this measurement was repeated after a later change.
