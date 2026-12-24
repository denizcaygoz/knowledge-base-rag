"""The HTTP interface. Run it with `make backend`."""

import json
import logging
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from hashlib import sha256
from typing import Annotated

import httpx2 as httpx
import psycopg
from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, StringConstraints

from app.access import Role
from app.answering import Answer, Retrieval, generate, retrieve
from app.conversations import (
    citation,
    completed,
    read_messages,
    read_trace,
    read_turns,
    role_of,
    save_answer,
    start_conversation,
)
from app.documents import DATA
from app.examples import examples_for
from app.followups import Understood, understand
from app.health import Health, check_database, check_model, check_reranker
from app.llm import LanguageModel, ModelError
from app.reading import file_name, list_documents, read_document, read_passage
from app.reranking import Reranker, reranking_server
from app.search import embedder_for_index
from app.settings import Settings, get_settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    with reranking_server(settings.reranker_file, settings.reranker_url):
        yield


log = logging.getLogger("uvicorn.error")
app = FastAPI(title="Brackenlane Knowledge Base", lifespan=lifespan)
# A foreign website could let its own name point to this computer. Its requests carry that name.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.middleware("http")
async def keep_nothing_in_the_browser_cache(request: Request, call_next) -> Response:
    """Otherwise a document of the previous role could be opened from the cache."""
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(psycopg.OperationalError)
def report_a_stopped_database(request: Request, error: psycopg.OperationalError) -> JSONResponse:
    return JSONResponse({"detail": "The database is not available"}, status_code=503)


def get_http_client() -> Iterator[httpx.Client]:
    with httpx.Client() as client:
        yield client


SettingsNeeded = Annotated[Settings, Depends(get_settings)]
ClientNeeded = Annotated[httpx.Client, Depends(get_http_client)]


@dataclass(frozen=True)
class Reader:
    conversation: str
    role: Role


def get_reader(
    settings: SettingsNeeded, conversation: Annotated[str | None, Cookie()] = None
) -> Reader:
    """The role comes from the stored conversation, never from the request."""
    role = role_of(settings.database_conninfo, conversation) if conversation else None
    if role is None:
        raise HTTPException(401, "Choose a role first")
    return Reader(conversation, role)


ReaderNeeded = Annotated[Reader, Depends(get_reader)]


def found[Item](item: Item | None) -> Item:
    """A restricted item gives the same answer as one that does not exist."""
    if item is None:
        raise HTTPException(404, "Not found")
    return item


def reranker_of(settings: Settings, client: httpx.Client) -> Reranker:
    return Reranker(client, settings.reranker_url, settings.reranker_file.stem)


class Session(BaseModel):
    role: Role


class Question(BaseModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]


@app.get("/api/health")
def health(settings: SettingsNeeded, client: ClientNeeded) -> Health:
    return Health(
        database=check_database(settings),
        model=check_model(settings, client),
        reranker=check_reranker(settings, client),
    )


@app.post("/api/session")
def choose_role(session: Session, response: Response, settings: SettingsNeeded) -> Session:
    """Starts a conversation for a demo role. There is no login, because everything is local."""
    conversation_id = start_conversation(settings.database_conninfo, session.role)
    # Scripts in the browser cannot read the cookie, and other websites cannot send it.
    response.set_cookie(
        "conversation", conversation_id, path="/api", httponly=True, samesite="strict"
    )
    return session


@app.get("/api/session")
def current_session(settings: SettingsNeeded, reader: ReaderNeeded) -> dict:
    messages = read_messages(settings.database_conninfo, reader.conversation, reader.role)
    return {
        # Lets a tab notice a new conversation. The identifier itself is a secret of the cookie.
        "conversation": sha256(reader.conversation.encode()).hexdigest()[:16],
        "role": reader.role,
        "today": settings.reference_date,
        "messages": messages,
    }


