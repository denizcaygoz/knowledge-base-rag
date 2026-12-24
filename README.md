# Brackenlane Knowledge Base

A question answering system for internal company documents that runs completely on one computer.
Brackenlane and all of its documents are fictional.

**Status:** in development. The chat page answers questions, opens the cited PDF page with the passage marked,
shows how an answer was found and respects the role of the user. In the
[final measurement](eval/experiments/README.md) with 30 questions that were not used during the development, the search
found 27 of 28 needed passages, and 21 of 30 answers were correct and complete. None of the four test attacks had an
effect, but the check behind this can be deceived. See
[project status](docs/PROJECT_STATUS.md), [architecture](docs/ARCHITECTURE.md) and the [dataset](docs/DATASET.md).

## Run it

You need Docker, [uv](https://docs.astral.sh/uv/), Node.js 22.12 or newer and
[Ollama](https://ollama.com/download).

1. Copy `.env.example` to `.env` and set a database password.
2. Start Ollama with `OLLAMA_NO_CLOUD=1`, so that it can only use local models, and download the
   two models: `ollama pull qwen3.5:4b-q4_K_M` and `ollama pull qwen3-embedding:0.6b`. With 16 GB of
   memory or less, also set `LLAMA_ARG_CACHE_RAM=0`. Otherwise Ollama may use 8 GB for old prompts.
   `make reranker` downloads a third model (636 MB) that orders the passages. Without it the system still answers.
3. Install the libraries: `make setup`
4. Start the database: `make db`, or `make db DOCKER="sudo docker"` if your account may not use
   Docker directly.
5. Read the documents into the database: `make index`. The first time takes about four minutes, because
   the local model looks for hidden instructions in every paragraph. `make review` shows what it holds back.
6. Ask a question: `make ask Q="How many vacation days do I get?" ROLE=employee`. The other roles are
   `hr` and `engineer`. `make search` shows only the passages that the search finds.
7. Run `make backend` and `make frontend` in two terminals, then open <http://127.0.0.1:5173>.

After an update of the code, run `make schema` once. It adds new columns to the database.

`make test` runs the tests and `make lint` checks the code. `make measure-search`,
`make measure-answers`, `make measure-follow-ups` and `make compare-search` measure the system; the results are in
[eval/search](eval/search/README.md), [eval/answers](eval/answers/README.md),
[eval/follow_ups](eval/follow_ups/README.md) and [eval/experiments](eval/experiments/README.md). `make pdfs` builds the documents again after
a change in `data/`; it needs the Pango library, which most Linux desktops already have.

## Licence

[MIT](LICENSE)
