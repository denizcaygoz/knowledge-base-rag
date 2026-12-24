# Measuring Follow-up Questions

Measured on 2026-12-24 with the complete chain, and again on the same day after the reranking model was added. The
numbers are from the second run. The reason for this step is in
[decision 0009](../../docs/decisions/0009-complete-follow-up-questions.md).

## Method

- Ten pairs of questions in `cases.toml`. The second question of each pair only makes sense after the first,
  except F10, which starts a new topic. None of the held-out questions is used, but F05
  needs the same table row as the held-out question Q22.
- The cases were written before the instruction for the model, and the instruction was not changed after
  the measurement.
- The system answers the first question for real. The model then completes the second one from this answer.
- For comparison, the second question is also searched for as it was typed.
- The target, set before the measurement: the needed passage is among the first 10 results for at least 8 of
  the 10 questions, and the first word usually appears within 3 seconds.

## Results

| | Result |
|---|---:|
| Needed passage found, question completed by the model | **9 of 10** |
| Needed passage found, question as it was typed | 6 of 10 |
| Completed question contains every needed detail | 7 of 10 |
| Passages that the role may not read | 0 |
| Time to complete a question, median | 0.2 s |
| Time to the first word, median and slowest | 1.0 s and 1.3 s |

The times are measured with all models already in the video memory. Without the reranking model, the first word took 0.8 s
and 1.1 s, and the number of passages found was the same.

| Case | Follow-up | Completed question | Place of the passage | Place as typed |
|---|---|---|---:|---:|
| F01 | And in Lisbon? | And how long before parental leave do I have to announce it in Lisbon? | 1 | – |
| F02 | What about Enterprise? | What about Enterprise customers? | 4 | 2 |
| F03 | Until when do I have to use them? | Until when do I have to use the unused vacation days? | 1 | 1 |
| F04 | Why not? | Why is using a code by text message to sign in not allowed? | 1 | – |
| F05 | How much can I spend on meals there? | How much can I spend on meals in Paris? | 1 | 1 |
| F06 | How many of them could be carried over to the next year? | How many vacation days could be carried over to the next year? | – | – |
| F07 | And in Lisbon? | What is the salary band for a lead in Engineering in Lisbon? | 1 | – |
| F08 | Who made that decision? | Who made the decision to replace MySQL with PostgreSQL? | 1 | 1 |
| F09 | How much data may be lost there at most? | How much data may be lost at most? | 1 | 1 |
| F10 | When is my standard laptop replaced? | When is my standard laptop replaced? | 1 | 1 |

A dash means that the passage is not among the first 10.

## What goes wrong

- **F06 fails.** The first question was about 2025. The model left out the year, so the search used only the
  policy that is valid today. The answer names the current rule of 5 days first. It mentions the 8 days of the
  old policy only as an exception.
- **F02 and F09 lose a detail**, the severity and the service. The passage is found, and the answer lists all
  severities or services instead of the one that was meant. The right value is in the list.

All ten answers pass the automatic word check, including F06. That check only looks for a value in the text,
so it is not a grade.

## Limits

- Ten cases are few. One case changes the result by 10 percentage points.
- The cases and the instruction have the same author.
- Only pairs were measured, no longer conversations.

## Run it again

```bash
make measure-follow-ups
```

This takes about 50 seconds. All answers are in `results/follow-ups.json`.
