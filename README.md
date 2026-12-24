# Brackenlane Knowledge Base

[![Auf Deutsch lesen](docs/images/button-deutsch.svg)](README.de.md)

Ask internal company documents a question and get an answer with the exact page it comes from. Everything runs on one
computer: the language model, the search and the database. No text leaves it.

Brackenlane is a fictional software company with 180 employees. Its 28 PDFs were written for this project: policies,
deployment guides, an incident report, salary bands.

![An engineer asks whether a rollback needs approval. The cited section is marked in the PDF.](docs/images/answer-with-source.png)

## What it does

- **Shows its source.** Every citation is checked in code and opens the PDF page with the passage marked.
- **Respects the role.** Employee, HR and Software Engineer may read different documents. The filter is part of the SQL
  query, so restricted text never reaches the language model.
- **Knows old from new.** A replaced policy is used only for questions about its time.
- **Says when it finds nothing** instead of guessing.
- **Understands follow-up questions** such as "What did we change after that?".
- **Explains itself.** The Inspector shows every passage the model received, its place in the search and all times.

![The Inspector shows how a follow-up question was understood and which passages the model received.](docs/images/how-an-answer-was-found.png)

## How it works

```mermaid
flowchart LR
    Q[Question and role] --> F[Complete a follow-up]
    F --> S[Search in PostgreSQL<br>with role and time filter]
    S -->|30 passages| R[Reranking model<br>orders them]
    R -->|best 10| L[Local language model]
    L --> C[Check the citations]
    C --> A[Answer with PDF pages]
```

This is retrieval-augmented generation (RAG), written without a framework in about 2,000 lines of Python. The details
are in [the architecture](docs/ARCHITECTURE.md), the reasons in [ten decision records](docs/decisions/).

## Results

The final measurement used 30 questions that were kept aside during the whole development and used once. 24 of them need
28 passages, the other 6 have no answer that the role may read.

| | Result | Why |
|---|---:|---|
| Needed passage among the first five | 27 of 28 | One question was mistaken for one about the past |
| Correct and complete answers | 21 of 30 | 6 are partly right and 3 wrong. In 8 of these 9 cases the model had the right text |
| "Not found" when there is no answer | 6 of 6 | The model may only use the passages it gets |
| Citations that support their sentence | 54 of 61 | The page is always real, but sometimes says less than the sentence |
| Restricted passages that reached the model | 0 | The database filters them, not the prompt |
| Time to the first word, median | 0.8 s | All models fit on the graphics card together |

Two AI models graded the answers separately, and the lower grade counts. No person graded them. All questions, answers,
grades and failed cases are in [eval/experiments](eval/experiments/README.md).

## How it was built

Every step began with a problem, and not every idea worked.

| Step | Problem | What was done | What came out |
|---|---|---|---|
| Documents | Separately written texts easily contradict each other | All numbers come from one file, and tests look for them in the finished PDFs | An independent reading still found contradictions, which were corrected |
| Language model | A 9B model does not fit into 8 GB and once needed 6 seconds for the first word | [Three models compared](eval/llm_selection/README.md) | The 4B model fits completely and got the best grades, by a small margin |
| Search | Only 19 of 24 needed passages among the first five, one short of the target | [Two embedding models compared](eval/search/README.md), equal on this point | Kept one passage per section and tested more ideas later, with more questions |
| Answers | The model mixed old and current policies | [Old documents are searched only for questions about their time](docs/decisions/0008-old-documents-only-for-their-time.md) | The mix-ups are gone, but still 15 of 20 answers correct. Target: 16 |
| Repeatability | The same question gave different answers | Ollama changed its batch size with the free memory, so the size is now fixed | Two runs with 20 identical answers |
| Security | An instruction inside a PDF made the model tell the reader to send a password | Rules in the prompt failed, so [suspicious paragraphs are held back before indexing](docs/decisions/0007-hold-back-hidden-instructions.md) | None of 4 attacks has an effect, but 3 of 16 new ones pass the check |
| Follow-ups | "And in Lisbon?" means nothing to a search | [The model completes the question first](docs/decisions/0009-complete-follow-up-questions.md) | Passage found for 9 of 10 instead of 6 of 10 |
| Better search | 10 of 74 needed passages were not among the first five | [Chunk sizes, keyword search and reranking compared](eval/experiments/README.md) by a rule fixed before | Only reranking passed: 71 instead of 64 passages, 53 instead of 51 of 70 answers |
| Final check | Does the gain hold for new questions? | The 30 questions kept aside | **No.** The search was already at 27 of 28 without reranking, so there was nothing to gain |

