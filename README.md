# Brackenlane Knowledge Base

A question answering system for internal company documents that runs completely on one computer.
Brackenlane and all of its documents are fictional.

**Status:** in development. The system answers questions in the terminal, cites the pages and
respects the role of the user. The chat page is not built yet. In the
[latest measurement](eval/answers/README.md), 15 of 20 answers were correct and complete; the target is 16.
None of the four test attacks had an effect, but the check behind this can be deceived. See [project status](docs/PROJECT_STATUS.md),
[architecture](docs/ARCHITECTURE.md) and the [dataset](docs/DATASET.md).

## Run it

You need Docker, [uv](https://docs.astral.sh/uv/), Node.js 22.12 or newer and
[Ollama](https://ollama.com/download).

1. Copy `.env.example` to `.env` and set a database password.
2. Start Ollama with `OLLAMA_NO_CLOUD=1`, so that it can only use local models, and download the
   two models: `ollama pull qwen3.5:4b-q4_K_M` and `ollama pull qwen3-embedding:0.6b`. With 16 GB of
   memory or less, also set `LLAMA_ARG_CACHE_RAM=0`. Otherwise Ollama may use 8 GB for old prompts.
3. Install the libraries: `make setup`
4. Start the database: `make db`, or `make db DOCKER="sudo docker"` if your account may not use
   Docker directly.
5. Read the documents into the database: `make index`. The first time takes about four minutes, because
   the local model looks for hidden instructions in every paragraph. `make review` shows what it holds back.
6. Ask a question: `make ask Q="How many vacation days do I get?" ROLE=employee`. The other roles are
   `hr` and `engineer`. `make search` shows only the passages that the search finds.
7. Run `make backend` and `make frontend` in two terminals, then open <http://127.0.0.1:5173>.

`make test` runs the tests and `make lint` checks the code. `make measure-search` and
`make measure-answers` measure the system; the results are in [eval/search](eval/search/README.md) and
[eval/answers](eval/answers/README.md). `make pdfs` builds the documents again after
a change in `data/`; it needs the Pango library, which most Linux desktops already have.

## Licence

[MIT](LICENSE)
