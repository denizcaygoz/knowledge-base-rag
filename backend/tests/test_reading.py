"""Checks that every way to a document follows the role. A failure can mean a leak."""

import pytest
from fastapi.testclient import TestClient

from app.access import Role
from app.documents import DATA, load_documents
from app.examples import examples_for, load_examples
from app.index import write_index
from app.main import app
from app.reading import Area, merge_words, read_passage
from app.settings import Settings, get_settings

DOCUMENTS = load_documents()
# Written down a second time on purpose, so that a mistake in app/access.py is noticed.
MAY_READ = {"employee": {"all"}, "hr": {"all", "hr"}, "engineer": {"all", "engineering"}}


@pytest.fixture(scope="module")
def real_index(database, knowledge_base):
    write_index(database, knowledge_base, lambda texts: [[1.0]] * len(texts), "test-model")
    return database


@pytest.fixture
def api(real_index):
    class TemporarySettings(Settings):
        @property
        def database_conninfo(self):
            return real_index

    settings = TemporarySettings(_env_file=None, postgres_password="unused")
    app.dependency_overrides[get_settings] = lambda: settings
    yield TestClient(app, base_url="http://localhost")
    app.dependency_overrides.clear()


@pytest.mark.database
@pytest.mark.parametrize(("role", "count"), [("employee", 17), ("hr", 21), ("engineer", 24)])
def test_every_way_to_a_document_follows_the_role(api, role, count):
    api.post("/api/session", json={"role": role})
    allowed = {key for key, value in DOCUMENTS.items() if value["access"] in MAY_READ[role]}

    assert len(allowed) == count
    assert {document["id"] for document in api.get("/api/documents").json()} == allowed
    unknown = api.get("/api/documents/NO-SUCH-DOCUMENT")
    assert unknown.status_code == 404
    for document_id in DOCUMENTS:
        for path in ["", "/file", "/passages/1"]:
            response = api.get(f"/api/documents/{document_id}{path}")
            if document_id in allowed:
                assert response.status_code == 200, (document_id, path)
            else:
                assert response.status_code == 404, (document_id, path)
                assert response.content == unknown.content
            assert response.headers["cache-control"] == "no-store"
        if document_id in allowed:
            related = api.get(f"/api/documents/{document_id}").json()["related"]
            assert {document["id"] for document in related} <= allowed


@pytest.mark.database
def test_the_file_is_the_pdf_itself(api):
    api.post("/api/session", json={"role": "employee"})
    response = api.get("/api/documents/HR-003/file")

    assert response.headers["content-type"] == "application/pdf"
    assert response.content == (DATA / "pdfs" / DOCUMENTS["HR-003"]["file_name"]).read_bytes()


@pytest.mark.database
def test_old_and_new_versions_point_at_each_other(api):
    api.post("/api/session", json={"role": "employee"})
    kinds = {}
    for document_id in ["HR-002", "HR-003"]:
        record = api.get(f"/api/documents/{document_id}").json()
        assert "file_name" not in record
        kinds[document_id] = [(related["id"], related["kind"]) for related in record["related"]]

    assert ("HR-003", "superseded_by") in kinds["HR-002"]
    assert ("HR-002", "supersedes") in kinds["HR-003"]


@pytest.mark.database
def test_without_a_role_nothing_can_be_read(api):
    for path in [
        "session",
        "examples",
        "examples/Q01/expected",
        "documents",
        "documents/HR-003",
        "documents/HR-003/file",
        "documents/HR-003/passages/1",
        "traces/1",
    ]:
        assert api.get(f"/api/{path}").status_code == 401, path


@pytest.mark.database
def test_the_marking_lies_on_the_words_of_every_passage(real_index, knowledge_base):
    """Compares all chunks with the words that stand in the PDF at the marked place."""
    checked = 0
    for document, chunks in knowledge_base:
        for chunk in chunks:
            passage = read_passage(
                real_index, Role(role_for(document)), document["id"], chunk.position
            )
            pages = {area.page for area in passage["areas"]}
            assert pages == {word.page for word in chunk.words}
            assert min(pages) == passage["start_page"] and max(pages) == passage["end_page"]
            for area in passage["areas"]:
                # A4 in points
                assert 0 <= area.x0 < area.x1 <= 595.3 and 0 <= area.top < area.bottom <= 841.9
            for word in chunk.words:
                assert any(covers(area, word) for area in passage["areas"]), word
            checked += 1
    assert checked == 295


def role_for(document):
    return {"all": "employee", "hr": "hr", "engineering": "engineer"}[document["access"]]


def covers(area, word):
    return (
        area.page == word.page
        and area.x0 <= word.x0
        and area.x1 >= word.x1
        and area.top <= word.top
        and area.bottom >= word.bottom
    )


def test_words_of_one_line_become_one_area():
    words = [
        [1, 10, 100, 40, 112, "Berlin"],
        [1, 45, 100, 60, 112, "28"],
        [1, 10, 120, 40, 132, "Lisbon"],
        [2, 45, 120, 60, 132, "25"],
    ]
    assert merge_words(words) == [
        Area(1, 10, 100, 60, 112),
        Area(1, 10, 120, 40, 132),
        Area(2, 45, 120, 60, 132),
    ]


def test_the_examples_never_use_a_held_out_question(monkeypatch, tmp_path):
    assert {example.role for example in load_examples()} == set(Role)
    file = tmp_path / "examples.toml"
    file.write_text('[[examples]]\nid = "Q21"\nshows = "test"\n')
    monkeypatch.setattr("app.examples.EXAMPLES_FILE", file)
    load_examples.cache_clear()
    with pytest.raises(ValueError, match="held-out"):
        load_examples()
    load_examples.cache_clear()


@pytest.mark.database
def test_an_expected_answer_is_shown_only_to_its_role(api):
    [example] = [e for e in examples_for(Role.HR) if e.id == "Q16"]
    api.post("/api/session", json={"role": "employee"})
    listed = api.get("/api/examples")
    assert "Q16" not in listed.text and "expected" not in listed.text
    assert api.get("/api/examples/Q16/expected").status_code == 404
    api.post("/api/session", json={"role": "hr"})
    assert api.get("/api/examples/Q16/expected").json() == {"expected": example.expected}
