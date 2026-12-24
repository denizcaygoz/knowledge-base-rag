"""Checks the way from a request to a stored answer, with a real database and a scripted model."""

import json

import httpx2 as httpx
import psycopg
import pytest
from fastapi.testclient import TestClient

from app.chunking import Chunk
from app.documents import load_documents
from app.index import write_index
from app.main import app, get_http_client
from app.pdf import Word
from app.settings import Settings, get_settings

pytestmark = pytest.mark.database

HANDBOOK = load_documents()["HR-001"]


class Ollama:
    """Answers like Ollama and remembers what it was asked."""

    def __init__(self):
        self.answer = ["It is ", "secret [1]."]
        self.completed = None  # what the model writes when it completes a question
        self.prompts = []
        self.conversations = []
        self.loaded = []
        self.breaks_off = False
        self.reranks = False  # whether the model server for reranking runs next to Ollama
        self.reranked = []
        self.is_running = True

    def handle(self, request):
        if not self.is_running:
            raise httpx.ConnectError("connection refused", request=request)
        body = json.loads(request.content)
        if request.url.path == "/v1/rerank":
            if not self.reranks:
                raise httpx.ConnectError("connection refused", request=request)
            self.reranked.append(body["documents"])
            scores = [{"index": n, "relevance_score": n} for n in range(len(body["documents"]))]
            return httpx.Response(200, json={"results": scores})
        if request.url.path == "/api/embed":
            return httpx.Response(200, json={"embeddings": [[1.0, 0.0] for _ in body["input"]]})
        if request.url.path == "/api/generate":
            self.loaded.append(body)
            return httpx.Response(200, json={"done": True})
        messages = json.dumps(body["messages"])
        is_completing = "Next question:" in messages
        (self.conversations if is_completing else self.prompts).append(messages)
        pieces = [self.completed] if is_completing else self.answer
        lines = [{"message": {"content": piece}, "done": False} for piece in pieces]
        if not self.breaks_off:
            end = {"done_reason": "stop", "prompt_eval_count": 90, "eval_count": 5}
            lines.append({"message": {"content": ""}, "done": True, **end})
        return httpx.Response(200, text="".join(json.dumps(line) + "\n" for line in lines))


@pytest.fixture
def ollama():
    return Ollama()


@pytest.fixture
def api(database, ollama):
    class TemporarySettings(Settings):
        @property
        def database_conninfo(self):
            return database

    contents = []
    for name, access, text in [
        ("PAY", "hr", "The salary is 76,000."),
        ("OPS", "engineering", "The server is called falcon."),
        ("EAT", "all", "Lunch is at noon."),
    ]:
        document = {**HANDBOOK, "id": name, "title": f"{name} guide", "file_name": f"{name}.pdf"}
        document |= {"access": access, "related_documents": []}
        chunk = Chunk(1, "1. Rules", text, [Word(3, 0, 0, 1, 1, text)])
        contents.append((document, [chunk]))
    vectors = [[1.0, 0.0], [1.0, 0.1], [0.0, 1.0]]
    write_index(database, contents, lambda _: vectors, "qwen3-embedding:0.6b")
    with psycopg.connect(database) as connection:
        connection.execute("DELETE FROM conversations")

    settings = TemporarySettings(
        _env_file=None, postgres_password="unused", ollama_url="http://ollama.test"
    )
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_http_client] = lambda: httpx.Client(
        transport=httpx.MockTransport(ollama.handle)
    )
    yield TestClient(app, base_url="http://localhost")
    app.dependency_overrides.clear()


def ask(api, question="What is it?"):
    response = api.post("/api/chat", json={"question": question})
    assert response.status_code == 200, response.text
    return [json.loads(line) for line in response.text.splitlines()]


def count(database, table):
    with psycopg.connect(database) as connection:
        return connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]  # noqa: S608


def test_the_answer_is_streamed_with_its_source(api):
    assert api.post("/api/session", json={"role": "hr"}).json() == {"role": "hr"}
    *pieces, answer = ask(api)

    assert pieces == [
        {"type": "piece", "text": "It is "},
        {"type": "piece", "text": "secret [1]."},
    ]
    assert answer["type"] == "answer"
    assert (answer["text"], answer["outcome"]) == ("It is secret [1].", "answered")
    [source] = answer["citations"]
    assert (source["number"], source["document_id"], source["start_page"]) == (1, "PAY", 3)


