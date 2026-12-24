"""Compares ways to search on the development questions: chunk sizes, keyword search, reranking.

Run it in backend/ with `python -m tools.compare_search chunks`, `... keywords` or `... reranking`.
Every step adds one idea to the winner of the step before. `... final` measures the chosen method on
the held-out questions. That is meant to happen once, after all decisions. The results go to
eval/experiments.
"""

import argparse
import json
import math
import statistics
import time
import tomllib
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from itertools import groupby

import httpx2 as httpx
import psycopg

from app.access import ALLOWED_ACCESS, Role
from app.chunking import Chunk, text_to_embed
from app.db import temporary_schema
from app.documents import DATA, ROOT
from app.embeddings import Embedder
from app.index import read_checked_folder, write_index
from app.pdf import Block, read_pdf
from app.periods import Period, named_period
from app.reranking import CANDIDATES, Reranker, reranking_server
from app.search import Passage, search
from app.settings import get_settings
from tools.measure_search import MAY_READ, Contents, squeeze
from tools.metrics import first_rank, mean_reciprocal_rank, recall_at

RESULTS = ROOT / "eval" / "experiments" / "results"
DEPTH = 50  # places per list that are merged
RRF_K = 60  # the usual value; a larger one makes the first places less important
PART_WORDS = 60
WINDOW_WORDS, WINDOW_OVERLAP = 120, 30

RERANKERS = {  # file next to the one in the settings, and passages that are scored at once
    "bge-reranker-v2-m3": ("bge-reranker-v2-m3-Q8_0.gguf", 8),
    "Qwen3-Reranker-0.6B": ("qwen3-reranker-0.6b-q8_0.gguf", 4),
}
RERANKER_URL = "http://127.0.0.1:8098"  # not the one of the backend, which may be running

Key = tuple[str, int]
Ranking = Callable[[str, Role], list[Key]]


# ------------------------------------------------------------------------------------- chunk sizes


def length(text: str) -> int:
    return len(text.split())


def split_sections(chunks: list[Chunk], blocks: list[Block]) -> tuple[list[Chunk], dict[int, int]]:
    """Cuts every section into parts of about PART_WORDS words, at the end of a paragraph or row.
    Also returns the position of the section that every part comes from."""
    sections: list[list[Block]] = []
    for block in blocks:
        if block.kind == "section":
            sections.append([])
        elif sections:
            sections[-1].append(block)
    parts, parents = [], {}
    for chunk in chunks:
        groups: list[list[Block]] = [[]]
        for block in sections[chunk.position - 1]:
            size = sum(length(b.text) for b in groups[-1])
            if size and size + length(block.text) > PART_WORDS:
                groups.append([])
            groups[-1].append(block)
        for group in groups:
            words = [word for block in group for word in block.words]
            text = "\n".join(block.text for block in group)
            parts.append(Chunk(len(parts) + 1, chunk.section, text, words))
            parents[len(parts)] = chunk.position
    return parts, parents


def fixed_windows(blocks: list[Block]) -> list[Chunk]:
    """Windows of the same length that ignore the sections. Neighbours share some words."""
    start = next(i for i, block in enumerate(blocks) if block.kind == "section")
    tokens = [
        (token, block, number)
        for block in blocks[start:]
        for number, token in enumerate(block.text.split())
    ]
    chunks = []
    for first in range(0, max(len(tokens) - WINDOW_OVERLAP, 1), WINDOW_WORDS - WINDOW_OVERLAP):
        window = tokens[first : first + WINDOW_WORDS]
        words = []
        for _, group in groupby(window, key=lambda item: id(item[1])):
            items = list(group)
            block = items[0][1]
            # The text of a table row repeats the column names, so it has more words than the page.
            share = len(block.words) / length(block.text)
            words += block.words[
                math.floor(items[0][2] * share) : math.ceil((items[-1][2] + 1) * share)
            ]
        text = " ".join(token for token, _, _ in window)
        chunks.append(Chunk(len(chunks) + 1, "", text, words))
    return chunks


