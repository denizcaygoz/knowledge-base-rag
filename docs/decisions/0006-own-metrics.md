# 0006: Start evaluation with our own metrics

Status: accepted, 2026-12-20

## Context

We need to know whether a change makes the system better. Results must be repeatable, and no data
may leave the computer.

## Decision

Write the metrics in plain Python and run them with one command. Grade answer quality with written criteria and
two separate graders.

| Question | Metric | Computed by |
|---|---|---|
| Did the search find the right passage? | Recall@K, MRR | Code |
| Do citations point to supporting passages? | Citation accuracy | Code against labelled evidence |
| Does the system decline when the answer is missing? | Correct abstention rate | Code |
| Does restricted text reach the wrong role? | Leak count, must be zero | Code |
| Is the answer correct and complete? | Score with written criteria | Two graders, the lower grade counts |
| How fast is it? | Time to first token, total time | Code |

## Alternatives

| Option | For | Against |
|---|---|---|
| RAGAS, DeepEval | Ready-made answer quality metrics | An LLM gives the score, and a small local model may be an unreliable judge |

## Consequences

- We learn how each metric works, and the code-based ones give the same result for the same output.
- Grading takes time and limits how many configurations we can compare.
- We tried the local LLM as a judge on 2026-12-23 and do not use it. It gave full marks to 39 of 40
  answers, including clearly wrong ones. See `eval/answers/README.md`.
- All grades come from two AI graders who worked separately, not from a person.
- Every result file records the date, the models, the settings that were compared, the sample size and the result of
  every single question. The commit shows the version of the documents.
