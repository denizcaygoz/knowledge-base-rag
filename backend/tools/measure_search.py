"""Measures how well the search finds the passages that the test questions need.

`uv run python -m tools.measure_search qwen3-embedding:0.6b nomic-embed-text:v1.5` measures both
models on the graphics card and on the processor, or on one of them with `--device gpu`. It uses the
development questions and a temporary copy of the tables, so the real index stays as it is. The
results go to eval/search/results.
"""

import argparse
import json
import re
import time
import tomllib
from datetime import date
from statistics import median

import httpx2 as httpx

from app.access import Role
from app.chunking import Chunk
from app.db import temporary_schema
from app.documents import ROOT
from app.embeddings import Embedder
from app.index import CHUNKING, read_checked_folder, write_index
from app.periods import named_period
from app.search import search
from app.settings import get_settings
from tools.metrics import first_rank, mean_reciprocal_rank, recall_at

RESULTS = ROOT / "eval" / "search" / "results"
DEPTH = 20  # places of the result that are looked at
# Written down a second time on purpose, so that a mistake in app/access.py counts as a leak.
MAY_READ = {"employee": {"all"}, "hr": {"all", "hr"}, "engineer": {"all", "engineering"}}

Contents = list[tuple[dict, list[Chunk]]]


def squeeze(text: str) -> str:
    return re.sub(r"\s+", "", text)


def chunks_with_evidence(contents: Contents, passage: dict) -> set[tuple[str, int]]:
    """The chunks whose words, as they stand on the page, contain a quoted passage."""
    found = {
        (document["id"], chunk.position)
        for document, chunks in contents
        if document["id"] == passage["document"]
        for chunk in chunks
        if chunk.start_page <= passage["page"] <= chunk.end_page
        and squeeze(passage["evidence"]) in squeeze("".join(word.text for word in chunk.words))
    }
    if not found:
        raise LookupError(f"No chunk contains {passage}")
    return found


def wanted_chunks(contents: Contents, question: dict) -> list[set[tuple[str, int]]]:
    """For every source of a question the chunks that contain it or the same information."""
    wanted = [chunks_with_evidence(contents, source) for source in question["sources"]]
    for passage in question.get("also_correct", []):
        for number in passage["replaces"]:
            wanted[number - 1] |= chunks_with_evidence(contents, passage)
    return wanted


def unload(embedder: Embedder) -> None:
    body = {"model": embedder.model, "input": [], "keep_alive": 0}
    embedder.client.post(f"{embedder.url}/api/embed", json=body, timeout=60).raise_for_status()


def seconds(function, *arguments):
    start = time.perf_counter()
    result = function(*arguments)
    return result, time.perf_counter() - start


def measure(embedder: Embedder, conninfo: str, contents: Contents, questions: list[dict]) -> dict:
    # Ollama keeps a loaded model where it is, even if a request asks for the other device.
    unload(embedder)
    embedder.question("Load the model before the clock starts.")
    _, indexing = seconds(write_index, conninfo, contents, embedder.documents, embedder.model)
    loaded = embedder.client.get(f"{embedder.url}/api/ps").json()["models"]
    memory = next(model["size_vram"] for model in loaded if model["name"] == embedder.model)
    if (memory == 0) != embedder.on_cpu:
        raise RuntimeError(f"{embedder.model} did not run on the requested device")
    access = {document["id"]: document["access"] for document, _ in contents}

    details, embedding_times, search_times, searches, leaks = [], [], [], 0, 0
    for question in questions:
        vector, duration = seconds(embedder.question, question["question"])
        embedding_times.append(duration)
        period = named_period(question["question"], get_settings().reference_date)
        for role in Role:
            passages, duration = seconds(search, conninfo, vector, role, DEPTH, period)
            search_times.append(duration)
            searches += 1
            leaks += sum(access[p.document_id] not in MAY_READ[role] for p in passages)
            if role != question["role"]:
                continue
            result = [(passage.document_id, passage.position) for passage in passages]
            details.append(
                {
                    "id": question["id"],
                    "question": question["question"],
                    "role": role,
                    "behaviour": question["behaviour"],
                    "ranks": [first_rank(w, result) for w in wanted_chunks(contents, question)],
                    "first_five": [
                        f"{1 - p.distance:.3f} {p.document_id} {p.section}" for p in passages[:5]
                    ],
                }
            )

    answerable = [detail for detail in details if detail["ranks"]]
    ranks = [rank for detail in answerable for rank in detail["ranks"]]
    best = [min((r for r in detail["ranks"] if r), default=None) for detail in answerable]
    return {
        "questions": len(details),
        "questions_with_sources": len(answerable),
        "needed_passages": len(ranks),
        "recall": {f"at_{k}": round(recall_at(k, ranks), 3) for k in (1, 3, 5, 10)},
        "mrr": round(mean_reciprocal_rank(best), 3),
        "questions_with_all_passages_in_first_five": sum(
            recall_at(5, detail["ranks"]) == 1 for detail in answerable
        ),
        "searches_checked_for_leaks": searches,
        "leaked_passages": leaks,
        "median_ms_to_embed_a_question": round(median(embedding_times) * 1000, 1),
        "median_ms_to_search": round(median(search_times) * 1000, 1),
        "seconds_to_index": round(indexing, 1),
        "video_memory_mb": round(memory / 1e6),
        "details": details,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure the search.")
    parser.add_argument("models", nargs="+")
    parser.add_argument("--split", choices=["development", "held_out"], default="development")
    parser.add_argument("--device", nargs="+", choices=["gpu", "cpu"], default=["gpu", "cpu"])
    arguments = parser.parse_args()

    settings = get_settings()
    text = (ROOT / "eval" / "questions.toml").read_text(encoding="utf-8")
    questions = [q for q in tomllib.loads(text)["questions"] if q["split"] == arguments.split]
    RESULTS.mkdir(parents=True, exist_ok=True)

    with httpx.Client() as client, temporary_schema(settings.database_conninfo) as conninfo:
        contents, _ = read_checked_folder(client, settings)
        for model in arguments.models:
            for device in arguments.device:
                embedder = Embedder(client, settings.ollama_url, model, on_cpu=device == "cpu")
                result = {
                    "date": date.today().isoformat(),
                    "embedding_model": model,
                    "device": device,
                    "chunking": CHUNKING,
                    "split": arguments.split,
                    **measure(embedder, conninfo, contents, questions),
                }
                name = f"{model.replace(':', '-')}-{device}-{arguments.split}.json"
                (RESULTS / name).write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
                summary = {k: v for k, v in result.items() if k != "details"}
                print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
