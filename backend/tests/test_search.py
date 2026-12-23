"""Checks the index and the role filter. A failure here can mean that restricted text leaks."""

import hashlib
import math
from dataclasses import fields
from datetime import date

import psycopg
import pytest

from app.access import Role
from app.chunking import Chunk
from app.documents import DATA, load_documents
from app.index import read_folder, write_index
from app.pdf import Word
from app.search import Passage, indexed_model, search

pytestmark = pytest.mark.database

DOCUMENTS = load_documents()
# Written down a second time on purpose, so that a mistake in app/access.py is noticed.
MAY_READ = {
    Role.EMPLOYEE: {"all"},
    Role.HR: {"all", "hr"},
    Role.ENGINEER: {"all", "engineering"},
}
QUESTION = [1.0, 0.0]


def small_document(document_id, access):
    return {
        **DOCUMENTS["HR-001"],
        "id": document_id,
        "file_name": f"{document_id}.pdf",
        "access": access,
        "related_documents": [],
    }


def small_chunk(text):
    return Chunk(0, "1. Rules", text, [Word(1, 0, 0, 1, 1, text)])


def write_small_index(database):
    """The restricted documents fit the question best, the open one fits it worst."""
    vectors = {"salaries": [1.0, 0.0], "servers": [1.0, 0.1], "lunch": [0.0, 1.0]}
    contents = [
        (small_document("PAY", "hr"), [small_chunk("salaries")]),
        (small_document("OPS", "engineering"), [small_chunk("servers")]),
        (small_document("EAT", "all"), [small_chunk("lunch")]),
    ]
    write_index(database, contents, lambda _: list(vectors.values()), "test-model")


def fake_embedding(texts):
    """Vectors without meaning, but different for every text and the same in every run."""
    return [[byte - 127.5 for byte in hashlib.sha256(text.encode()).digest()] for text in texts]


@pytest.mark.parametrize(
    ("role", "expected"),
    [
        (Role.EMPLOYEE, ["EAT"]),
        (Role.HR, ["PAY", "EAT"]),
        (Role.ENGINEER, ["OPS", "EAT"]),
    ],
)
def test_restricted_text_stays_hidden_even_if_it_fits_best(database, role, expected):
    write_small_index(database)

    assert [passage.document_id for passage in search(database, QUESTION, role)] == expected


def test_restricted_text_does_not_use_up_places_in_the_result(database):
    write_small_index(database)

    assert [p.document_id for p in search(database, QUESTION, Role.EMPLOYEE, top_k=1)] == ["EAT"]


def write_old_and_new_rules(database, old_access="all"):
    old = {
        **small_document("OLD", old_access),
        "status": "superseded",
        "effective_from": date(2024, 3, 1),
        "effective_to": date(2026, 1, 31),
    }
    contents = [
        (old, [small_chunk("100 euros")]),
        (small_document("NEW", "all"), [small_chunk("120 euros")]),
    ]
    write_index(database, contents, lambda _: [[1.0, 0.0], [1.0, 0.1]], "test-model")


@pytest.mark.parametrize(
    ("period", "expected"),
    [
        (None, ["NEW"]),
        ((date(2025, 1, 1), date(2025, 12, 31)), ["OLD", "NEW"]),
        ((date(2026, 1, 1), date(2026, 1, 31)), ["OLD", "NEW"]),
        ((date(2026, 2, 1), date(2026, 2, 28)), ["NEW"]),
        ((date(2023, 1, 1), date(2023, 12, 31)), ["NEW"]),
        ((date.min, date(2026, 6, 30)), ["OLD", "NEW"]),
    ],
)
def test_old_rules_are_found_only_for_the_time_in_which_they_were_valid(database, period, expected):
    write_old_and_new_rules(database)
    passages = search(database, QUESTION, Role.EMPLOYEE, period=period)
    assert [passage.document_id for passage in passages] == expected


def test_a_question_about_the_past_does_not_open_restricted_documents(database):
    write_old_and_new_rules(database, old_access="hr")
    past = (date.min, date(2026, 6, 30))
    found = search(database, QUESTION, Role.EMPLOYEE, period=past)
    assert [passage.document_id for passage in found] == ["NEW"]
    assert len(search(database, QUESTION, Role.HR, period=past)) == 2


