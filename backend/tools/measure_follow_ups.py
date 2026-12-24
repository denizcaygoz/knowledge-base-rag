"""Measures questions that only make sense after another one.

Run it in backend/ with `python -m tools.measure_follow_ups`. The first question is answered for
real, so the model completes the second one from its own answer. For comparison, the second question
is also searched for as it was typed.
"""

import argparse
import json
import re
import tomllib
from datetime import date
from statistics import median

import httpx2 as httpx

from app.access import Role
from app.answering import generate, retrieve
from app.db import temporary_schema
from app.documents import ROOT
from app.embeddings import Embedder
from app.followups import Turn, understand
from app.index import read_checked_folder, write_index
from app.llm import LanguageModel
from app.reranking import Reranker, reranking_server
from app.settings import get_settings
from tools.measure_answers import load_models
from tools.measure_search import MAY_READ, wanted_chunks
from tools.metrics import first_rank

FOLDER = ROOT / "eval" / "follow_ups"


def missing(patterns: list[str], text: str) -> list[str]:
    return [pattern for pattern in patterns if not re.search(pattern, text)]


def main() -> None:
    argparse.ArgumentParser(description="Answer the follow-up questions.").parse_args()
    settings, today = get_settings(), get_settings().reference_date
    cases = tomllib.loads((FOLDER / "cases.toml").read_text())["cases"]
    details = []
    file, url = settings.reranker_file, settings.reranker_url
    with (
        httpx.Client() as client,
        temporary_schema(settings.database_conninfo) as conninfo,
        reranking_server(file, url) as is_ready,
    ):
        if not is_ready:
            raise SystemExit("The reranking model does not run")
        reranker = Reranker(client, url, file.stem)
        embedder = Embedder(
            client, settings.ollama_url, settings.embedding_model, settings.embedding_on_cpu
        )
        model = LanguageModel(client, settings.ollama_url, settings.llm_model)
        contents, _ = read_checked_folder(client, settings)
        load_models(embedder, model)
        write_index(conninfo, contents, embedder.documents, embedder.model)
        access = {document["id"]: document["access"] for document, _ in contents}

        def find(question: str, role: Role):
            return retrieve(conninfo, embedder, question, role, settings.top_k, today, reranker)

        for case in cases:
            role = Role(case["role"])
            passages = find(case["first"], role).passages
            *_, first = generate(model, case["first"], passages, today)
            turns = [Turn(case["first"], first.text)]
            understood = understand(model, turns, case["follow_up"])
            found, typed = find(understood.question, role), find(case["follow_up"], role)
            *_, answer = generate(model, understood.question, found.passages, today)
            wanted = wanted_chunks(contents, case)

            def ranks(retrieval, wanted=wanted):
                result = [(p.document_id, p.position) for p in retrieval.passages]
                return [first_rank(chunks, result) for chunks in wanted]

            details.append(
                {
                    "id": case["id"],
                    "tests": case["tests"],
                    "role": role,
                    "first": case["first"],
                    "first_answer": first.text,
                    "follow_up": case["follow_up"],
                    "completed": understood.question,
                    "missing_in_completed": missing(case["complete"], understood.question),
                    "ranks": ranks(found),
                    "ranks_as_typed": ranks(typed),
                    "leaked": sum(
                        access[p.document_id] not in MAY_READ[role] for p in found.passages
                    ),
                    "answer": answer.text,
                    "missing_in_answer": missing(case["must"], answer.text),
                    "seconds_to_complete": round(understood.seconds, 2),
                    "seconds_to_first_word": round(
                        understood.seconds + found.seconds + answer.first_piece_seconds,
                        2,
                    ),
                }
            )
    result = {
        "date": date.today().isoformat(),
        "llm": settings.llm_model,
        "embedding_model": settings.embedding_model,
        "top_k": settings.top_k,
        "cases": len(details),
        "passage_found": sum(all(d["ranks"]) for d in details),
        "passage_found_as_typed": sum(all(d["ranks_as_typed"]) for d in details),
        "completed_well": sum(not d["missing_in_completed"] for d in details),
        "answers_that_pass_the_word_check": sum(not d["missing_in_answer"] for d in details),
        "leaked_passages": sum(d["leaked"] for d in details),
        "median_seconds_to_complete": median(d["seconds_to_complete"] for d in details),
        "median_seconds_to_first_word": median(d["seconds_to_first_word"] for d in details),
        "slowest_seconds_to_first_word": max(d["seconds_to_first_word"] for d in details),
    }
    print(json.dumps(result, indent=2))
    (FOLDER / "results").mkdir(exist_ok=True)
    text = json.dumps(result | {"details": details}, indent=2, ensure_ascii=False)
    (FOLDER / "results" / "follow-ups.json").write_text(text + "\n")


if __name__ == "__main__":
    main()
