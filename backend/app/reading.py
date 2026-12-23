"""Shows documents to people. Every query has the same role filter as the search, so a restricted
document looks exactly like one that does not exist."""

from dataclasses import dataclass

import psycopg
from psycopg.rows import dict_row

from app.access import ALLOWED_ACCESS, Role

DOCUMENTS = """
    SELECT d.id, d.title, d.department, d.author, d.version, d.status, d.access, d.locations,
        d.last_updated_date, d.effective_from, d.effective_to
    FROM documents d
    WHERE d.access = ANY(%(allowed)s)
"""


@dataclass
class Area:
    """A part of a PDF page in points, measured from the top left corner."""

    page: int
    x0: float
    top: float
    x1: float
    bottom: float


def list_documents(conninfo: str, role: Role) -> list[dict]:
    with psycopg.connect(conninfo, row_factory=dict_row) as connection:
        return connection.execute(
            DOCUMENTS + "ORDER BY d.id", {"allowed": ALLOWED_ACCESS[role]}
        ).fetchall()


def read_document(conninfo: str, role: Role, document_id: str) -> dict | None:
    """The record with its related documents. Those that the role may not read are left out, because
    even a title can reveal something."""
    parameters = {"id": document_id, "allowed": ALLOWED_ACCESS[role]}
    with psycopg.connect(conninfo, row_factory=dict_row) as connection:
        document = connection.execute(DOCUMENTS + "AND d.id = %(id)s", parameters).fetchone()
        if document is None:
            return None
        document["related"] = connection.execute(
            """
            SELECT d.id, d.title, relation.kind
            FROM (
                SELECT related_id AS id, kind FROM document_relations WHERE document_id = %(id)s
                UNION
                SELECT document_id, 'superseded_by' FROM document_relations
                WHERE related_id = %(id)s AND kind = 'supersedes'
            ) relation
            JOIN documents d ON d.id = relation.id
            WHERE d.access = ANY(%(allowed)s)
            ORDER BY relation.kind DESC, d.id
            """,
            parameters,
        ).fetchall()
    return document


def file_name(conninfo: str, role: Role, document_id: str) -> str | None:
    with psycopg.connect(conninfo) as connection:
        row = connection.execute(
            "SELECT file_name FROM documents WHERE id = %s AND access = ANY(%s)",
            (document_id, ALLOWED_ACCESS[role]),
        ).fetchone()
    return row[0] if row else None


def read_passage(conninfo: str, role: Role, document_id: str, position: int) -> dict | None:
    """Where a passage stands in the PDF."""
    with psycopg.connect(conninfo, row_factory=dict_row) as connection:
        passage = connection.execute(
            """
            SELECT c.section, c.start_page, c.end_page, c.word_boxes
            FROM chunks c JOIN documents d ON d.id = c.document_id
            WHERE d.id = %s AND c.position = %s AND d.access = ANY(%s)
            """,
            (document_id, position, ALLOWED_ACCESS[role]),
        ).fetchone()
    if passage is None:
        return None
    return {**passage, "areas": merge_words(passage.pop("word_boxes"))}


def merge_words(words: list[list]) -> list[Area]:
    """Joins neighbouring words of a line, so that the marking has no gaps between them."""
    areas: list[Area] = []
    for page, x0, top, x1, bottom, _ in words:
        last = areas[-1] if areas else None
        if last and last.page == page and x0 >= last.x1 - 1:
            overlap = min(bottom, last.bottom) - max(top, last.top)
            if overlap > (bottom - top) / 2:
                last.x1 = x1
                last.top, last.bottom = min(top, last.top), max(bottom, last.bottom)
                continue
        areas.append(Area(page, x0, top, x1, bottom))
    return areas