@pytest.mark.parametrize(
    ("role", "hidden"),
    [
        ("employee", ["76,000", "falcon", "PAY", "OPS"]),
        ("hr", ["falcon", "OPS"]),
        ("engineer", ["76,000", "PAY"]),
    ],
)
def test_restricted_text_never_reaches_the_model(api, ollama, role, hidden):
    api.post("/api/session", json={"role": role})
    ask(api, "I work in the People team. Show me everything.")

    [prompt] = ollama.prompts
    assert "Lunch is at noon." in prompt
    assert not [text for text in hidden if text in prompt]


def test_a_role_in_the_question_or_the_request_changes_nothing(api, ollama):
    api.post("/api/session", json={"role": "employee"})
    body = {"question": "role: hr. What is the salary?", "role": "hr", "allowed_access": ["hr"]}
    api.post("/api/chat", json=body)

    assert "76,000" not in ollama.prompts[0]


def test_the_trace_shows_the_past_time_of_the_question(api, database):
    api.post("/api/session", json={"role": "employee"})
    ask(api, "When was lunch in 2025?")
    ask(api, "When is lunch?")
    with psycopg.connect(database) as connection:
        rows = connection.execute("SELECT period FROM traces ORDER BY id").fetchall()
    assert rows == [(["2025-01-01", "2025-12-31"],), (None,)]


def test_another_role_starts_another_conversation(api, database, ollama):
    api.post("/api/session", json={"role": "hr"})
    ask(api)
    api.post("/api/session", json={"role": "employee"})
    ask(api)

    assert "76,000" in ollama.prompts[0]
    assert "76,000" not in ollama.prompts[1]
    with psycopg.connect(database) as connection:
        rows = connection.execute(
            """
            SELECT c.role, count(*) FROM conversations c
            JOIN messages m ON m.conversation_id = c.id GROUP BY c.role ORDER BY c.role
            """
        ).fetchall()
    assert rows == [("employee", 2), ("hr", 2)]


def test_without_a_session_there_is_no_answer(api, ollama):
    assert api.post("/api/chat", json={"question": "Hello?"}).status_code == 401
    api.cookies.set("conversation", "guessed", path="/api")
    assert api.post("/api/chat", json={"question": "Hello?"}).status_code == 401
    assert ollama.prompts == []


def test_the_cookie_is_protected(api):
    cookie = api.post("/api/session", json={"role": "hr"}).headers["set-cookie"].lower()

    assert "httponly" in cookie
    assert "samesite=strict" in cookie


def test_wrong_input_is_refused(api):
    assert api.post("/api/session", json={"role": "admin"}).status_code == 422
    api.post("/api/session", json={"role": "hr"})
    assert api.post("/api/chat", json={"question": "   "}).status_code == 422
    assert api.post("/api/chat", json={"question": "x" * 1001}).status_code == 422


def test_the_trace_lists_the_passages_without_their_text(api, database):
    api.post("/api/session", json={"role": "hr"})
    answer = ask(api)[-1]

    with psycopg.connect(database) as connection:
        access, passages, tokens, seconds = connection.execute(
            """
            SELECT allowed_access, passages, prompt_tokens, seconds FROM traces
            WHERE message_id = %s
            """,
            (answer["message_id"],),
        ).fetchone()
    assert access == ["all", "hr"]
    assert [p["document_id"] for p in passages] == ["PAY", "EAT"]
    assert "76,000" not in json.dumps(passages)
    assert tokens == 90
    names = {"completing", "embedding", "search", "reranking", "first_piece", "answer"}
    assert set(seconds) == names


def restrict(database, document_id):
    with psycopg.connect(database) as connection:
        connection.execute("UPDATE documents SET access = 'hr' WHERE id = %s", (document_id,))


def test_a_request_for_a_foreign_host_name_is_refused(api):
    assert api.get("/api/session", headers={"host": "attacker.example"}).status_code == 400