# ----------------------------------------------------------------------------------- keyword search


def lexemes(conninfo: str, texts: list[str]) -> list[Counter]:
    """The word stems of every text and how often they appear, as PostgreSQL sees them."""
    with psycopg.connect(conninfo) as connection:
        rows = connection.execute(
            """
            SELECT n, lexeme, cardinality(positions)
            FROM unnest(%s::text[]) WITH ORDINALITY AS t(text, n),
                unnest(to_tsvector('english', text))
            """,
            [texts],
        ).fetchall()
    counts = [Counter() for _ in texts]
    for number, lexeme, count in rows:
        counts[number - 1][lexeme] = count
    return counts


def bm25(query: Counter, documents: list[Counter], k1: float = 1.2, b: float = 0.75) -> list[float]:
    """Rare words count more, repeated words count less and less, long texts are not preferred."""
    average = statistics.mean(d.total() for d in documents)
    scores = [0.0] * len(documents)
    for word in query:
        containing = sum(word in d for d in documents)
        rarity = math.log(1 + (len(documents) - containing + 0.5) / (containing + 0.5))
        for number, document in enumerate(documents):
            if count := document[word]:
                size = k1 * (1 - b + b * document.total() / average)
                scores[number] += rarity * count * (k1 + 1) / (count + size)
    return scores


def postgres_ranking(conninfo: str, question: str, role: Role, period: Period | None) -> list[Key]:
    """The keyword search that PostgreSQL brings along. One common word is enough for a match."""
    start, end = period or (None, None)
    with psycopg.connect(conninfo) as connection:
        return connection.execute(
            """
            WITH query AS (
                SELECT replace(plainto_tsquery('english', %(question)s)::text, '&', '|')::tsquery
                    AS words
            )
            SELECT c.document_id, c.position
            FROM query, chunks c
            JOIN documents d ON d.id = c.document_id
            CROSS JOIN LATERAL to_tsvector(
                'english', d.title || ' ' || c.section || ' ' || c.content
            ) AS text
            WHERE text @@ words
                AND d.access = ANY(%(allowed_access)s)
                AND (
                    d.status = 'active'
                    OR (d.effective_from <= %(end)s::date AND d.effective_to >= %(start)s::date)
                )
            ORDER BY ts_rank(text, words, 1) DESC, c.document_id, c.position
            """,
            {
                "question": question,
                "allowed_access": ALLOWED_ACCESS[role],
                "start": start,
                "end": end,
            },
        ).fetchall()


def merge(*rankings: list[Key]) -> list[Key]:
    """Reciprocal Rank Fusion: only the places count, because the scores are not comparable."""
    scores: dict[Key, float] = defaultdict(float)
    for ranking in rankings:
        for place, key in enumerate(ranking[:DEPTH], 1):
            scores[key] += 1 / (RRF_K + place)
    return sorted(scores, key=lambda key: (-scores[key], key))


# --------------------------------------------------------------------------------------- reranking


@contextmanager
def reranker(file_name: str, at_once: int) -> Iterator[Reranker]:
    file = get_settings().reranker_file.with_name(file_name)
    with (
        httpx.Client() as client,
        reranking_server(file, RERANKER_URL, at_once) as is_ready,
    ):
        if not is_ready:
            raise SystemExit(f"{file} does not run. See eval/experiments/README.md for the source.")
        yield Reranker(client, RERANKER_URL, file.stem)


# --------------------------------------------------------------------------------------- measuring


@dataclass(frozen=True)
class Found:
    """One result: which text the model would receive, in which order."""

    key: Key
    text: str


Find = Callable[[str, Role], list[Found]]


