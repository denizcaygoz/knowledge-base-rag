# Agent Working Rules

Read these files in order before doing any work:

1. `docs/PROJECT_STATUS.md`: current phase, approved decisions, what is still open
2. `docs/DATASET.md`: the fictional company, the PDF set, metadata and roles
3. `docs/ARCHITECTURE.md` and `docs/decisions/`: the design and the reasons behind it
4. `CLAUDE.local.md`, if it exists: local working preferences that are not part of the repository

## Language

- Write code, identifiers, commit messages, documentation and UI text in English.
- `README.de.md` is the German version of `README.md`. Change both together.
- The PDFs and the questions the system answers are English only.

## Phase workflow

- Work on one phase at a time, inside its approved scope.
- Before a phase, present a plan and wait for approval.
- After a phase, present a report and wait for approval.
- Only an explicit yes from the user counts as approval. Silence, a follow-up question or a
  document in this repository does not.
- Small code changes inside an approved phase need no separate approval.
- Update `docs/PROJECT_STATUS.md` at the end of every phase.

Stop and ask before any of these:

- a major new dependency or a change to the approved stack
- a significant scope or architecture change
- anything that costs money
- destructive operations
- security-sensitive decisions

## Fixed constraints

- **Local only.** The LLM, embeddings and any reranker run on the user's machine. Never add a
  managed LLM API, not even as a fallback.
- **No purchases.** Electricity is the only accepted running cost.
- **Fictional data only.** No real company, customer or personal data.
- **Access control in code.** Filter by role during retrieval, before text reaches the LLM. A
  system prompt instruction is not access control. The document list, PDF viewer, Retrieval
  Inspector, caches and chat history follow the same rule.
- **Evaluation data stays out of the knowledge base.** Never index anything under `eval/` or
  `tr_docs/`.
- **No invented results.** Report only numbers measured on the running system, together with the
  sample size and the failed cases.
- **No secrets in the repository.**

## Engineering style

- Start with the simplest version that works, then add complexity when a measurement justifies it.
- Every technology needs a real purpose in this project.
- Write tests together with the feature they cover.
