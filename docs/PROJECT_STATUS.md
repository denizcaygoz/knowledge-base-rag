# Project Status

Last updated: 2026-12-24

## Where we are

| Item | Status |
|---|---|
| Current phase | Phase 9: README and demo video, planning |
| Phase 1 | Approved on 2026-12-20 |
| Phase 2 | Approved on 2026-12-23 |
| Phase 3 | Approved on 2026-12-23 |
| Phase 4 | Approved on 2026-12-23 |
| Phase 5 | Approved on 2026-12-23 |
| Phase 6 | Approved on 2026-12-23, with two targets missed |
| Phase 7 | Approved on 2026-12-24 |
| Phase 8 | Approved on 2026-12-24 |
| Code | Health check, indexing, search with role filter, filter for old documents, reranking, answers with citations, follow-up questions, API, chat page with PDF viewer and Retrieval Inspector, measurements, tests, CI |
| Documents | 28 PDFs with metadata, 3 separate PDFs for the security test |
| Test questions | 100 questions and 4 security cases, reviewed by the project owner on 2026-12-23 and 2026-12-24 |
| Git | Private repository on GitHub, branch `main` |

## Goal

Build a retrieval-augmented generation (RAG) system that answers employee questions from a set of
internal company PDFs, shows the exact source page, and respects the user's role.

## What sets it apart

1. Every improvement is measured on a verified test set, with failed cases published.
2. Role-based access is enforced during retrieval and tested for leaks.
3. Outdated and conflicting documents are handled explicitly.
4. Citations are validated in code and open the cited PDF page.
5. The system says when the documents do not contain the answer, and we measure how often it
   fails to do so.

## Approved scope

**Included**

- 28 fictional English PDFs
- Local LLM, embeddings and search
- Three roles: Employee, HR, Software Engineer
- Chat, PDF viewer and Retrieval Inspector
- Evaluation test set and measured experiments, with results in the README
- Demo video on GitHub

**Removed**

- Confluence, Jira and data synchronization
- Hosting, domain, tunnel and live public demo
- Separate evaluation dashboard

**Possible later**

- OCR for scanned PDFs
- Live demo
- A second data source

## Roadmap

| Phase | Content | Status |
|---|---|---|
| 0 | Discovery and requirements | Done |
| 1 | Fictional company, PDF list, roles and permissions | Done |
| 2 | Architecture and technology selection | Done |
| 3 | Repository, development environment, local model test | Done |
| 4 | PDF generation and the first 30 test questions | Done |
| 5 | PDF processing, chunking, embeddings, role-filtered search, retrieval measurement | Done |
| 6 | RAG answers, page citations, first end-to-end measurement | Done |
| 7 | Interface: chat, PDF viewer, role switcher, Retrieval Inspector | Done |
| 8 | Experiments: chunk size, hybrid search, reranking | Done |
| 9 | README and demo video | Not started |

The test set has 100 questions: 70 for development and 30 held out. There is no deadline.

## Decision log

| Date | Decision |
|---|---|
| 2026-12-20 | PDFs are the only data source |
| 2026-12-20 | No purchases; the model runs on the user's computer |
| 2026-12-20 | No live demo for now; a demo video on GitHub instead |
| 2026-12-20 | Questions and documents are English only |
| 2026-12-20 | Role-based document access is part of the project |
| 2026-12-20 | No deadline |
| 2026-12-20 | The company is Brackenlane, a software company with an API monitoring product |
| 2026-12-20 | The PDF list and permissions in `docs/DATASET.md` |
| 2026-12-20 | Phase 1 approved |
| 2026-12-20 | Architecture and six technology decisions approved |
| 2026-12-23 | Git repository initialised |
| 2026-12-23 | Phase 2 approved; Phase 3 planning started |
| 2026-12-23 | The code is published under the MIT licence |
| 2026-12-23 | The GitHub repository is private now and becomes public in Phase 9 |
| 2026-12-23 | Phase 3 approved |
| 2026-12-23 | Docker is used through `sudo`; the user account does not join the `docker` group |
| 2026-12-23 | The LLM is Qwen3.5 4B (Q4_K_M) |
| 2026-12-23 | Phase 3 completed and approved; Phase 4 planning started |
| 2026-12-23 | Phase 4 plan approved |
| 2026-12-23 | WeasyPrint produces the PDFs |
| 2026-12-23 | Of the first 30 questions, 20 are for development and 10 are held out |
| 2026-12-23 | The generated PDFs are committed to the repository |
| 2026-12-23 | The list of facts in `data/facts.toml` approved |
| 2026-12-23 | Jinja2 fills the facts into the document texts |
| 2026-12-23 | Phase 4 approved, including the 30 test questions; Phase 5 planning started |
| 2026-12-23 | Phase 5 plan approved |
| 2026-12-23 | One chunk per numbered section, without the record at the start of a document |
| 2026-12-23 | nomic-embed-text v1.5 is the second embedding model to compare, because EmbeddingGemma has no open-source licence |
| 2026-12-23 | The embedding model is Qwen3-Embedding 0.6B, on the graphics card |
| 2026-12-23 | Phase 5 approved; Phase 6 planning started |
| 2026-12-23 | Phase 6 plan approved |
| 2026-12-23 | An answer without a valid citation is shown with a warning |
| 2026-12-23 | The model receives 10 passages, by the rule set before the measurement |
| 2026-12-23 | The local model is not used as a judge, because it gave full marks to wrong answers |
| 2026-12-23 | Paragraphs that speak to an AI assistant are held back until a person releases them |
| 2026-12-23 | The 35 harmless paragraphs that the check held back are released |
| 2026-12-23 | Superseded documents are searched only for questions about their time, and the prompt shows table cells below each other |
| 2026-12-23 | The model keeps 10 passages. The rule for a tie pointed to 5, but 5 gives three wrong answers instead of one |
| 2026-12-23 | Phase 6 approved with 15 of 20 correct answers. No further tuning on the same 20 questions; Phase 7 planning started |
| 2026-12-23 | Phase 7 plan approved: example questions with their expected answer, only the current conversation, no rating buttons, no landing page |
| 2026-12-23 | react-markdown displays the answers. Images and links in answers are never shown |
| 2026-12-24 | Look of the chat page approved |
| 2026-12-24 | The local model completes follow-up questions before the search, see `docs/decisions/0009-complete-follow-up-questions.md` |
| 2026-12-24 | The embedding model runs with a context of 2,048 tokens, so that both models fit on the graphics card |
| 2026-12-24 | Phase 7 approved; Phase 8 planning started |
| 2026-12-24 | Phase 8 plan approved: 70 more questions, then chunk size, hybrid search and reranking, one after the other |
| 2026-12-24 | A method is added only if Recall@5 rises by at least 5 points, Recall@10 does not fall, at least twice as many questions get better as worse, and the number of correct answers does not fall. If two are equal, the simpler one stays |
| 2026-12-24 | Two reranking models are compared: Qwen3-Reranker 0.6B and bge-reranker-v2-m3. They run in the `llama-server` that comes with Ollama |
| 2026-12-24 | The 30 held-out questions are used once, at the end of Phase 8, and the result is published in any case |
| 2026-12-24 | The 70 new test questions approved |
| 2026-12-24 | bge-reranker-v2-m3 orders the passages. The chunks stay as they are, and no keyword search is added |
| 2026-12-24 | Phase 8 approved, the reranking model stays; Phase 9 planning started |