@app.post("/api/models/load", status_code=204)
def load_models(settings: SettingsNeeded, client: ClientNeeded, reader: ReaderNeeded) -> None:
    """Ollama forgets a model after five minutes. The page calls this while the user still writes,
    so that the first question does not have to wait for it."""
    try:
        LanguageModel(client, settings.ollama_url, settings.llm_model).load()
        embedder_for_index(client, settings).question("Ready?")
    except (httpx.HTTPError, LookupError) as error:
        raise HTTPException(503, "The models are not available") from error
    with suppress(httpx.HTTPError):  # answers are possible without it
        reranker_of(settings, client).scores("Ready?", ["Yes."])


@app.get("/api/examples")
def examples(reader: ReaderNeeded) -> list[dict]:
    return [
        {"id": e.id, "shows": e.shows, "question": e.question, "follow_up": e.follow_up}
        for e in examples_for(reader.role)
    ]


@app.get("/api/examples/{example_id}/expected")
def expected_answer(example_id: str, reader: ReaderNeeded) -> dict:
    """Separate from the list, so that the page asks for it only after the system has answered."""
    example = next((e for e in examples_for(reader.role) if e.id == example_id), None)
    return {"expected": found(example).expected}


@app.get("/api/documents")
def documents(settings: SettingsNeeded, reader: ReaderNeeded) -> list[dict]:
    return list_documents(settings.database_conninfo, reader.role)


@app.get("/api/documents/{document_id}")
def document(document_id: str, settings: SettingsNeeded, reader: ReaderNeeded) -> dict:
    return found(read_document(settings.database_conninfo, reader.role, document_id))


@app.get("/api/documents/{document_id}/file")
def document_file(document_id: str, settings: SettingsNeeded, reader: ReaderNeeded) -> FileResponse:
    path = DATA / "pdfs" / found(file_name(settings.database_conninfo, reader.role, document_id))
    if not path.is_file():
        raise HTTPException(404, "Not found")
    return FileResponse(path, media_type="application/pdf")


@app.get("/api/documents/{document_id}/passages/{position}")
def passage(
    document_id: str, position: int, settings: SettingsNeeded, reader: ReaderNeeded
) -> dict:
    return found(read_passage(settings.database_conninfo, reader.role, document_id, position))


@app.get("/api/traces/{message_id}")
def trace(message_id: int, settings: SettingsNeeded, reader: ReaderNeeded) -> dict:
    return found(
        read_trace(settings.database_conninfo, reader.conversation, reader.role, message_id)
    )


def as_line(event: dict) -> str:
    return json.dumps(event, ensure_ascii=False) + "\n"


def describe_answer(
    question: str, understood: Understood, answer: Answer, retrieval: Retrieval, message_id: int
) -> dict:
    return {
        "type": "answer",
        "message_id": message_id,
        "completed_question": completed(question, understood),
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
    reader: ReaderNeeded,
) -> StreamingResponse:
    """Streams one JSON object per line: "piece" while the model writes, then "answer" with the
    checked text and its sources, or "error"."""
    conninfo, today = settings.database_conninfo, settings.reference_date
    model = LanguageModel(client, settings.ollama_url, settings.llm_model)
    try:
        turns = read_turns(conninfo, reader.conversation, reader.role)
        understood = understand(model, turns, body.question)
        embedder = embedder_for_index(client, settings)
        retrieval = retrieve(
            conninfo,
            embedder,
            understood.question,
            reader.role,
            settings.top_k,
            today,
            reranker_of(settings, client),
        )
    except (psycopg.OperationalError, httpx.HTTPError, ModelError, LookupError) as error:
        log.exception("The search failed")
        raise HTTPException(503, "The search is not available") from error

    def events() -> Iterator[str]:
        try:
            for item in generate(model, understood.question, retrieval.passages, today):
                if isinstance(item, Answer):
                    answer = item
                else:
                    yield as_line({"type": "piece", "text": item})
            message_id = save_answer(
                conninfo,
                reader.conversation,
                reader.role,
                body.question,
                understood,
                retrieval,
                answer,
                embedder.model,
                model.model,
            )
        except (httpx.HTTPError, ModelError, psycopg.Error):
            log.exception("The answer failed")
            yield as_line({"type": "error", "text": "The answer could not be completed"})
            return
        yield as_line(describe_answer(body.question, understood, answer, retrieval, message_id))

    return StreamingResponse(events(), media_type="application/x-ndjson")
