# 0009: Complete follow-up questions before the search

Status: accepted, 2026-12-24

## Context

People continue a conversation with short questions: "And in Lisbon?" or "Why not?". Such a question does
not name its topic. The search compares the meaning of the question with the documents, so it has nothing
to look for.

## Decision

From the second question of a conversation on, the local model first writes the question in complete form.
It sees the last two questions with the beginning of their answers.

```text
"And in Lisbon?" -> "How long before parental leave do I have to announce it in Lisbon?" -> search -> answer
```

- The search, the time filter of [0008](0008-old-documents-only-for-their-time.md) and the answer all use the
  completed question. The answer model does not see the conversation.
- The page shows the completed question above the answer, and the Inspector shows it too. A
  misunderstanding is visible.
- The first question of a conversation is never changed. The earlier measurements stay valid.
- If the model writes nothing or does not come to an end, the question is searched for as it was typed.
- Only turns that the role may still read are used. Changing the role starts a new conversation, so nothing
  of another role gets in.

## Measured on 2026-12-24

Ten follow-up questions, written before the instruction for the model. The target was 8 of 10.

| Question that is searched for | Needed passage among the first 10 results |
|---|---:|
| As it was typed | 6 of 10 |
| Completed by the model | 9 of 10 |

Completing takes 0.2 seconds. The cases, the answers and the failed case are in `eval/follow_ups/README.md`.

## Alternatives

| Option | For | Against |
|---|---|---|
| Search for the question as it was typed | No extra step | Measured: 6 of 10 |
| Put the last questions in front of the new one | No model needed | Mixes the old topic into a question about a new one |
| Give the whole conversation to the answer model | Knows every detail | The search still finds nothing, and an old answer could be repeated without a source |

## Consequences

- The model can lose a detail. In 3 of the 10 cases the completed question missed one, for example the year.
  The user sees this and can ask again.
- An answer is based only on the passages found for this question, never on an earlier answer.
