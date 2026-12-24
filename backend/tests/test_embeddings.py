import json

import httpx2 as httpx
import pytest

from app.embeddings import BATCH_SIZE, Embedder


@pytest.fixture
def requests():
    return []


@pytest.fixture
def client(requests):
    def answer(request):
        body = json.loads(request.content)
        requests.append(body)
        return httpx.Response(200, json={"embeddings": [[len(text)] for text in body["input"]]})

    return httpx.Client(transport=httpx.MockTransport(answer))


def test_questions_and_documents_use_the_format_of_the_model(client, requests):
    embedder = Embedder(client, "http://ollama.test", "nomic-embed-text:v1.5")
    embedder.question("Who?")
    embedder.documents(["Me."])

    assert [body["input"] for body in requests] == [
        ["search_query: Who?"],
        ["search_document: Me."],
    ]
    assert all(body["truncate"] is False for body in requests)


def test_long_lists_are_sent_in_batches_and_stay_in_order(client, requests):
    embedder = Embedder(client, "http://ollama.test", "qwen3-embedding:0.6b", on_cpu=True)
    texts = ["x" * length for length in range(1, BATCH_SIZE + 3)]

    assert embedder.documents(texts) == [[length] for length in range(1, BATCH_SIZE + 3)]
    assert [len(body["input"]) for body in requests] == [BATCH_SIZE, 2]
    assert all(body["options"] == {"num_ctx": 2048, "num_gpu": 0} for body in requests)


def test_a_model_without_a_known_format_is_refused(client):
    with pytest.raises(ValueError, match="other-model"):
        Embedder(client, "http://ollama.test", "other-model:1b")


def test_an_error_of_ollama_is_not_hidden():
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(400)))

    with pytest.raises(httpx.HTTPStatusError):
        Embedder(client, "http://ollama.test", "nomic-embed-text").question("Who?")
