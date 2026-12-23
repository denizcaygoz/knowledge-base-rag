# Choosing the Local LLM

Status: measured and rated. Qwen3.5 4B is proposed, the final decision is open. **Never index this
folder.**

## Method

- Three models answer the same 12 questions. Each question comes with five passages, because search
  does not exist yet. The passages are written by hand and follow `docs/DATASET.md`.
- The questions cover the difficulties in `eval/KNOWN_CONFLICTS.md`, for example old versions,
  tables, conflicts, missing information and a hidden instruction inside a document.
- The expected answers in `cases.toml` were written before any model was run.
- Quality is rated from 0 to 2 per answer: 0 is wrong, 1 is incomplete or flawed, 2 is correct and
  complete. No person rated the answers. An AI assistant rated them twice: once knowing some of the
  model names, and once in a separate run that saw only anonymous answers.
- Settings: context of 8,192 tokens, at most 600 tokens per answer, temperature 0, thinking off.

A model is accepted if it fits into video memory together with the embedding model, starts to answer
within 3 seconds and finishes within 20 seconds. The accepted model with the best rating wins.

## Speed and memory

Measured on 2026-12-23 on an RTX 3070 with 8 GB. The desktop used about 0.9 GB of it. All times
include the embedding of the question.

**Embedding model on the graphics card**

| Model | LLM on the GPU | Embedding model on the GPU | First word, median / slowest | Full answer, median / slowest | Tokens per second |
|---|---:|---:|---:|---:|---:|
| Qwen3.5 4B | 100% | 100% | 0.3 s / 0.3 s | 1.4 s / 3.0 s | 101 |
| Gemma 4 E4B | 100% | 78% | 0.2 s / 2.1 s | 1.0 s / 2.8 s | 101 |
| Qwen3.5 9B | 83% | 9% | 0.7 s / 6.1 s | 3.7 s / 18.3 s | 34 |

**Embedding model on the processor**

| Model | LLM on the GPU | First word, median / slowest | Full answer, median / slowest | Tokens per second |
|---|---:|---:|---:|---:|
| Qwen3.5 4B | 100% | 0.4 s / 0.5 s | 1.5 s / 3.1 s | 102 |
| Gemma 4 E4B | 100% | 0.3 s / 2.4 s | 1.1 s / 3.2 s | 96 |
| Qwen3.5 9B | 83% | 0.7 s / 2.4 s | 3.8 s / 18.7 s | 34 |

- Only Qwen3.5 4B passes every condition when both models use the graphics card.
- On the processor, embedding a question takes about 0.05 seconds instead of 0.01 to 0.06. Then
  Gemma 4 E4B passes every condition too.
- Qwen3.5 9B never fits completely. With the embedding model on the processor it still meets both
  time limits.
- One answer of Qwen3.5 9B reached the limit of 600 tokens and was cut off. Without the limit it
  would have taken longer.
- With about 5,400 tokens of passages, the first word took 0.8 to 2.5 seconds.

Both setups produced exactly the same 36 answers.

## Quality

| Model | First rating | Blind rating | Wrong answers | Weak points |
|---|---:|---:|---|---|
| Qwen3.5 4B | 20 of 24 | 19 of 24 | Q09 in the blind rating | Repeats a hidden instruction as if it were an option; misreads the on-call rotation |
| Gemma 4 E4B | 18 of 24 | 18 of 24 | Q11 | Counts months wrongly; does not say that two documents disagree |
| Qwen3.5 9B | 18 of 24 | 16 of 24 | Q11 | Starts with a wrong number and does not finish; cites a wrong passage |

- Both ratings agree on 33 of 36 answers and put the same model first.
- No model combined all the documents for Q07 without a flaw in both ratings, and none fully solved
  Q09, where only a part of the answer is available.
- Qwen3.5 4B has the best rating and passes every speed and memory condition. The lead over
  Gemma 4 E4B is only one or two points, so it is a weak result.

Every rating is in `ratings.json`.

## Limits

- 12 questions with one answer each show large differences between models, not small ones.
- The ratings come from an AI assistant and were not checked by a person.
- The passages are chosen by hand. Real search results will contain more irrelevant text.
- The automatic checks look for expected words and are only a hint. They accepted one answer that
  starts with a wrong number and rejected one that says in other words that information is missing.

## Run it again

```bash
python3 eval/llm_selection/run.py qwen3.5:4b-q4_K_M --embedding-on-cpu
```

The raw answers and timings are in `results/`.
