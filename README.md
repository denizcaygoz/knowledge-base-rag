# Brackenlane Knowledge Base

A question answering system for internal company documents that runs completely on one computer.
Brackenlane and all of its documents are fictional.

**Status:** in development. The search finds passages in the documents and respects the role of the
user. Written answers and the chat are not built yet. See [project status](docs/PROJECT_STATUS.md),
[architecture](docs/ARCHITECTURE.md) and the [dataset](docs/DATASET.md).

## Run it

You need Docker, [uv](https://docs.astral.sh/uv/), Node.js 22.12 or newer and
[Ollama](https://ollama.com/download).

1. Copy `.env.example` to `.env` and set a database password.
2. Start Ollama with `OLLAMA_NO_CLOUD=1`, so that it can only use local models, and download the
   two models: `ollama pull qwen3.5:4b-q4_K_M` and `ollama pull qwen3-embedding:0.6b`
3. Install the libraries: `make setup`
4. Start the database: `make db`, or `make db DOCKER="sudo docker"` if your account may not use
   Docker directly.
5. Read the documents into the database: `make index`
6. Try the search: `make search Q="How many vacation days do I get?" ROLE=employee`. The other roles
   are `hr` and `engineer`.
7. Run `make backend` and `make frontend` in two terminals, then open <http://127.0.0.1:5173>.

`make test` runs the tests and `make lint` checks the code. `make measure-search` measures the search;
the results are in [eval/search](eval/search/README.md). `make pdfs` builds the documents again after
a change in `data/`; it needs the Pango library, which most Linux desktops already have.

## Licence

[MIT](LICENSE)