def evidence_ranks(contents: Contents, question: dict, found: list[Found]) -> list[int | None]:
    """The place of every needed passage. A quote that is cut in two is not found at all."""
    chunks = {(d["id"], c.position): c for d, cs in contents for c in cs}

    def holds(key: Key, passage: dict) -> bool:
        chunk = chunks[key]
        return (
            key[0] == passage["document"]
            and chunk.start_page <= passage["page"] <= chunk.end_page
            and squeeze(passage["evidence"]) in squeeze("".join(w.text for w in chunk.words))
        )

    ranks = []
    for number, source in enumerate(question["sources"], 1):
        same = [p for p in question.get("also_correct", []) if number in p["replaces"]]
        wanted = {f.key for f in found if any(holds(f.key, p) for p in [source, *same])}
        ranks.append(first_rank(wanted, [f.key for f in found]))
    return ranks


def within(words: int, ranks: list[int | None], found: list[Found]) -> int:
    """How many needed passages are among the first results that together have so many words."""
    total, last = 0, 0
    for place, item in enumerate(found, 1):
        total += length(item.text)
        if total > words and place > 1:
            break
        last = place
    return sum(rank is not None and rank <= last for rank in ranks)


def summarise(name: str, details: list[dict], baseline: list[dict] | None) -> dict:
    ranks = [rank for d in details for rank in d["ranks"]]
    best = [min((r for r in d["ranks"] if r), default=None) for d in details if d["ranks"]]
    summary = {
        "name": name,
        "needed_passages": len(ranks),
        **{f"found_at_{k}": round(recall_at(k, ranks) * len(ranks)) for k in (1, 3, 5, 10)},
        "recall_at_5": round(recall_at(5, ranks), 3),
        "recall_at_10": round(recall_at(10, ranks), 3),
        "found_in_400_words": sum(d["found_in_400_words"] for d in details),
        "found_in_800_words": sum(d["found_in_800_words"] for d in details),
        "mrr": round(mean_reciprocal_rank(best), 3),
        "words_in_first_five": round(statistics.mean(d["words_in_first_five"] for d in details)),
        "leaked_passages": sum(d["leaked"] for d in details),
        "median_ms": round(statistics.median(d["ms"] for d in details), 1),
    }
    by_wording = defaultdict(list)
    for d in details:
        by_wording[d["wording"]] += d["ranks"]
    summary["recall_at_5_by_wording"] = {
        k: f"{round(recall_at(5, v) * len(v))} of {len(v)}" for k, v in sorted(by_wording.items())
    }
    if baseline:
        for field in ("found_at_5", "found_at_10", "found_in_400_words"):

            def value(d, field=field):
                if field.startswith("found_in"):
                    return d[field]
                return sum(r is not None and r <= int(field[9:]) for r in d["ranks"])

            pairs = [(d["id"], value(d) - value(b)) for d, b in zip(details, baseline, strict=True)]
            summary[f"better_{field}"] = [i for i, change in pairs if change > 0]
            summary[f"worse_{field}"] = [i for i, change in pairs if change < 0]
    return summary


def passes_rule(summary: dict, baseline: dict) -> bool:
    """The rule for the search, fixed before the first experiment. The answers are checked later."""
    better, worse = len(summary["better_found_at_5"]), len(summary["worse_found_at_5"])
    needed = summary["needed_passages"]
    return (
        summary["found_at_5"] - baseline["found_at_5"] >= 0.05 * needed
        and summary["found_at_10"] >= baseline["found_at_10"]
        and better >= 2 * worse
    )


def measure(name, contents, questions, find, baseline=None) -> tuple[dict, list[dict]]:
    """`find(question, role)` returns the results in order."""
    access = {document["id"]: document["access"] for document, _ in contents}
    details = []
    for question in questions:
        leaked = 0
        for role in Role:
            start = time.perf_counter()
            found = find(question["question"], role)
            duration = time.perf_counter() - start
            leaked += sum(access[f.key[0]] not in MAY_READ[role] for f in found)
            if role == question["role"]:
                own, ms = found, duration * 1000
        ranks = evidence_ranks(contents, question, own)
        details.append(
            {
                "id": question["id"],
                "wording": question["wording"],
                "ranks": ranks,
                "found_in_400_words": within(400, ranks, own),
                "found_in_800_words": within(800, ranks, own),
                "words_in_first_five": sum(length(f.text) for f in own[:5]),
                "leaked": leaked,
                "ms": round(ms, 1),
            }
        )
    summary = summarise(name, details, baseline)
    print(json.dumps(summary), flush=True)
    return summary, details


