"""Checks the parts of the search comparison whose mistakes would not be visible in the results."""

from collections import Counter

import pytest

from app.access import Role
from app.chunking import Chunk, make_chunks
from app.documents import load_documents
from app.index import write_index
from app.pdf import Block, Word
from tools.compare_search import (
    WINDOW_OVERLAP,
    WINDOW_WORDS,
    Found,
    bm25,
    evidence_ranks,
    fixed_windows,
    merge,
    passes_rule,
    postgres_ranking,
    split_sections,
)


def block(kind, text, page=1):
    return Block(kind, text, [Word(page, 0, 0, 1, 1, word) for word in text.split()])


def paragraph(name, words):
    return block("text", " ".join(f"{name}{number}" for number in range(words)))


def test_parts_end_between_paragraphs_and_keep_every_word():
    blocks = [
        block("title", "Handbook"),
        block("section", "1. Pay"),
        paragraph("a", 40),
        paragraph("b", 15),
        paragraph("c", 30),
        block("section", "2. Leave"),
        paragraph("d", 90),
    ]
    parts, parents = split_sections(make_chunks(blocks), blocks)
    assert [len(part.content.split()) for part in parts] == [55, 30, 90]
    assert [part.section for part in parts] == ["1. Pay", "1. Pay", "2. Leave"]
    assert parents == {1: 1, 2: 1, 3: 2}


def test_windows_cover_every_word_and_overlap():
    words = [f"w{number}" for number in range(400)]
    windows = fixed_windows([block("section", "1. Pay"), block("text", " ".join(words))])
    texts = [window.content.split() for window in windows]
    assert all(len(text) <= WINDOW_WORDS for text in texts)
    assert set(words) <= {word for text in texts for word in text}
    for one, following in zip(texts, texts[1:], strict=False):
        assert one[-WINDOW_OVERLAP:] == following[:WINDOW_OVERLAP]
    for window in windows:
        assert [word.text for word in window.words] == window.content.split()


def test_bm25_prefers_rare_words_and_short_texts():
    rare = Counter({"wine": 1, "the": 1})
    common = Counter({"gift": 1, "the": 1})
    long = Counter({"wine": 1, "the": 1, "filler": 50})
    scores = bm25(Counter({"the": 1, "wine": 1}), [rare, common, long, common])
    assert scores[0] > scores[2] > scores[1]
    assert bm25(Counter({"unknown": 1}), [rare, common]) == [0, 0]


def test_merging_rewards_passages_that_both_lists_contain():
    a, b, c = ("A", 1), ("B", 1), ("C", 1)
    assert merge([a, b], [c, b])[0] == b
    assert merge([a, b], []) == [a, b]


def test_a_quote_that_is_cut_in_two_does_not_count_as_found():
    def chunk(position, text):
        return Chunk(position, "1. Pay", text, [Word(1, 0, 0, 1, 1, w) for w in text.split()])

    question = {"sources": [{"document": "A", "page": 1, "evidence": "paid on the 25th"}]}
    whole = [({"id": "A"}, [chunk(1, "other"), chunk(2, "Salaries are paid on the 25th")])]
    cut = [({"id": "A"}, [chunk(1, "Salaries are paid on"), chunk(2, "the 25th")])]
    found = [Found(("A", 1), ""), Found(("A", 2), "")]
    assert evidence_ranks(whole, question, found) == [2]
    assert evidence_ranks(cut, question, found) == [None]


BASELINE = {"found_at_5": 80, "found_at_10": 90}


@pytest.mark.parametrize(
    ("at_5", "at_10", "better", "worse", "passes"),
    [
        (85, 90, 7, 2, True),
        (84, 95, 7, 2, False),  # fewer than five points more
        (90, 89, 10, 0, False),  # worse among the first ten
        (85, 90, 9, 5, False),  # too many questions got worse
    ],
)
def test_the_rule_needs_all_conditions(at_5, at_10, better, worse, passes):
    summary = {
        "needed_passages": 100,
        "found_at_5": at_5,
        "found_at_10": at_10,
        "better_found_at_5": ["Q"] * better,
        "worse_found_at_5": ["Q"] * worse,
    }
    assert passes_rule(summary, BASELINE) is passes


@pytest.mark.database
def test_keyword_search_never_returns_text_that_the_role_may_not_read(database):
    contents = [
        (
            {**load_documents()["HR-001"], "id": name, "access": access, "related_documents": []}
            | {"file_name": f"{name}.pdf"},
            [Chunk(1, "1. Pay", "the bonus is high", [Word(1, 0, 0, 1, 1, "bonus")])],
        )
        for name, access in [("PAY", "hr"), ("OPS", "engineering"), ("ALL", "all")]
    ]
    write_index(database, contents, lambda texts: [[1.0, 0.0] for _ in texts], "test-model")

    def found(role):
        return {key[0] for key in postgres_ranking(database, "How high is a bonus?", role, None)}

    assert found(Role.EMPLOYEE) == {"ALL"}
    assert found(Role.HR) == {"ALL", "PAY"}
    assert found(Role.ENGINEER) == {"ALL", "OPS"}
