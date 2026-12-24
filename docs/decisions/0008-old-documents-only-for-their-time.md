# 0008: Use old documents only for questions about their time

Status: accepted, 2026-12-23

## Context

Three documents are superseded, but stay in the knowledge base, because people also ask about the past.
At first the model received old and current passages together, each marked with its status. The small model
sometimes mixed them. For the hotel limit it gave the right value and then called the old one a
contradiction. Old passages also took places in the search result.

## Decision

The search finds a superseded document only if the question names a time in which this document was valid.
The code reads the time from the question, not the model.

| Question | Old documents that are searched |
|---|---|
| "What is the hotel limit?" or "... in 2026?" | None |
| "... in 2025?" or "... last year?" | Those that were valid at some time in 2025 |
| "... in January 2026?" | Those that were valid in January 2026 |
| "What did the previous policy say?" | All |

The filter is part of the SQL query, next to the role filter. The role filter always applies too, so a
question about the past opens no restricted document. A trace stores the time that was recognised.

Together with this change, the prompt shows the cells of a table row below each other. In one long line, the
model mixed up values and column names.

## Measured on 2026-12-23

20 development questions, 10 passages, three runs each with different batch sizes of the model. The numbers
come from automatic checks, not from grades. The checks of this experiment had three stricter rules than the
published result files, so its counts are lower than the 18 and 19 there.

| Setting | Answers that pass, per run |
|---|---|
| Before | 15, 16, 14 |
| Only without old documents | 16, 15, 16 |
| Only with cells below each other | 15, 16, 16 |
| Both | 17, 17, 17 |

For this experiment, every past year in the question opened all old documents. The final rule compares the
time with the validity. The final version was graded: 15 of 20 answers are correct and complete, as
many as before. The change removed two known mistakes, but the graders found new weak sentences elsewhere,
see `eval/answers/README.md`.

## Alternatives

| Option | For | Against |
|---|---|---|
| Give the model everything with its status | Nothing can be missing | Measured: more mistakes |
| Delete old documents | Simple | Questions about the past have no answer |
| Let the model decide whether a question is about the past | Understands more wordings | One more slow step that can be wrong |

## Consequences

- The rules know years, months with a year, "last year" and wordings like "the previous policy". For "What was
  the limit in January?", without a year, the answer comes from the current policy.
- Until 2026-12-24 the word "old" alone was enough, so "a three weeks old receipt" also opened old documents. A
  review of the code found this after the final measurement. Of the 133 questions in all measurements, the
  correction changes one, see `eval/experiments/README.md`.
- A question that compares old and new without one of these words gets only the current document.