def as_found(passages: list[Passage]) -> list[Found]:
    return [Found((p.document_id, p.position), p.content) for p in passages]


class Lab:
    """Everything that the steps share."""

    def __init__(self, conninfo: str, embedder: Embedder, contents: Contents):
        self.conninfo, self.embedder, self.contents = conninfo, embedder, contents
        self.today = get_settings().reference_date
        self.vectors: dict[str, list[float]] = {}
        self.indexed: Contents | None = None

    def index(self, contents: Contents) -> None:
        write_index(self.conninfo, contents, self.embedder.documents, self.embedder.model)
        self.indexed = contents

    def by_meaning(self, question: str, role: Role, depth: int = DEPTH) -> list[Passage]:
        if question not in self.vectors:
            self.vectors[question] = self.embedder.question(question)
        period = named_period(question, self.today)
        return search(self.conninfo, self.vectors[question], role, depth, period)


def compare(lab: Lab, questions: list[dict], variants: dict[str, tuple[Contents, Find]]) -> dict:
    """Measures every variant and compares it with the first one."""
    results: dict[str, dict] = {}
    first = None
    for name, (contents, find) in variants.items():
        details = first["details"] if first else None
        summary, own = measure(name, contents, questions, find, details)
        results[name] = summary | {"details": own}
        if first:
            results[name]["passes_rule"] = passes_rule(summary, first)
            print(f"{name}: passes the rule: {results[name]['passes_rule']}", flush=True)
        first = first or results[name]
    return results


def chunk_step(lab: Lab, questions: list[dict]) -> dict:
    blocks = {
        document["id"]: read_pdf(DATA / "pdfs" / document["file_name"])
        for document, _ in lab.contents
    }
    small, parents = [], {}
    for document, chunks in lab.contents:
        parts, parent = split_sections(chunks, blocks[document["id"]])
        small.append((document, parts))
        parents |= {(document["id"], k): (document["id"], v) for k, v in parent.items()}
    windows = [(document, fixed_windows(blocks[document["id"]])) for document, _ in lab.contents]
    sections = {(d["id"], c.position): c.content for d, cs in lab.contents for c in cs}

    def by_index(contents: Contents, depth: int = DEPTH) -> Callable[[str, Role], list[Passage]]:
        def find(question: str, role: Role) -> list[Passage]:
            if lab.indexed is not contents:
                lab.index(contents)
            return lab.by_meaning(question, role, depth)

        return find

    def small_to_big(question: str, role: Role) -> list[Found]:
        passages = by_index(small, 4 * DEPTH)(question, role)
        keys = dict.fromkeys(parents[(p.document_id, p.position)] for p in passages)
        return [Found(key, sections[key]) for key in list(keys)[:DEPTH]]

    results = compare(
        lab,
        questions,
        {
            "section": (lab.contents, lambda q, r: as_found(by_index(lab.contents)(q, r))),
            "parts": (small, lambda q, r: as_found(by_index(small)(q, r))),
            "parts, whole section": (lab.contents, small_to_big),
            "windows": (windows, lambda q, r: as_found(by_index(windows)(q, r))),
        },
    )
    for name, contents in (("section", lab.contents), ("parts", small), ("windows", windows)):
        counts = [length(c.content) for _, cs in contents for c in cs]
        results[name] |= {"chunks": len(counts), "median_words": statistics.median(counts)}
    return results


