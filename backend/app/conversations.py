"""Stores conversations, their messages and how every answer came about."""

import json
import secrets

import psycopg
from psycopg.rows import dict_row

from app.access import ALLOWED_ACCESS, Role
from app.answering import Answer, Retrieval
from app.followups import Turn, Understood
from app.search import Passage


def start_conversation(conninfo: str, role: Role) -> str:
    conversation_id = secrets.token_urlsafe(32)
    with psycopg.connect(conninfo) as connection:
        connection.execute(
            "INSERT INTO conversations (id, role) VALUES (%s, %s)", (conversation_id, role)
        )
    return conversation_id


def role_of(conninfo: str, conversation_id: str) -> Role | None:
    with psycopg.connect(conninfo) as connection:
        row = connection.execute(
            "SELECT role FROM conversations WHERE id = %s", (conversation_id,)
        ).fetchone()
    return Role(row[0]) if row else None


def citation(number: int, passage: Passage) -> dict:
    return {
        "number": number,
        "document_id": passage.document_id,
        "position": passage.position,
        "title": passage.title,
        "version": passage.version,
        "status": passage.status,
        "section": passage.section,
        "start_page": passage.start_page,
        "end_page": passage.end_page,
    }


def completed(question: str, understood: Understood) -> str | None:
    """The completed question, or None if nothing was added to what the user wrote."""
    return understood.question if understood.question != question else None


def save_answer(
    conninfo: str,
    conversation_id: str,
    role: Role,
    question: str,
    understood: Understood,
    retrieval: Retrieval,
    answer: Answer,
    embedding_model: str,
    llm_model: str,
) -> int:
    """Stores the question, the answer and its trace together. Returns the id of the answer."""
    passages = [
        {
            "number": number,
            "document_id": passage.document_id,
            "position": passage.position,
            "section": passage.section,
            "similarity": round(1 - passage.distance, 4),
            "found_at": passage.found_at,
        }
        for number, passage in enumerate(retrieval.passages, 1)
    ]
    seconds = {
        "completing": round(understood.seconds, 3),
        "embedding": round(retrieval.embedding_seconds, 3),
        "search": round(retrieval.search_seconds, 3),
        "reranking": round(retrieval.reranking_seconds, 3),
        "first_piece": round(answer.first_piece_seconds, 3),
        "answer": round(answer.total_seconds, 3),
    }
    citations = [citation(number, retrieval.passages[number - 1]) for number in answer.cited]
    with psycopg.connect(conninfo) as connection:
        connection.execute(
            "INSERT INTO messages (conversation_id, sender, content) VALUES (%s, 'user', %s)",
            (conversation_id, question),
        )
        message_id = connection.execute(
            """
            INSERT INTO messages (conversation_id, sender, content, outcome, cut_off, citations)
            VALUES (%s, 'assistant', %s, %s, %s, %s) RETURNING id
            """,
            (
                conversation_id,
                answer.text,
                answer.outcome,
                answer.usage.cut_off,
                json.dumps(citations),
            ),
        ).fetchone()[0]
        connection.execute(
            """
            INSERT INTO traces (message_id, allowed_access, passages, invalid_markers,
                embedding_model, llm_model, prompt_tokens, answer_tokens, seconds, period,
                completed_question, reranker_model)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                message_id,
                ALLOWED_ACCESS[role],
                json.dumps(passages),
                json.dumps(answer.invalid_markers),
                embedding_model,
                llm_model,
                answer.usage.prompt_tokens,
                answer.usage.answer_tokens,
                json.dumps(seconds),
                json.dumps([day.isoformat() for day in retrieval.period])
                if retrieval.period
                else None,
                completed(question, understood),
                retrieval.reranker_model,
            ),
        )
    return message_id


def read_messages(conninfo: str, conversation_id: str, role: Role) -> list[dict]:
    """The conversation so far. An answer is shown only while the role may read every document that
    the model saw for it, because a document can become restricted later. A hidden answer may have
    gone into the completed questions after it, so these are hidden too."""
    with psycopg.connect(conninfo, row_factory=dict_row) as connection:
        messages = connection.execute(
            """
            SELECT m.id, m.sender, m.content AS text, m.outcome, m.cut_off, m.citations,
                t.completed_question,
                EXISTS (
                    SELECT 1 FROM jsonb_array_elements(t.passages) passage
                    WHERE NOT EXISTS (
                        SELECT 1 FROM documents d
                        WHERE d.id = passage ->> 'document_id' AND d.access = ANY(%(allowed)s)
                    )
                ) AS withheld
            FROM messages m LEFT JOIN traces t ON t.message_id = m.id
            WHERE m.conversation_id = %(conversation)s
            ORDER BY m.id
            """,
            {"conversation": conversation_id, "allowed": ALLOWED_ACCESS[role]},
        ).fetchall()
    something_is_withheld = False
    for message in messages:
        if message["withheld"]:
            message |= {"text": "", "citations": []}
            something_is_withheld = True
        if something_is_withheld:
            message["completed_question"] = None
    return messages


def read_turns(conninfo: str, conversation_id: str, role: Role) -> list[Turn]:
    """The earlier questions with their answers, without those that the role may no longer read. A
    completed question stands for the one that was typed, because it can be understood alone."""
    messages = read_messages(conninfo, conversation_id, role)
    return [
        Turn(answer["completed_question"] or question["text"], answer["text"])
        for question, answer in zip(messages[::2], messages[1::2], strict=True)
        if not answer["withheld"]
    ]


def read_trace(conninfo: str, conversation_id: str, role: Role, message_id: int) -> dict | None:
    """How an answer of this conversation came about, or None if the history hides this answer. The
    text of the passages is read again with the current permissions."""
    messages = read_messages(conninfo, conversation_id, role)
    message = next((m for m in messages if m["id"] == message_id), None)
    if message is None or message["withheld"]:
        return None
    with psycopg.connect(conninfo, row_factory=dict_row) as connection:
        trace = connection.execute(
            """
            SELECT t.allowed_access, t.period, t.passages,
                t.invalid_markers, t.embedding_model, t.reranker_model, t.llm_model,
                t.prompt_tokens, t.answer_tokens, t.seconds, m.citations,
                (
                    SELECT q.content FROM messages q
                    WHERE q.conversation_id = m.conversation_id AND q.sender = 'user'
                        AND q.id < m.id
                    ORDER BY q.id DESC LIMIT 1
                ) AS question,
                EXISTS (
                    SELECT 1 FROM index_runs r WHERE r.created_at > m.created_at
                ) AS index_is_newer
            FROM traces t JOIN messages m ON m.id = t.message_id
            WHERE m.id = %s AND m.conversation_id = %s
            """,
            (message_id, conversation_id),
        ).fetchone()
        if trace is None:
            return None
        texts = connection.execute(
            """
            SELECT d.id, c.position, d.title, d.version, d.status, c.section, c.start_page,
                c.end_page, c.content
            FROM chunks c JOIN documents d ON d.id = c.document_id
            WHERE d.id = ANY(%s) AND d.access = ANY(%s)
            """,
            ([p["document_id"] for p in trace["passages"]], ALLOWED_ACCESS[role]),
        ).fetchall()
    trace["completed_question"] = message["completed_question"]
    found = {(text.pop("id"), text.pop("position")): text for text in texts}
    cited = {source["number"] for source in trace.pop("citations")}
    trace["passages"] = [
        {**passage, **found[key], "cited": passage["number"] in cited}
        for passage in trace["passages"]
        if (key := (passage["document_id"], passage["position"])) in found
    ]
    return trace
