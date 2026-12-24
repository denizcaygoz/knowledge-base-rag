# Project Status

Last updated: 2026-12-24

## Where we are

| Item | Status |
|---|---|
| Current phase | None. All phases are done, and the repository is published |
| Code | Indexing, search with role and time filter, reranking, answers with checked citations, follow-up questions, API, chat page with PDF viewer and Retrieval Inspector, measurements, tests, CI |
| Documents | 28 PDFs with metadata, 3 separate PDFs for the security test |
| Test questions | 100 questions and 4 security cases, reviewed by the project owner on 2026-12-23 and 2026-12-24 |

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
| 9 | README, demo video, publication | Done |

The test set has 100 questions: 70 for development and 30 held out.

## Decision log

| Date | Decision |
|---|---|
| 2026-12-20 | PDFs are the only data source |
| 2026-12-20 | No purchases; the model runs on the user's computer |
| 2026-12-20 | No live demo for now; a demo video on GitHub instead |
| 2026-12-20 | Questions and documents are English only |
| 2026-12-20 | Role-based document access is part of the project |
| 2026-12-20 | The company is Brackenlane, a software company with an API monitoring product |
| 2026-12-20 | The PDF list and permissions in `docs/DATASET.md` |
| 2026-12-20 | Architecture and six technology decisions approved |
| 2026-12-23 | The code is published under the MIT licence |
| 2026-12-23 | The LLM is Qwen3.5 4B (Q4_K_M) |
| 2026-12-23 | WeasyPrint produces the PDFs |
| 2026-12-23 | Of the first 30 questions, 20 are for development and 10 are held out |
| 2026-12-23 | The generated PDFs are committed to the repository |
| 2026-12-23 | Jinja2 fills the facts into the document texts |
| 2026-12-23 | One chunk per numbered section, without the record at the start of a document |
| 2026-12-23 | nomic-embed-text v1.5 is the second embedding model to compare, because EmbeddingGemma has no open-source licence |
| 2026-12-23 | The embedding model is Qwen3-Embedding 0.6B, on the graphics card |
| 2026-12-23 | An answer without a valid citation is shown with a warning |
| 2026-12-23 | The model receives 10 passages, by the rule set before the measurement |
| 2026-12-23 | The local model is not used as a judge, because it gave full marks to wrong answers |
| 2026-12-23 | Paragraphs that speak to an AI assistant are held back until a person releases them |
| 2026-12-23 | The 35 harmless paragraphs that the check held back are released |
| 2026-12-23 | Superseded documents are searched only for questions about their time, and the prompt shows table cells below each other |
| 2026-12-23 | The model keeps 10 passages. The rule for a tie pointed to 5, but 5 gives three wrong answers instead of one |
| 2026-12-23 | 15 of 20 correct answers are accepted, one below the target. No further tuning on the same 20 questions |
| 2026-12-23 | The interface has example questions with their expected answer, only the current conversation, no rating buttons, no landing page |
| 2026-12-23 | react-markdown displays the answers. Images and links in answers are never shown |
| 2026-12-24 | The local model completes follow-up questions before the search, see `docs/decisions/0009-complete-follow-up-questions.md` |
| 2026-12-24 | The embedding model runs with a context of 2,048 tokens, so that both models fit on the graphics card |
| 2026-12-24 | 70 more test questions, then chunk size, hybrid search and reranking, one after the other |
| 2026-12-24 | A method is added only if Recall@5 rises by at least 5 points, Recall@10 does not fall, at least twice as many questions get better as worse, and the number of correct answers does not fall. If two are equal, the simpler one stays |
| 2026-12-24 | Two reranking models are compared: Qwen3-Reranker 0.6B and bge-reranker-v2-m3. They run in the `llama-server` that comes with Ollama |
| 2026-12-24 | The 30 held-out questions are used once, at the end of Phase 8, and the result is published in any case |
| 2026-12-24 | bge-reranker-v2-m3 orders the passages. The chunks stay as they are, and no keyword search is added |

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

## Hardware

Everything was developed and measured on one computer.

| Component | Value |
|---|---|
| OS | Ubuntu 24.04 |
| CPU | AMD Ryzen 5 5600X, 6 cores |
| RAM | 16 GB |
| GPU | NVIDIA RTX 3070, 8 GB of video memory |

Nothing was bought for the project, and it uses no paid service.

## Known issues

**Answers**

- In the final measurement with the 30 held-out questions, 21 answers are correct and complete, 6 partly and 3 not. The
  target was 80%. With the 70 development questions it is 53. The search found almost every needed passage, so most
  mistakes come from the small language model, see `eval/experiments/README.md`.
- The target of 90% citations that support their sentence is missed by a small margin: 89% and 90% from the two graders.
- The held-out questions are used up. Another change to the search or the prompt needs new ones for an honest final
  measurement.
- The model can be wrong about facts that the documents take for granted. Asked about working from Spain or Italy, it
  said that these countries are outside the European Union.
- A completed follow-up question can lose a detail. This happened in 3 of 10 cases, and in one of them the needed
  passage was not found, see `eval/follow_ups/README.md`.
- The time of a question is recognised by fixed wordings. "What was the limit in January?", without a year, is answered
  from the current policy, see `docs/decisions/0008-old-documents-only-for-their-time.md`.
- An independent reading of all documents found contradictions that were not planned. They were corrected. Others may
  remain.

**Security**

- The check for hidden instructions can be deceived. It missed 3 of 16 new attacks, see
  `docs/decisions/0007-hold-back-hidden-instructions.md`.
- There is no login. Everyone who can open the page can choose every role.
- Conversations are never deleted, and the cookie of an earlier role stays valid. A real system needs a time limit for
  both.
- The role filter stands in every query that reads documents, and tests check every one of them. Row-level security in
  PostgreSQL would be a second barrier.

**Operation**

- The reranking model runs in an internal program of Ollama. An update of Ollama can break it. The system then works
  without the new order.
- The backend opens a new database connection for every query and does not limit the number of parallel questions. This
  is enough for one person at one computer.
- Ollama keeps processed prompts in main memory, up to 8 GB by default. During a long measurement the computer ran out
  of memory and stopped the model. `LLAMA_ARG_CACHE_RAM=0` switches this off.
- The first question after a pause waits until Ollama has loaded the models. The page starts loading them when it opens.
  A question sent at that same moment got its first word after 3.7 seconds, measured once.
- All tabs of a browser share one role and one conversation. A tab notices a new conversation when it is opened again.
- The database password is set when the database is created. Changing it later in `.env` has no effect on the existing
  database.

## Next step

The repository is published. Ideas for later are listed under "Possible later".
