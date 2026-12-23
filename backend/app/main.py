"""The HTTP interface. Run it with `make backend`."""

import json
from collections.abc import Iterator
from typing import Annotated

import httpx2 as httpx
import psycopg
from fastapi import Cookie, Depends, FastAPI, HTTPException, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, StringConstraints

from app.access import Role
from app.answering import Answer, Retrieval, generate, retrieve
from app.conversations import citation, role_of, save_answer, start_conversation
from app.health import Health, check_database, check_model
from app.llm import LanguageModel, ModelError
from app.search import embedder_for_index
from app.settings import Settings, get_settings

app = FastAPI(title="Brackenlane Knowledge Base")


def get_http_client() -> Iterator[httpx.Client]:
    with httpx.Client() as client:
        yield client


SettingsNeeded = Annotated[Settings, Depends(get_settings)]
ClientNeeded = Annotated[httpx.Client, Depends(get_http_client)]


class Session(BaseModel):
    role: Role


class Question(BaseModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]


@app.get("/api/health")
def health(settings: SettingsNeeded, client: ClientNeeded) -> Health:
    return Health(database=check_database(settings), model=check_model(settings, client))


@app.post("/api/session")
def choose_role(session: Session, response: Response, settings: SettingsNeeded) -> Session:
    """Starts a conversation for a demo role. There is no login, because everything is local."""
    try:
        conversation_id = start_conversation(settings.database_conninfo, session.role)
    except psycopg.OperationalError as error:
        raise HTTPException(503, "The database is not available") from error
    # Scripts in the browser cannot read the cookie, and other websites cannot send it.
    response.set_cookie(
        "conversation", conversation_id, path="/api", httponly=True, samesite="strict"
    )
    return session


def as_line(event: dict) -> str:
    return json.dumps(event, ensure_ascii=False) + "\n"


def describe_answer(answer: Answer, retrieval: Retrieval, message_id: int) -> dict:
    return {
        "type": "answer",
        "message_id": message_id,
        "text": answer.text,
        "outcome": answer.outcome,
        "cut_off": answer.usage.cut_off,
        "citations": [citation(n, retrieval.passages[n - 1]) for n in answer.cited],
    }


@app.post("/api/chat")
def chat(
    body: Question,
    settings: SettingsNeeded,
    client: ClientNeeded,
    conversation: Annotated[str | None, Cookie()] = None,
) -> StreamingResponse:
    """Streams one JSON object per line: "piece" while the model writes, then "answer" with the
    checked text and its sources, or "error"."""
    conninfo = settings.database_conninfo
    try:
        # The role comes from the stored conversation, never from the request.
        role = role_of(conninfo, conversation) if conversation else None
        if role is None:
            raise HTTPException(401, "Choose a role first")
        embedder = embedder_for_index(client, settings)
        retrieval = retrieve(
            conninfo, embedder, body.question, role, settings.top_k, settings.reference_date
        )
    except (psycopg.OperationalError, httpx.HTTPError, LookupError) as error:
        raise HTTPException(503, "The search is not available") from error
    model = LanguageModel(client, settings.ollama_url, settings.llm_model)

    def events() -> Iterator[str]:
        try:
            for item in generate(model, body.question, retrieval.passages, settings.reference_date):
                if isinstance(item, Answer):
                    answer = item
                else:
                    yield as_line({"type": "piece", "text": item})
            message_id = save_answer(
                conninfo,
                conversation,
                role,
                body.question,
                retrieval,
                answer,
                embedder.model,
                model.model,
            )
        except (httpx.HTTPError, ModelError, psycopg.Error):
            yield as_line({"type": "error", "text": "The answer could not be completed"})
            return
        yield as_line(describe_answer(answer, retrieval, message_id))

    return StreamingResponse(events(), media_type="application/x-ndjson")
