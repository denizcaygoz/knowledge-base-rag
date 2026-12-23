import pytest

from app.chunking import Chunk
from app.pdf import Word
from tools.measure_search import chunks_with_evidence
from tools.metrics import first_rank, mean_reciprocal_rank, recall_at


def test_first_rank_counts_from_one():
    assert first_rank({"b", "c"}, ["a", "b", "c"]) == 2
    assert first_rank({"x"}, ["a", "b", "c"]) is None


def test_recall_counts_only_the_first_places():
    assert recall_at(5, [1, 5, 6, None]) == 0.5
    assert recall_at(1, [1, 5, 6, None]) == 0.25


def test_mean_reciprocal_rank():
    assert mean_reciprocal_rank([1, 2, None]) == pytest.approx((1 + 1 / 2 + 0) / 3)


def test_evidence_is_found_by_document_page_and_text():
    def chunk(position, page, text):
        words = [Word(page, 0, 0, 1, 1, word) for word in text.split()]
        return Chunk(position, "1. Rules", text, words)

    contents = [
        ({"id": "A"}, [chunk(0, 1, "Berlin 28 Lisbon 25"), chunk(1, 2, "Berlin 28")]),
        ({"id": "B"}, [chunk(0, 1, "Berlin 28")]),
    ]

    assert chunks_with_evidence(
        contents, {"document": "A", "page": 1, "evidence": "Berlin  28"}
    ) == {("A", 0)}
    with pytest.raises(LookupError):
        chunks_with_evidence(contents, {"document": "B", "page": 2, "evidence": "Berlin 28"})