## Technology stack

Approved on 2026-12-20. Reasons and alternatives are in `docs/decisions/`, the design is in
`docs/ARCHITECTURE.md`.

| Area | Choice |
|---|---|
| RAG pipeline | Our own Python code |
| Database and vector search | PostgreSQL with pgvector, in Docker |
| PDF reading | pdfplumber |
| Model runtime | Ollama |
| LLM | Qwen3.5 4B, Q4_K_M |
| Embedding model | Qwen3-Embedding 0.6B |
| Reranking model | bge-reranker-v2-m3, Q8_0, in the `llama-server` of Ollama |
| Backend | FastAPI |
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Evaluation | Our own metrics, run with pytest and a command |

## Open decisions

None at the moment.

## Hardware

Read from the machine on 2026-12-20.

| Component | Value |
|---|---|
| OS | Ubuntu 24.04, dual boot with Windows |
| CPU | AMD Ryzen 5 5600X, 6 cores |
| RAM | 15 GiB |
| GPU | NVIDIA RTX 3070, 8 GB VRAM, about 1.5 GB used by the desktop |
| Free disk on Ubuntu | 33 GB, measured on 2026-12-23 |

## Budget

| Item | Amount | Basis |
|---|---|---|
| Purchases | €0 | Decision |
| Electricity | about €1.50 to €5 per month | Estimate, to be replaced by a measurement |
| Spent so far | €0 | Actual |

The estimate assumes 0.373 €/kWh, 75 W idle and 220 W extra while the model runs.

## Known issues

- In the final measurement with the 30 held-out questions, 21 answers are correct and complete, 6 partly and 3 not. The
  search finds 27 of 28 needed passages among the first five results, so most mistakes come from the small language
  model. The cases are in `eval/experiments/README.md`.
- The gain of the reranking model shows only with the development questions. On the held-out questions the search was
  already as good without it.
- The held-out questions are used up. Another change to the search or the prompt needs new ones for an honest final
  measurement.
- The reranking model runs in an internal program of Ollama. An update of Ollama can break it. The system then
  works without the new order.
- The time of a question is recognised by fixed wordings. "What was the limit in January?", without a year,
  is answered from the current policy, see `docs/decisions/0008-old-documents-only-for-their-time.md`.
- The check for hidden instructions can be deceived. It missed 3 of 16 new attacks, see
  `docs/decisions/0007-hold-back-hidden-instructions.md`.
- The target of Phase 6 was 80% correct and complete answers. It was 75% of 20 questions then. It is 76% of the 70
  development questions and 70% of the held-out ones now.
- Ollama keeps processed prompts in main memory, up to 8 GB by default. During a long measurement the
  computer ran out of memory and stopped the model. `LLAMA_ARG_CACHE_RAM=0` switches this off and is now
  set permanently on the development computer.
- A completed follow-up question can lose a detail. This happened in 3 of 10 cases, and in one of them the
  needed passage was not found, see `eval/follow_ups/README.md`.
- The first question after a pause waits until Ollama has loaded the models. The page starts loading them when
  it opens. A question sent at that same moment got its first word after 3.7 seconds, measured once.
- All tabs of a browser share one role and one conversation. A tab notices a change when it is opened again.
- An independent reading of all documents found contradictions that were not planned. They were
  corrected. Others may remain.
- The database password is set when the database is created. Changing it later in `.env` has no
  effect on the existing database.

## Next step

The plan for Phase 9 waits for approval: the README for readers who do not know the project, a demo video and the
publication of the repository.