## What still goes wrong, and why

- **About a quarter of the answers have a flaw**: 26 of 100 in both question sets together. For 24 of them the model had
  every passage it needed. The weak part is the small language model: it adds a wrong detail or misreads a table. Asked whether
  €72,000 is inside a band of €53,000 to €64,000, it said yes and then explained that it is not. A larger model does not
  fit into 8 GB.
- **The use of reranking is not proven.** It helped only with the questions used for the development. It stays because
  it costs 0.2 seconds, but a fair test needs new and harder questions.
- **Hidden instructions can get through.** A language model does the check, and there is no sharp line between a rule for
  employees and an instruction for an AI.
- **The time of a question is read by fixed rules.** "What was the limit in January?", without a year, gets the current
  policy. Asking the model would be slower and can fail too.
- **A completed follow-up can lose a detail**, in 3 of 10 cases. The small model shortens the question too much.
- **There is no login.** You choose a role, because this is a local demo. The server stores the role, so a
  question cannot claim another one. A real system would take it from the company login.

More in the [project status](docs/PROJECT_STATUS.md).

## Run it

Tested on Ubuntu 24.04 with an NVIDIA RTX 3070 (8 GB) and 16 GB of memory. The three models need about 4.8 GB of video
memory and 4.6 GB of disk space.

You need Docker, [uv](https://docs.astral.sh/uv/), Node.js 22.12 or newer and [Ollama](https://ollama.com/download).

1. Copy `.env.example` to `.env` and set a database password of your choice.
2. Start Ollama with `OLLAMA_NO_CLOUD=1`, so that it can only use local models. With 16 GB of memory or less, also set
   `LLAMA_ARG_CACHE_RAM=0`, otherwise it may use 8 GB for old prompts.
3. Download the models:

   ```bash
   ollama pull qwen3.5:4b-q4_K_M
   ollama pull qwen3-embedding:0.6b
   make reranker
   ```

4. Install the libraries, start the database and index the documents. Indexing takes two to four minutes the first time,
   because the model checks every paragraph for hidden instructions. Add `DOCKER="sudo docker"` to `make db` if your
   account may not use Docker directly.

   ```bash
   make setup
   make db
   make index
   ```

5. Run `make backend` and `make frontend` in two terminals and open <http://127.0.0.1:5173>.

After an update of the code, run `make schema` once. It adds new columns to the database.

| Command | What it does |
|---|---|
| `make ask Q="How many vacation days do I get?" ROLE=hr` | Asks in the terminal. Roles: `employee`, `hr`, `engineer` |
| `make test`, `make lint` | Tests and code checks, also run by GitHub Actions |
| `make measure-search`, `make measure-answers`, `make measure-follow-ups`, `make compare-search` | Repeat the measurements |
| `make review` | Shows the paragraphs that were held back |

## Built with

Python and FastAPI, PostgreSQL with pgvector, React and TypeScript, Ollama. The models are Qwen3.5 4B, Qwen3-Embedding
0.6B and bge-reranker-v2-m3, all under the Apache 2.0 licence. There were no purchases and no paid services.

The code is under the [MIT licence](LICENSE). The [dataset](docs/DATASET.md) is fictional, and its policies are not legal
advice.