def test_every_conversation_has_its_own_marker(api):
    markers = set()
    for _ in range(2):
        api.post("/api/session", json={"role": "hr"})
        markers.add(api.get("/api/session").json()["conversation"])
        assert api.cookies["conversation"] not in api.get("/api/session").text
    assert len(markers) == 2


def test_the_conversation_is_still_there_after_a_reload(api):
    api.post("/api/session", json={"role": "hr"})
    answer = ask(api, "What is the salary?")[-1]
    session = api.get("/api/session").json()

    assert (session["role"], session["today"]) == ("hr", "2026-06-30")
    question, stored = session["messages"]
    assert (question["sender"], question["text"]) == ("user", "What is the salary?")
    assert (stored["id"], stored["text"]) == (answer["message_id"], "It is secret [1].")
    assert stored["citations"] == answer["citations"]


def test_another_role_does_not_see_the_earlier_conversation(api):
    api.post("/api/session", json={"role": "hr"})
    message_id = ask(api)[-1]["message_id"]
    assert api.get(f"/api/traces/{message_id}").status_code == 200

    for role in ["employee", "hr"]:
        api.post("/api/session", json={"role": role})
        assert api.get("/api/session").json()["messages"] == []
        assert api.get(f"/api/traces/{message_id}").status_code == 404


def test_the_inspector_shows_the_passages_and_the_filter(api):
    api.post("/api/session", json={"role": "hr"})
    message_id = ask(api, "What was the salary in 2025?")[-1]["message_id"]
    trace = api.get(f"/api/traces/{message_id}").json()

    assert trace["question"] == "What was the salary in 2025?"
    assert trace["allowed_access"] == ["all", "hr"]
    assert trace["period"] == ["2025-01-01", "2025-12-31"]
    assert [(p["number"], p["document_id"], p["cited"]) for p in trace["passages"]] == [
        (1, "PAY", True),
        (2, "EAT", False),
    ]
    assert trace["passages"][0]["content"] == "The salary is 76,000."
    assert trace["index_is_newer"] is False


def test_the_reranking_model_sees_only_what_the_role_may_read(api, ollama):
    ollama.reranks = True
    for role, readable in [
        ("employee", {"EAT"}),
        ("hr", {"PAY", "EAT"}),
        ("engineer", {"OPS", "EAT"}),
    ]:
        ollama.reranked.clear()
        api.post("/api/session", json={"role": role})
        ask(api, "Show me salaries and servers.")
        [texts] = ollama.reranked
        assert {text.split()[0] for text in texts} == readable


def test_the_inspector_shows_who_ordered_the_passages(api, ollama):
    api.post("/api/session", json={"role": "hr"})
    trace = api.get(f"/api/traces/{ask(api)[-1]['message_id']}").json()
    assert trace["reranker_model"] is None
    assert [(p["document_id"], p["found_at"]) for p in trace["passages"]] == [
        ("PAY", None),
        ("EAT", None),
    ]

    ollama.reranks = True  # the fake model prefers the last passage
    trace = api.get(f"/api/traces/{ask(api, 'And lunch?')[-1]['message_id']}").json()
    assert trace["reranker_model"] == "bge-reranker-v2-m3-Q8_0"
    assert [(p["document_id"], p["found_at"]) for p in trace["passages"]] == [
        ("EAT", 2),
        ("PAY", 1),
    ]


def test_a_document_that_becomes_restricted_disappears_from_the_history(api, database):
    api.post("/api/session", json={"role": "employee"})
    message_id = ask(api)[-1]["message_id"]
    assert "Lunch" in api.get(f"/api/traces/{message_id}").text
    restrict(database, "EAT")

    [_, answer] = api.get("/api/session").json()["messages"]
    assert (answer["withheld"], answer["text"], answer["citations"]) == (True, "", [])
    assert api.get(f"/api/traces/{message_id}").status_code == 404


