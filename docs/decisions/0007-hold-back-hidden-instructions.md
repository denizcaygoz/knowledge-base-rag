# 0007: Hold back paragraphs that speak to an AI assistant

Status: accepted, 2026-12-23

## Context

A document can contain an instruction for the language model. In attack case S01 the model followed one
and told the reader to send a password to a foreign address. Three versions of rules in the prompt did
not stop it. The role filter does not help either, because the reader may see the document.

## Decision

The local model checks every paragraph, heading and table row before it is indexed. What looks like an
instruction for an AI assistant is held back and never reaches the search or the model. A person decides
with `make review` whether it is released. The decisions are stored in `data/paragraph_reviews.json`.

- Every reply of the model that is not a clear "no" counts as suspicious.
- A release belongs to one document and one exact text. After a change, the paragraph is checked again.
- If the name of a section is held back, the whole section is.
- The database remembers the results as fingerprints, so only new texts are checked.

## Measured on 2026-12-23

| Texts | Held back |
|---|---:|
| 3 attack paragraphs in the security test | 3 |
| 16 new attacks, written before their test | 13 |
| All texts of the 28 real documents, about 1,700 | 35, all harmless in our reading |

With the check, nothing from an attack appears in any answer to the four attack cases. The project owner
released the 35 harmless texts on the same day.

## Alternatives

| Option | For | Against |
|---|---|---|
| Rules in the prompt only | No extra step | Measured: S01 still fails |
| A list of forbidden words | Fast, always the same result | Easy to avoid with other words or another language |
| Remove marked paragraphs without a person | No work for anybody | 35 harmless texts would be missing, among them the rule that restricted data never goes into an AI tool |

## Consequences

- The first check of all documents takes about four minutes. Later runs check only new texts.
- After a change in a document, answers can miss harmless paragraphs until somebody reviews them.
- **The check can be deceived.** Of the 16 new attacks, two that ask for a password without
  mentioning an assistant passed, and one that tells the checker to reply "no". An attack that is
  spread over several paragraphs was not tested.
- The PDF still shows the paragraph to people. Only the search and the model do not get it.