def test_a_changed_access_level_counts_from_the_next_search(database):
    write_small_index(database)
    with psycopg.connect(database) as connection:
        connection.execute("UPDATE documents SET access = 'hr' WHERE id = 'EAT'")

    assert search(database, QUESTION, Role.EMPLOYEE) == []


@pytest.mark.parametrize(("role", "documents"), [("employee", 17), ("hr", 21), ("engineer", 24)])
def test_each_role_reaches_exactly_its_documents(database, knowledge_base, role, documents):
    """Asks for every chunk of all times, so neither the vectors nor the old rules matter."""
    count = write_index(database, knowledge_base, fake_embedding, "test-model")
    question = fake_embedding(["any question"])[0]

    all_times = (date.min, date.max)
    passages = search(database, question, Role(role), top_k=count, period=all_times)
    found = {passage.document_id for passage in passages}

    assert {DOCUMENTS[document_id]["access"] for document_id in found} == MAY_READ[Role(role)]
    assert len(found) == documents
    assert len(passages) == sum(
        len(chunks) for document, chunks in knowledge_base if document["id"] in found
    )


def test_an_unknown_role_is_refused():
    with pytest.raises(ValueError, match="admin"):
        Role("admin")


def test_a_passage_does_not_name_related_documents():
    """Related documents can have stricter access, so a result must not point to them."""
    assert not {field.name for field in fields(Passage)} & {"related_documents", "supersedes"}


def test_indexing_twice_creates_no_duplicates(database, knowledge_base):
    counts = []
    for _ in range(2):
        write_index(database, knowledge_base, fake_embedding, "test-model")
        with psycopg.connect(database) as connection:
            counts.append(
                connection.execute(
                    """
                    SELECT (SELECT count(*) FROM documents), (SELECT count(*) FROM chunks),
                        (SELECT count(*) FROM document_relations WHERE kind = 'supersedes')
                    """
                ).fetchone()
            )

    chunks = sum(len(chunks) for _, chunks in knowledge_base)
    superseding = sum("supersedes" in document for document in DOCUMENTS.values())
    assert counts == [(28, chunks, superseding)] * 2


def test_a_failed_run_keeps_the_old_index(database):
    write_small_index(database)
    broken = [(small_document("NEW", "everybody"), [small_chunk("text")])]

    with pytest.raises(psycopg.errors.CheckViolation):
        write_index(database, broken, lambda _: [QUESTION], "other-model")

    assert len(search(database, QUESTION, Role.HR)) == 2
    assert indexed_model(database) == "test-model"


def test_a_document_without_an_access_level_is_not_indexed(database):
    document = small_document("NEW", "all")
    del document["access"]

    with pytest.raises(KeyError, match="access"):
        write_index(database, [(document, [small_chunk("text")])], lambda _: [QUESTION], "model")


def test_a_pdf_without_metadata_is_refused(tmp_path):
    (tmp_path / "pdfs").mkdir()
    (tmp_path / "pdfs" / "secret.pdf").touch()
    (tmp_path / "documents.toml").touch()

    with pytest.raises(ValueError, match="secret.pdf"):
        read_folder(tmp_path, lambda text: False, {})


def test_only_the_knowledge_base_is_indexed(knowledge_base):
    assert DATA.parts[-1] == "data"
    assert {document["id"] for document, _ in knowledge_base} == DOCUMENTS.keys()


def test_the_database_calculates_the_same_similarity_as_we_do_by_hand(database):
    """Cosine similarity: the dot product divided by the lengths of both vectors."""
    question, text = [3.0, 1.0, 2.0], [1.0, 4.0, 0.5]
    dot_product = 3.0 * 1.0 + 1.0 * 4.0 + 2.0 * 0.5
    lengths = math.sqrt(3.0**2 + 1.0**2 + 2.0**2) * math.sqrt(1.0**2 + 4.0**2 + 0.5**2)
    contents = [(small_document("EAT", "all"), [small_chunk("lunch")])]
    write_index(database, contents, lambda _: [text], "test-model")

    [passage] = search(database, question, Role.EMPLOYEE)

    assert 1 - passage.distance == pytest.approx(dot_product / lengths)