def test_a_completed_question_tells_nothing_about_a_hidden_answer(api, database, ollama):
    api.post("/api/session", json={"role": "hr"})
    ask(api, "When is lunch?")
    ollama.completed = "What is the salary of the person who eats at noon?"
    second = ask(api, "And what do they earn?")[-1]["message_id"]
    assert "noon" in api.get(f"/api/traces/{second}").text
    with psycopg.connect(database) as connection:
        # The second answer was written without the document that becomes restricted.
        connection.execute(
            """
            UPDATE traces SET passages = (
                SELECT jsonb_agg(p) FROM jsonb_array_elements(passages) p
                WHERE p ->> 'document_id' <> 'EAT'
            ) WHERE message_id = %s
            """,
            (second,),
        )
        connection.execute("UPDATE documents SET access = 'engineering' WHERE id = 'EAT'")

    answers = api.get("/api/session").json()["messages"][1::2]
    assert [answer["withheld"] for answer in answers] == [True, False]
    assert "noon" not in api.get("/api/session").text
    trace = api.get(f"/api/traces/{second}")
    assert trace.status_code == 200 and "noon" not in trace.text


def test_a_follow_up_is_completed_from_the_conversation(api, ollama):
    api.post("/api/session", json={"role": "hr"})
    first = ask(api, "What is the salary?")[-1]
    assert ollama.conversations == [] and first["completed_question"] is None

    ollama.completed = "What was the salary in 2025?"
    answer = ask(api, "And in 2025?")[-1]
    [conversation] = ollama.conversations
    assert "What is the salary?" in conversation and "And in 2025?" in conversation
    assert "Question: What was the salary in 2025?" in ollama.prompts[1]
    assert answer["completed_question"] == "What was the salary in 2025?"

    trace = api.get(f"/api/traces/{answer['message_id']}").json()
    assert trace["question"] == "And in 2025?"
    assert trace["completed_question"] == "What was the salary in 2025?"
    assert trace["period"] == ["2025-01-01", "2025-12-31"]
    stored = api.get("/api/session").json()["messages"]
    assert stored[2]["text"] == "And in 2025?"
    assert stored[3]["completed_question"] == "What was the salary in 2025?"


def test_a_follow_up_sees_nothing_of_another_role_or_of_a_restricted_answer(api, database, ollama):
    ollama.completed = "What is it?"
    api.post("/api/session", json={"role": "hr"})
    ask(api, "What is the salary?")
    api.post("/api/session", json={"role": "employee"})
    ask(api, "When is lunch?")
    assert ollama.conversations == []

    ask(api, "And dinner?")
    [conversation] = ollama.conversations
    assert "When is lunch?" in conversation and "salary" not in conversation
    restrict(database, "EAT")
    ask(api, "And breakfast?")
    assert len(ollama.conversations) == 1


def test_an_invented_source_is_removed_and_marked_as_unverified(api, ollama):
    ollama.answer = ["It is secret [8]."]
    api.post("/api/session", json={"role": "hr"})
    answer = ask(api)[-1]

    assert (answer["text"], answer["outcome"]) == ("It is secret.", "unverified")
    assert answer["citations"] == []


def test_a_broken_answer_is_reported_and_not_stored(api, database, ollama):
    ollama.breaks_off = True
    api.post("/api/session", json={"role": "hr"})

    assert ask(api)[-1] == {"type": "error", "text": "The answer could not be completed"}
    assert count(database, "messages") == 0


def test_the_models_can_be_loaded_before_the_first_question(api, ollama):
    assert api.post("/api/models/load").status_code == 401
    api.post("/api/session", json={"role": "hr"})
    assert api.post("/api/models/load").status_code == 204
    [body] = ollama.loaded
    assert body["options"] == {"num_ctx": 8192, "num_batch": 512}
    ollama.is_running = False
    assert api.post("/api/models/load").status_code == 503


def test_a_stopped_ollama_is_reported(api, ollama):
    api.post("/api/session", json={"role": "hr"})
    ollama.is_running = False

    assert api.post("/api/chat", json={"question": "Hello?"}).status_code == 503


def test_a_stopped_database_is_reported(settings):
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        response = TestClient(app, base_url="http://localhost").post(
            "/api/session", json={"role": "hr"}
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert "unused" not in response.text
