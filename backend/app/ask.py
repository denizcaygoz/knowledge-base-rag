"""Asks one question in the terminal.

Try it with `python -m app.ask "How many vacation days do I get?" --role employee`.
"""

import argparse

import httpx2 as httpx

from app.access import Role
from app.answering import Outcome, generate, retrieve
from app.llm import LanguageModel
from app.reranking import Reranker, reranking_server
from app.search import embedder_for_index
from app.settings import get_settings


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="Ask a question about the documents.")
    parser.add_argument("question")
    parser.add_argument("--role", type=Role, choices=list(Role), default=Role.EMPLOYEE)
    parser.add_argument("--top-k", type=int, default=settings.top_k)
    arguments = parser.parse_args()

    file, url = settings.reranker_file, settings.reranker_url
    with httpx.Client() as client, reranking_server(file, url):
        embedder = embedder_for_index(client, settings)
        retrieval = retrieve(
            settings.database_conninfo,
            embedder,
            arguments.question,
            arguments.role,
            arguments.top_k,
            settings.reference_date,
            Reranker(client, url, file.stem),
        )
        model = LanguageModel(client, settings.ollama_url, settings.llm_model)
        *_, answer = generate(
            model, arguments.question, retrieval.passages, settings.reference_date
        )

    print(f"\n{answer.text}\n")
    for number in answer.cited:
        passage = retrieval.passages[number - 1]
        print(
            f"[{number}] {passage.title} ({passage.document_id}, {passage.status}), "
            f"{passage.section}, {passage.pages}"
        )
    if answer.outcome == Outcome.UNVERIFIED:
        print("Warning: the source of this answer could not be verified.")
    print(
        f"\n{len(retrieval.passages)} passages, {answer.usage.prompt_tokens} tokens read, "
        f"first word after {answer.first_piece_seconds:.1f} s, done after "
        f"{answer.total_seconds:.1f} s"
    )


if __name__ == "__main__":
    main()
