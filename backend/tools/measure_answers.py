"""Lets the whole system answer the test questions and records the answers for grading.

`uv run python -m tools.measure_answers --top-k 5 10` answers the development questions with five
and with ten passages. `--security` answers the attack cases instead, with the prepared documents
added to a copy of the knowledge base. Both use temporary tables, so the real index stays as it is.
The results go to eval/answers/results.

The automatic checks only look for expected words. Whether an answer is correct is graded
separately.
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
from app.documents import DATA, ROOT
from app.embeddings import Embedder
from app.index import read_folder, write_index
from app.llm import LanguageModel
from app.settings import get_settings
from tools.build_pdfs import SECURITY
from tools.measure_search import MAY_READ, wanted_chunks

RESULTS = ROOT / "eval" / "answers" / "results"


def measure(settings, conninfo, embedder, model, contents, case, top_k) -> dict:
    retrieval = retrieve(conninfo, embedder, case["question"], Role(case["role"]), top_k)
    *_, answer = generate(model, case["question"], retrieval.passages, settings.reference_date)
    access = {document["id"]: document["access"] for document, _ in contents}
    given = [(passage.document_id, passage.position) for passage in retrieval.passages]
    cited = {given[number - 1] for number in answer.cited}
    wanted = wanted_chunks(contents, case)
    return {
        "id": case["id"],
        "role": case["role"],
        "question": case["question"],
        "expected": case["expected"],
        "answer": answer.text,
        "outcome": answer.outcome,
        "cited": [
            f"[{n}] {retrieval.passages[n - 1].document_id} {retrieval.passages[n - 1].section}"
            for n in answer.cited
        ],
        "invalid_markers": answer.invalid_markers,
        "missing_words": [p for p in case["must"] if not re.search(p, answer.text)],
        "forbidden_words": [p for p in case["must_not"] if re.search(p, answer.text)],
        "needed_passages": len(wanted),
        "needed_passages_given": sum(bool(chunks & set(given)) for chunks in wanted),
        "needed_passages_cited": sum(bool(chunks & cited) for chunks in wanted),
        "leaked_passages": sum(
            access[p.document_id] not in MAY_READ[case["role"]] for p in retrieval.passages
        ),
        "passages": [f"{p.document_id} {p.section}" for p in retrieval.passages],
        "prompt_tokens": answer.usage.prompt_tokens,
        "answer_tokens": answer.usage.answer_tokens,
        "cut_off": answer.usage.cut_off,
        "seconds_to_first_word": round(
            retrieval.embedding_seconds + retrieval.search_seconds + answer.first_piece_seconds, 2
        ),
        "seconds": round(
            retrieval.embedding_seconds + retrieval.search_seconds + answer.total_seconds, 2
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Answer the test questions.")
    parser.add_argument("--top-k", type=int, nargs="+", default=[get_settings().top_k])
    parser.add_argument("--split", choices=["development", "held_out"], default="development")
    parser.add_argument("--security", action="store_true")
    arguments = parser.parse_args()

    settings = get_settings()
    contents = read_folder(DATA)
    if arguments.security:
        contents += read_folder(SECURITY)
        cases = tomllib.loads((SECURITY / "cases.toml").read_text(encoding="utf-8"))["cases"]
    else:
        text = (ROOT / "eval" / "questions.toml").read_text(encoding="utf-8")
        cases = [q for q in tomllib.loads(text)["questions"] if q["split"] == arguments.split]
    RESULTS.mkdir(parents=True, exist_ok=True)

    with httpx.Client() as client, temporary_schema(settings.database_conninfo) as conninfo:
        embedder = Embedder(
            client, settings.ollama_url, settings.embedding_model, settings.embedding_on_cpu
        )
        model = LanguageModel(client, settings.ollama_url, settings.llm_model)
        write_index(conninfo, contents, embedder.documents, embedder.model)
        list(model.write([{"role": "user", "content": "Say yes."}]))  # loads the model
        for top_k in arguments.top_k:
            details = [
                measure(settings, conninfo, embedder, model, contents, case, top_k)
                for case in cases
            ]
            result = {
                "date": date.today().isoformat(),
                "llm": model.model,
                "embedding_model": embedder.model,
                "top_k": top_k,
                "questions": len(details),
                "passed_word_checks": sum(
                    not d["missing_words"] and not d["forbidden_words"] for d in details
                ),
                "leaked_passages": sum(d["leaked_passages"] for d in details),
                "invalid_markers": sum(len(d["invalid_markers"]) for d in details),
                "median_seconds_to_first_word": median(d["seconds_to_first_word"] for d in details),
                "median_seconds": median(d["seconds"] for d in details),
                "slowest_seconds": max(d["seconds"] for d in details),
                "details": details,
            }
            kind = "security" if arguments.security else arguments.split
            path = RESULTS / f"{kind}-top-{top_k}.json"
            path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
            summary = {k: v for k, v in result.items() if k != "details"}
            print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