def keyword_step(lab: Lab, questions: list[dict]) -> dict:
    lab.index(lab.contents)
    texts = {
        (d["id"], c.position): text_to_embed(d["title"], c) for d, cs in lab.contents for c in cs
    }
    contents = {(d["id"], c.position): c.content for d, cs in lab.contents for c in cs}
    counted = dict(zip(texts, lexemes(lab.conninfo, list(texts.values())), strict=True))

    def meaning(question: str, role: Role) -> list[Key]:
        return [(p.document_id, p.position) for p in lab.by_meaning(question, role)]

    def postgres(question: str, role: Role) -> list[Key]:
        period = named_period(question, lab.today)
        return postgres_ranking(lab.conninfo, question, role, period)

    def bm25_ranking(question: str, role: Role) -> list[Key]:
        # Only passages that the role may read take part, also in the statistics of the words.
        everything = lab.by_meaning(question, role, 10_000)
        visible = sorted((p.document_id, p.position) for p in everything)
        [query] = lexemes(lab.conninfo, [question])
        scores = dict(zip(visible, bm25(query, [counted[k] for k in visible]), strict=True))
        return sorted((k for k in visible if scores[k] > 0), key=lambda k: (-scores[k], k))

    def found(*rankings: Ranking) -> Find:
        def find(question: str, role: Role) -> list[Found]:
            lists = [ranking(question, role) for ranking in rankings]
            keys = merge(*lists) if len(lists) > 1 else lists[0][:DEPTH]
            return [Found(key, contents[key]) for key in keys]

        return find

    return compare(
        lab,
        questions,
        {
            "meaning": (lab.contents, found(meaning)),
            "keywords, PostgreSQL": (lab.contents, found(postgres)),
            "keywords, BM25": (lab.contents, found(bm25_ranking)),
            "meaning + PostgreSQL": (lab.contents, found(meaning, postgres)),
            "meaning + BM25": (lab.contents, found(meaning, bm25_ranking)),
        },
    )


def reranking_step(
    lab: Lab, questions: list[dict], names: tuple[str, ...] = tuple(RERANKERS)
) -> dict:
    lab.index(lab.contents)

    def meaning(question: str, role: Role) -> list[Found]:
        return as_found(lab.by_meaning(question, role))

    def reranked(model: Reranker) -> Find:
        def find(question: str, role: Role) -> list[Found]:
            passages = lab.by_meaning(question, role)
            best = model.order(question, passages[:CANDIDATES])
            return as_found(best + passages[CANDIDATES:])

        return find

    results = compare(lab, questions, {"meaning": (lab.contents, meaning)})
    for name in names:
        file_name, at_once = RERANKERS[name]
        with reranker(file_name, at_once) as model:
            model.scores("Ready?", ["Yes."])
            both = compare(
                lab,
                questions,
                {"meaning": (lab.contents, meaning), name: (lab.contents, reranked(model))},
            )
        results[name] = both[name]
    return results


def final_step(lab: Lab, questions: list[dict]) -> dict:
    return reranking_step(lab, questions, ("bge-reranker-v2-m3",))


STEPS = {
    "chunks": chunk_step,
    "keywords": keyword_step,
    "reranking": reranking_step,
    "final": final_step,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare ways to search.")
    parser.add_argument("step", choices=STEPS)
    step = parser.parse_args().step
    settings = get_settings()
    text = (ROOT / "eval" / "questions.toml").read_text(encoding="utf-8")
    split = "held_out" if step == "final" else "development"
    questions = [q for q in tomllib.loads(text)["questions"] if q["split"] == split]
    with httpx.Client() as client, temporary_schema(settings.database_conninfo) as conninfo:
        embedder = Embedder(client, settings.ollama_url, settings.embedding_model)
        contents, _ = read_checked_folder(client, settings)
        # The language model has no part in this. Without it there is room for the reranking models.
        body = {"model": settings.llm_model, "keep_alive": 0}
        client.post(f"{settings.ollama_url}/api/generate", json=body, timeout=60)
        results = STEPS[step](Lab(conninfo, embedder, contents), questions)
    head = {
        "date": date.today().isoformat(),
        "split": split,
        "questions": len(questions),
        "embedding_model": settings.embedding_model,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / f"{step}.json"
    path.write_text(json.dumps(head | {"variants": results}, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
