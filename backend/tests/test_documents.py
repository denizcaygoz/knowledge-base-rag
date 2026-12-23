"""Checks the generated PDFs against the facts, the metadata records and the document texts."""

import re
from datetime import timedelta
from functools import cache
from html import unescape

import pdfplumber
import pytest

from tools.build_pdfs import DATA, euro, load_documents, load_facts, render_body

FACTS = load_facts()
DOCUMENTS = load_documents()
FOOTER_HEIGHT = 62  # points, the bottom page margin

every_document = pytest.mark.parametrize("document_id", DOCUMENTS)


def squeeze(text):
    """Removes all white space, because lines break at different places in the PDF."""
    return re.sub(r"\s+", "", text)


@cache
def read_pdf(document_id):
    """Returns the number of pages, the text without footers and all table cells."""
    text, cells = [], set()
    with pdfplumber.open(DATA / "pdfs" / DOCUMENTS[document_id]["file_name"]) as pdf:
        for page in pdf.pages:
            text.append(page.crop((0, 0, page.width, page.height - FOOTER_HEIGHT)).extract_text())
            for table in page.extract_tables():
                cells.update(squeeze(cell or "") for row in table for cell in row)
        return len(pdf.pages), squeeze("".join(text)), cells


def source(document_id):
    folder = DATA / "documents"
    text = (folder / f"{document_id}.html").read_text(encoding="utf-8")
    return re.sub(
        r'{% include "(.+?)" %}', lambda match: (folder / match[1]).read_text("utf-8"), text
    )


def flatten(value):
    """All values of a fact. Capitalised keys such as "Berlin" are table rows and count as well."""
    if isinstance(value, dict):
        rows = [key for key in value if not key.islower()]
        return rows + [text for item in value.values() for text in flatten(item)]
    if isinstance(value, list):
        return [text for item in value for text in flatten(item)]
    return [str(value)]


def test_each_role_sees_the_planned_number_of_documents():
    access = [document["access"] for document in DOCUMENTS.values()]

    assert {role: access.count("all") + access.count(role) for role in ("hr", "engineering")} == {
        "hr": 21,
        "engineering": 24,
    }
    assert access.count("all") == 17
    assert len(access) == 28


def test_the_pdf_folder_contains_exactly_the_documents_with_metadata():
    files = {path.name for path in (DATA / "pdfs").iterdir()}

    assert files == {document["file_name"] for document in DOCUMENTS.values()}


@every_document
def test_metadata_is_consistent(document_id):
    document = DOCUMENTS[document_id]

    assert document["created_date"] <= document["last_updated_date"] <= document["effective_from"]
    assert (document["status"] == "superseded") == ("effective_to" in document)
    assert set(document["related_documents"]) <= DOCUMENTS.keys() - {document_id}
    if old_id := document.get("supersedes"):
        old = DOCUMENTS[old_id]
        assert old["status"] == "superseded"
        assert old["access"] == document["access"]
        assert old["effective_to"] + timedelta(days=1) == document["effective_from"]


@every_document
def test_numbers_come_from_the_list_of_facts(document_id):
    text = re.sub(r"{{.*?}}|{%.*?%}|<.*?>", " ", source(document_id), flags=re.DOTALL)
    text = re.sub(r"\bSEV[1-3]\b", "", text)

    assert re.findall(r".{0,20}\d.{0,20}", text) == []


@every_document
def test_every_fact_is_used_and_readable(document_id):
    template = source(document_id)
    _, text, cells = read_pdf(document_id)
    readable = (text + "|".join(cells)).lower()

    for name, section in FACTS.items():
        if document_id not in section["documents"]:
            continue
        for key, value in section.items():
            if key == "documents":
                continue
            assert f"{name}.{key}" in template, f"{name}.{key} is not used"
            for item in flatten(value):
                money = name == "salary_bands" or key == "budget"
                item = euro(int(item)) if money and item.isdigit() else item
                assert squeeze(item).lower() in readable, f"{name}.{key}: {item}"


@every_document
def test_the_whole_text_is_readable(document_id):
    pages, text, cells = read_pdf(document_id)
    html = render_body(DOCUMENTS[document_id], FACTS, DOCUMENTS)
    blocks = re.findall(r"<(p|li|h2|h3|td|th)>(.*?)</\1>", html, flags=re.DOTALL)

    assert 3 <= pages <= 8
    assert len(blocks) > 30
    for tag, content in blocks:
        expected = squeeze(unescape(re.sub(r"<.*?>", "", content)))
        assert expected in (cells if tag in ("td", "th") else text), content


@every_document
def test_no_document_names_one_with_stricter_access(document_id):
    _, text, cells = read_pdf(document_id)
    readable = text + "|".join(cells)

    for other in DOCUMENTS.values():
        if other["access"] not in ("all", DOCUMENTS[document_id]["access"]):
            assert other["id"] not in readable
            assert squeeze(other["title"]) not in readable


def test_the_laptop_rules_are_identical_in_both_documents():
    passage = '{% include "_laptop_security.html" %}'

    for document_id in FACTS["laptop_security"]["documents"]:
        text = (DATA / "documents" / f"{document_id}.html").read_text(encoding="utf-8")
        assert text.count(passage) == 1
