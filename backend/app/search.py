"""Finds the chunks that are closest to a question, among the documents that a role may read.

Try it with `python -m app.search "How many vacation days do I get?" --role employee`.
"""

import argparse
import json
from dataclasses import dataclass
from datetime import date

import httpx2 as httpx
import psycopg
from psycopg.rows import class_row

from app.access import ALLOWED_ACCESS, Role
from app.embeddings import Embedder
from app.periods import Period, named_period
from app.settings import Settings, get_settings

TOP_K = 5


@dataclass(frozen=True)
class Passage:
    document_id: str
    title: str
    version: str
    status: str
    effective_from: date
    effective_to: date | None
    position: int
    section: str
    start_page: int
    end_page: int
    content: str
    distance: float
    found_at: int | None = None  # place in the search, if a reranking model ordered the result

    @property
    def pages(self) -> str:
        if self.start_page == self.end_page:
            return f"page {self.start_page}"
        return f"pages {self.start_page}-{self.end_page}"


def search(
    conninfo: str,
    question: list[float],
    role: Role,
    top_k: int = TOP_K,
    period: Period | None = None,
) -> list[Passage]:
    """`question` is the vector of the question. The role filter is part of the query, so text that
    the role may not read never leaves the database.

    Superseded documents are found only if they were valid in the given period. Otherwise the model
    mixes old and current rules.
    """
    start, end = period or (None, None)
    with psycopg.connect(conninfo, row_factory=class_row(Passage)) as connection:
        return connection.execute(
            """
            SELECT d.id AS document_id, d.title, d.version, d.status, d.effective_from,
                d.effective_to, c.position, c.section, c.start_page, c.end_page, c.content,
                c.embedding <=> %(question)s::vector AS distance
            FROM chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE d.access = ANY(%(allowed_access)s)
                AND (
                    d.status = 'active'
                    OR (d.effective_from <= %(end)s::date AND d.effective_to >= %(start)s::date)
                )
            ORDER BY distance, d.id, c.position
            LIMIT %(top_k)s
            """,
            {
                "question": json.dumps(question),
                "allowed_access": ALLOWED_ACCESS[role],
                "start": start,
                "end": end,
                "top_k": top_k,
            },
        ).fetchall()


def indexed_model(conninfo: str) -> str:
    """The model behind the vectors in the database. A question must be embedded with the same one,
    because vectors of different models cannot be compared."""
    with psycopg.connect(conninfo) as connection:
        row = connection.execute(
            "SELECT embedding_model FROM index_runs ORDER BY id DESC LIMIT 1"
        ).fetchone()
    if row is None:
        raise LookupError("The database has no index yet. Run `make index` first.")
    return row[0]


def embedder_for_index(client: httpx.Client, settings: Settings) -> Embedder:
    model = indexed_model(settings.database_conninfo)
    return Embedder(client, settings.ollama_url, model, settings.embedding_on_cpu)


def main() -> None:
    parser = argparse.ArgumentParser(description="Search the documents.")
    parser.add_argument("question")
    parser.add_argument("--role", type=Role, choices=list(Role), default=Role.EMPLOYEE)
    parser.add_argument("--top-k", type=int, default=TOP_K)
    arguments = parser.parse_args()

    settings = get_settings()
    conninfo = settings.database_conninfo
    with httpx.Client() as client:
        vector = embedder_for_index(client, settings).question(arguments.question)

    period = named_period(arguments.question, settings.reference_date)
    passages = search(conninfo, vector, arguments.role, arguments.top_k, period)
    for number, passage in enumerate(passages, 1):
        print(
            f"\n[{number}] similarity {1 - passage.distance:.2f} | {passage.title} "
            f"({passage.document_id}, {passage.status}) | {passage.section} | {passage.pages}"
        )
        print(passage.content)


if __name__ == "__main__":
    main()
