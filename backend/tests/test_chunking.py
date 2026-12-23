"""Checks that reading and splitting the 28 real PDFs loses nothing."""

import re
from functools import cache
from html import unescape

import pdfplumber
import pytest

from app.chunking import make_chunks, text_to_embed
from app.documents import DATA, load_documents
from app.pdf import Block, Word
from tools.build_pdfs import AUDIENCE, load_facts, render_body

DOCUMENTS = load_documents()
FACTS = load_facts()

every_document = pytest.mark.parametrize("document_id", DOCUMENTS)


def squeeze(text):
    return re.sub(r"\s+", "", text)


@cache
def page_texts(document_id):
    with pdfplumber.open(DATA / "pdfs" / DOCUMENTS[document_id]["file_name"]) as pdf:
        return [squeeze(page.extract_text()) for page in pdf.pages]


@pytest.fixture
def chunks(knowledge_base, document_id):
    return next(chunks for document, chunks in knowledge_base if document["id"] == document_id)


@every_document
def test_every_section_becomes_one_chunk_with_the_whole_text(chunks, document_id):
    html = str(render_body(DOCUMENTS[document_id], FACTS, DOCUMENTS))
    sections = html.split("<h2>")[1:]

    for number, (section, chunk) in enumerate(zip(sections, chunks, strict=True), 1):
        assert chunk.position == number
        title, body = section.split("</h2>")
        assert squeeze(chunk.section) == squeeze(f"{number}.{unescape(title)}")
        content = squeeze(chunk.content)
        for _, text in re.findall(r"<(p|li|h3|td|th)>(.*?)</\1>", body, flags=re.DOTALL):
            assert squeeze(unescape(re.sub(r"<.*?>", "", text))) in content, text


@every_document
def test_the_words_of_a_chunk_are_on_its_pages(chunks, document_id):
    pages = page_texts(document_id)

    for chunk in chunks:
        assert [word.page for word in chunk.words] == sorted(word.page for word in chunk.words)
        for page in range(chunk.start_page, chunk.end_page + 1):
            words = [word.text for word in chunk.words if word.page == page]
            assert words, f"{chunk.section} has no word on page {page}"
            assert all(squeeze(word) in pages[page - 1] for word in words)
            assert squeeze("".join(words)) in pages[page - 1]


@every_document
def test_only_the_record_and_the_page_numbers_are_left_out(chunks, document_id):
    document = DOCUMENTS[document_id]
    record = {
        "Document ID": document["id"],
        "Version": document["version"],
        "Effective from": document["effective_from"],
        "Last updated": document["last_updated_date"],
        "Owner": document["department"],
        "Author": document["author"],
        "Audience": AUDIENCE[document["access"]],
    }
    left_out = "Brackenlane" + document["title"] + "".join(f"{k}{v}" for k, v in record.items())
    footer = re.compile(r"Brackenlane·[A-Z]+-\d+·Version[\d.]+Page\d+of\d+$")
    words = "".join(word.text for chunk in chunks for word in chunk.words)

    assert squeeze(left_out + words) == "".join(
        footer.sub("", page) for page in page_texts(document_id)
    )


def test_table_rows_carry_their_column_names(knowledge_base):
    chunks = {document["id"]: chunks for document, chunks in knowledge_base}

    entitlement = chunks["HR-003"][1].content.splitlines()
    assert "Office: Lisbon | Vacation days per calendar year: 25" in entitlement


def test_blocks_are_grouped_by_section():
    def block(kind, text, page):
        return Block(kind, text, [Word(page, 0, 0, 1, 1, text)])

    chunks = make_chunks(
        [
            block("title", "Guide", 1),
            block("section", "1. Rules", 1),
            block("heading", "First rule", 1),
            block("text", "Be kind.", 2),
        ]
    )

    assert [(chunk.section, chunk.content) for chunk in chunks] == [
        ("1. Rules", "First rule\nBe kind."),
    ]
    assert (chunks[0].start_page, chunks[0].end_page) == (1, 2)
    assert text_to_embed("Guide", chunks[0]) == "Guide\n1. Rules\n\nFirst rule\nBe kind."
