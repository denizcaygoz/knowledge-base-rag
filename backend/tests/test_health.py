import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient

from app.health import check_database, check_model, check_reranker
from app.main import app, get_http_client
from app.settings import get_settings


def ollama_client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def tags(*names: str):
    return lambda request: httpx.Response(200, json={"models": [{"name": n} for n in names]})


def refuse(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("connection refused", request=request)


def test_models_are_ready_when_both_are_downloaded(settings):
    status = check_model(settings, ollama_client(tags("test-embedding:1b", "test-model:1b")))
    assert status.ok
    assert status.detail == "test-model:1b, test-embedding:1b"


def test_missing_models_are_reported_by_name(settings):
    status = check_model(settings, ollama_client(tags("test-model:1b", "other:1b")))
    assert not status.ok
    assert status.detail == "Not downloaded: test-embedding:1b"


@pytest.mark.parametrize(
    "handler",
    [
        refuse,
        lambda request: httpx.Response(500),
        lambda request: httpx.Response(200, text="not json"),
        lambda request: httpx.Response(200, json={}),
    ],
    ids=["refused", "server error", "not json", "unexpected json"],
)
def test_broken_ollama_is_reported(settings, handler):
    status = check_model(settings, ollama_client(handler))
    assert not status.ok
    assert status.detail == "Cannot connect to Ollama"


def test_the_reranking_model_must_be_the_one_from_the_settings(settings):
    def serving(name):
        return ollama_client(lambda request: httpx.Response(200, json={"data": [{"id": name}]}))

    assert check_reranker(settings, serving(settings.reranker_file.stem)).ok
    assert not check_reranker(settings, serving("another-model")).ok


def test_stopped_database_is_reported(settings):
    status = check_database(settings)
    assert not status.ok
    assert status.detail == "Cannot connect to PostgreSQL"


def test_endpoint_answers_even_when_all_services_are_down(settings):
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_http_client] = lambda: ollama_client(refuse)
    try:
        response = TestClient(app, base_url="http://localhost").get("/api/health")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json() == {
        "database": {"ok": False, "detail": "Cannot connect to PostgreSQL"},
        "model": {"ok": False, "detail": "Cannot connect to Ollama"},
        "reranker": {
            "ok": False,
            "detail": "Not running, passages stay in the order of the search",
        },
    }
    assert "unused" not in response.text
