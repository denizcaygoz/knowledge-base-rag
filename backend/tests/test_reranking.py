"""Checks the new order of the passages and that the search goes on without the reranking model."""

import json
from datetime import date

import httpx2 as httpx
import pytest

from app import answering
from app.access import Role
from app.reranking import Reranker, reranking_server
from app.search import Passage

TODAY = date(2026, 6, 30)


def passage(position):
    return Passage(
        document_id="HR-003",
        title="Vacation Policy",
        version="2.0",
        status="active",
        effective_from=date(2026, 1, 1),
        effective_to=None,
        position=position,
        section=f"{position}. Section",
        start_page=1,
        end_page=1,
        content=f"text {position}",
        distance=0.3,
    )


class Server:
    """Answers like the model server. The score of a text is looked up by its last word."""

    def __init__(self, scores):
        self.scores, self.requests = scores, []

    def handle(self, request):
        body = json.loads(request.content)
        self.requests.append(body)
        results = [
            {"index": number, "relevance_score": self.scores[text.split()[-1]]}
            for number, text in enumerate(body["documents"])
        ]
        return httpx.Response(200, json={"results": results[::-1]})


def reranker(handler):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return Reranker(client, "http://reranker.test", "test-reranker")


def test_the_best_passage_comes_first_and_keeps_its_old_place():
    server = Server({"1": -8.0, "2": 0.5, "3": -8.0})
    ordered = reranker(server.handle).order("How many days?", [passage(1), passage(2), passage(3)])
    assert [(p.position, p.found_at) for p in ordered] == [(2, 2), (1, 1), (3, 3)]
    [request] = server.requests
    assert request["query"] == "How many days?"
    assert request["documents"][0] == "Vacation Policy\n1. Section\n\ntext 1"


def test_no_request_without_passages():
    server = Server({})
    assert reranker(server.handle).order("How many days?", []) == []
    assert server.requests == []


class Embedder:
    def question(self, text):
        return [1.0]


@pytest.fixture
def searches(monkeypatch):
    """Replaces the search by one that finds 40 passages and remembers how it was called."""
    calls = []

    def search(conninfo, vector, role, top_k, period):
        calls.append((role, top_k))
        return [passage(number) for number in range(1, 41)][:top_k]

    monkeypatch.setattr(answering, "search", search)
    return calls


def retrieve(reranker):
    return answering.retrieve("", Embedder(), "How many days?", Role.HR, 5, TODAY, reranker)


def test_the_model_can_bring_a_passage_from_far_behind_into_the_result(searches):
    server = Server({str(number): number / 100 for number in range(1, 41)})
    result = retrieve(reranker(server.handle))
    assert searches == [(Role.HR, 30)]
    assert [p.found_at for p in result.passages] == [30, 29, 28, 27, 26]
    assert result.reranker_model == "test-reranker"


def refuse(request):
    raise httpx.ConnectError("connection refused", request=request)


@pytest.mark.parametrize(
    "handler",
    [
        refuse,
        lambda request: httpx.Response(500),
        lambda request: httpx.Response(200, text="not json"),
        lambda request: httpx.Response(200, json={"results": []}),
    ],
    ids=["refused", "server error", "not json", "scores missing"],
)
def test_the_order_of_the_search_stays_if_the_model_is_not_available(searches, handler):
    result = retrieve(reranker(handler))
    assert [p.position for p in result.passages] == [1, 2, 3, 4, 5]
    assert result.reranker_model is None
    assert {p.found_at for p in result.passages} == {None}


def test_a_missing_model_file_is_not_an_error(tmp_path):
    with reranking_server(tmp_path / "missing.gguf", "http://127.0.0.1:1") as is_ready:
        assert is_ready is False
