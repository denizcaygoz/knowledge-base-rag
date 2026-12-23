"""Stores conversations, their messages and how every answer came about."""

import json
import secrets

import psycopg

from app.access import ALLOWED_ACCESS, Role
from app.answering import Answer, Retrieval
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
        "title": passage.title,
        "version": passage.version,
        "status": passage.status,
        "section": passage.section,
        "start_page": passage.start_page,
        "end_page": passage.end_page,
    }


def save_answer(
    conninfo: str,
    conversation_id: str,
    role: Role,
    question: str,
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
        }
        for number, passage in enumerate(retrieval.passages, 1)
    ]
    seconds = {
        "embedding": round(retrieval.embedding_seconds, 3),
        "search": round(retrieval.search_seconds, 3),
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
            INSERT INTO messages (conversation_id, sender, content, outcome, citations)
            VALUES (%s, 'assistant', %s, %s, %s) RETURNING id
            """,
            (conversation_id, answer.text, answer.outcome, json.dumps(citations)),
        ).fetchone()[0]
        connection.execute(
            """
            INSERT INTO traces (message_id, allowed_access, passages, invalid_markers,
                embedding_model, llm_model, prompt_tokens, answer_tokens, seconds, period)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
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
            ),
        )
    return message_id
