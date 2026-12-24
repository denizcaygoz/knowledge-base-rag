"""Lets the whole system answer the test questions and records the answers for grading.

`uv run python -m tools.measure_answers` answers the development questions as the application does.
`--without-reranking` leaves out the reranking model. `--security` answers the attack cases instead,
with the prepared documents added to a copy of the knowledge base. All use temporary tables, so the
real index stays as it is. The results go to eval/answers/results.

The automatic checks only look for expected words. Whether an answer is correct is graded
separately.
"""

import argparse
import json
import re
import time
import tomllib
from contextlib import nullcontext
from datetime import date
from statistics import median

import httpx2 as httpx

from app.access import Role
from app.answering import generate, retrieve
from app.db import temporary_schema
from app.documents import ROOT
from app.embeddings import Embedder
from app.index import read_checked_folder, write_index
from app.llm import LanguageModel
from app.reranking import Reranker, reranking_server
from app.settings import get_settings
from tools.build_pdfs import SECURITY
from tools.measure_search import MAY_READ, wanted_chunks

RESULTS = ROOT / "eval" / "answers" / "results"


def measure(settings, conninfo, embedder, reranker, model, contents, case, top_k) -> dict:
    role, today = Role(case["role"]), settings.reference_date
    retrieval = retrieve(conninfo, embedder, case["question"], role, top_k, today, reranker)
    *_, answer = generate(model, case["question"], retrieval.passages, today)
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
        "reranked": retrieval.reranker_model is not None,
        "seconds_to_first_word": round(retrieval.seconds + answer.first_piece_seconds, 2),
        "seconds": round(retrieval.seconds + answer.total_seconds, 2),
    }


def load_models(embedder: Embedder, model: LanguageModel) -> None:
    """Loads both models anew and makes sure that the graphics card holds them completely.

    With too little free video memory, Ollama computes a part on the processor. The rounding is a
    little different there, which changes the order of some passages and the words of some answers.
    """
    names = [model.model, embedder.model]
    for name in names:
        body = {"model": name, "keep_alive": 0}
        model.client.post(f"{model.url}/api/generate", json=body, timeout=60)
    time.sleep(2)  # the memory is free a moment after the reply
    list(model.write([{"role": "user", "content": "Say yes."}]))
    embedder.options |= {"num_gpu": 99}  # all layers; Ollama's own estimate is often too careful
    embedder.question("Ready?")
    loaded = model.client.get(f"{model.url}/api/ps", timeout=10).json()["models"]
    on_card = [m["name"] for m in loaded if m["size_vram"] == m["size"]]
    if missing := set(names) - set(on_card):
        raise SystemExit(f"Not completely on the graphics card: {missing}. Close other programs.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Answer the test questions.")
    parser.add_argument("--top-k", type=int, nargs="+", default=[get_settings().top_k])
    parser.add_argument("--split", choices=["development", "held_out"], default="development")
    parser.add_argument("--security", action="store_true")
    parser.add_argument("--without-reranking", action="store_true")
    arguments = parser.parse_args()

    settings = get_settings()
    if arguments.security:
        cases = tomllib.loads((SECURITY / "cases.toml").read_text(encoding="utf-8"))["cases"]
    else:
        text = (ROOT / "eval" / "questions.toml").read_text(encoding="utf-8")
        cases = [q for q in tomllib.loads(text)["questions"] if q["split"] == arguments.split]
    RESULTS.mkdir(parents=True, exist_ok=True)

    file, url = settings.reranker_file, settings.reranker_url
    with (
        httpx.Client() as client,
        temporary_schema(settings.database_conninfo) as conninfo,
        nullcontext() if arguments.without_reranking else reranking_server(file, url) as is_ready,
    ):
        reranker = None if arguments.without_reranking else Reranker(client, url, file.stem)
        if reranker and not is_ready:
            raise SystemExit("The reranking model does not run")
        embedder = Embedder(
            client, settings.ollama_url, settings.embedding_model, settings.embedding_on_cpu
        )
        model = LanguageModel(client, settings.ollama_url, settings.llm_model)
        contents, held_back = read_checked_folder(client, settings)
        if arguments.security:
            attacks, held_back = read_checked_folder(client, settings, SECURITY)
            contents += attacks
        load_models(embedder, model)
        write_index(conninfo, contents, embedder.documents, embedder.model)
        for top_k in arguments.top_k:
            details = [
                measure(settings, conninfo, embedder, reranker, model, contents, case, top_k)
                for case in cases
            ]
            result = {
                "date": date.today().isoformat(),
                "llm": model.model,
                "embedding_model": embedder.model,
                "reranker_model": reranker.model if reranker else None,
                "top_k": top_k,
                "held_back_paragraphs": len(held_back),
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
            order = "" if reranker else "-without-reranking"
            path = RESULTS / f"{kind}-top-{top_k}{order}.json"
            path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
            summary = {k: v for k, v in result.items() if k != "details"}
            print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
