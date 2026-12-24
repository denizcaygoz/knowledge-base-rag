# Experiments with the Search

Measured on 2026-12-24.

## Question

Does the search find more of the needed passages with other chunk sizes, with an additional keyword search or
with a reranking model? And do the answers get better?

## Method

- 28 documents and the 70 development questions from `eval/questions.toml`. 61 of the questions need passages, 74
  in total. For the other 9 questions the documents contain no answer, or the role may not read it.
- One idea after the other. Every step starts from the winner of the step before.
- Every question was searched with all three roles, to look for restricted text.
- The questions were reviewed before the first experiment, and the rule below was fixed before it.

**The rule for adopting a method:** Recall@5 rises by at least 5 points and Recall@10 does not fall. At least twice as
many questions get better as worse. The number of correct answers does not fall. If two methods are equal, the
simpler one stays.

**Recall@K** is the share of the 74 passages among the first K results. **Better** and **worse** count the questions
that have more or fewer of their passages among the first five results than before.

## 1. Chunk size

| Chunks | Number, median length | First 5 | First 10 | Better / worse | Rule |
|---|---|---:|---:|---:|---|
| **One per section** (as before) | 295, 66 words | 64 (86%) | 69 (93%) | | |
| Parts of about 60 words | 561, 45 words | 61 (82%) | 65 (88%) | 1 / 4 | No |
| Search the parts, return the whole section | | 66 (89%) | 71 (96%) | 3 / 1 | No |
| Windows of 120 words, 30 shared | 285, 120 words | 65 (88%) | 72 (97%) | 4 / 3 | No |

Nothing reaches the 5 points, so one chunk per section stays.

Small parts look different if every method may return the same amount of text instead of the same number of
chunks. In the first 400 words, parts contain 63 of the 74 passages and sections 59. In the first 800 words it is
71 against 67. The rule does not count this, but it shows that a comparison by place is unfair to small
chunks.

## 2. Keyword search

| Search | First 5 | First 10 | Better / worse | Rule |
|---|---:|---:|---:|---|
| **By meaning** (as before) | 64 (86%) | 69 (93%) | | |
| Keywords, ranking of PostgreSQL | 51 (69%) | 60 (81%) | 3 / 15 | No |
| Keywords, BM25 | 54 (73%) | 63 (85%) | 4 / 13 | No |
| Meaning + PostgreSQL | 61 (82%) | 69 (93%) | 4 / 6 | No |
| Meaning + BM25 | 63 (85%) | 67 (91%) | 5 / 6 | No |

The two result lists are merged with Reciprocal Rank Fusion: every list gives a passage points for its place, and
the sum decides. BM25 is a ranking formula in which rare words count more. PostgreSQL does not have it, so our
measuring tool computes it.

| How the question is worded | Passages | By meaning | Keywords, BM25 | Meaning + BM25 |
|---|---:|---:|---:|---:|
| In everyday words, not those of the documents | 36 | 31 | 23 | 29 |
| In the usual words | 27 | 25 | 23 | 25 |
| With a code, a name or an abbreviation | 11 | 8 | 8 | 9 |

Keywords fail where people do not know the words of the documents. The advantage with names and codes is one
passage, which is too little to count.

## 3. Reranking

The search returns 30 passages, and the model puts them into a new order.

| Order | First 5 | First 10 | MRR | Better / worse | Time per question | Rule |
|---|---:|---:|---:|---:|---:|---|
| **By meaning** (as before) | 64 (86%) | 69 (93%) | 0.78 | | 0.02 s | |
| **bge-reranker-v2-m3** | 71 (96%) | 72 (97%) | 0.89 | 8 / 1 | 0.21 s | **Yes** |
| Qwen3-Reranker 0.6B | 68 (92%) | 71 (96%) | 0.84 | 7 / 3 | 0.45 s | Yes |

bge-reranker-v2-m3 finds more, is faster and needs less video memory, so it goes on to the answers.

No search with any method or role returned a passage that the role may not read.

## 4. The answers

The same 70 questions, answered by the complete system with 10 passages. Two AI graders worked separately. They got the
answers of both settings in mixed order and did not know which setting an answer came from. The lower grade
counts.

| | Without reranking | With bge-reranker-v2-m3 |
|---|---:|---:|
| Correct and complete | 51 (73%) | 53 (76%) |
| Partly correct | 15 | 12 |
| Wrong | 4 | 5 |
| Correct for the first / second grader | 54 / 51 | 55 / 54 |
| Questions without an answer that are declined | 9 of 9 | 8 of 9 |
| Citations that support their sentence, first / second grader | 92% / 93% | 89% / 90% |
| Needed passages that reached the model | 69 of 74 | 72 of 74 |
| Restricted passages that reached the model | 0 | 0 |
| First word, median | 0.5 s | 0.7 s |

The number of correct answers does not fall, so the rule is met and **the reranking model is now part of the
system**. The gain is much smaller than in the search: 9 answers got better and 7 got worse. Three of the
nine (Q39, Q62, Q66) are questions whose passage had not reached the model before. The seven worse answers
lost no passage. The model read the right text in another order and with other neighbours, and made a
new mistake. Two examples:

- Q37, three weeks off in summer: the answer now speaks of three days and names 2 weeks of notice instead of 6.
- Q20, gym membership: the documents do not mention it. The answer now says that the company does not pay for it,
  and takes this from a rule about bonus programmes.

All decisions are now made. The measurement on the 30 held-out questions follows.

## What we learned

- The step that reads question and passage together helps most. The search alone usually finds the right passage
  somewhere among the first 30, but not always in front.
- A better search is not automatically a better answer. The small language model is now the weaker part: 16 of the
  17 answers that are not completely right had every passage they needed.
- Keyword search is often recommended as an addition. With these documents and questions it does more harm than good.
- Looking for expected words is a poor measure for answers. This automatic check fell from 65 to 62 of 70, while
  both graders counted more correct answers.

## Limits

- 74 passages and 70 questions are few. A difference of two correct answers can be chance.
- The documents and the questions have the same author. Real documents are longer and less orderly, and there another
  chunk size or keywords could win.
- Both graders are AI models, not people.
- Only the settings above were tested. BM25, the merging and the number of 30 candidates use common values and
  were not tuned.

## Run it again

```bash
make reranker
make compare-search STEP=chunks
make compare-search STEP=keywords
make compare-search STEP=reranking
```

Each step takes between 40 seconds and two minutes. The last one also needs `qwen3-reranker-0.6b-q8_0.gguf` from
[ggml-org](https://huggingface.co/ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF) in `~/.local/share/rerankers/`. The place of
every passage is in `results/`, the answers and the grades are in `eval/answers/results/`.
