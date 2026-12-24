"""Reads the PDFs in data/pdfs and fills the database. Run `python -m app.index`."""

import json
from collections.abc import Callable
from pathlib import Path

import httpx2 as httpx
import psycopg

from app.chunking import Chunk, make_chunks, text_to_embed
from app.db import apply_schema
from app.documents import DATA, load_documents
from app.embeddings import Embedder
from app.llm import LanguageModel
from app.pdf import read_pdf
from app.screening import HeldBack, RememberedChecks, Reviews, load_reviews, screen
from app.settings import Settings, get_settings

CHUNKING = "one chunk per section"
COLUMNS = (
    "id",
    "title",
    "file_name",
    "author",
    "department",
    "version",
    "status",
    "created_date",
    "last_updated_date",
    "effective_from",
    "effective_to",
    "locations",
    "access",
)


def read_folder(
    folder: Path, check: Callable[[str], bool], reviews: Reviews
) -> tuple[list[tuple[dict, list[Chunk]]], list[HeldBack]]:
    """Reads every document and splits it, without the paragraphs that are held back."""
    documents = load_documents(folder)
    expected = {document["file_name"] for document in documents.values()}
    found = {path.name for path in (folder / "pdfs").glob("*.pdf")}
    if expected != found:
        raise ValueError(f"PDFs and metadata records do not match: {sorted(expected ^ found)}")
    contents, held_back = [], []
    for document_id, document in documents.items():
        blocks = read_pdf(folder / "pdfs" / document["file_name"])
        screened = screen(document_id, blocks, check, reviews)
        contents.append((document, make_chunks(screened.blocks)))
        held_back += screened.held_back
    return contents, held_back


def read_checked_folder(
    client: httpx.Client, settings: Settings, folder: Path = DATA
) -> tuple[list[tuple[dict, list[Chunk]]], list[HeldBack]]:
    """Reads a folder for the search. The local model checks the paragraphs that are new."""
    model = LanguageModel(client, settings.ollama_url, settings.llm_model)
    check = RememberedChecks(settings.database_conninfo, model)
    return read_folder(folder, check, load_reviews())


def write_index(
    conninfo: str,
    contents: list[tuple[dict, list[Chunk]]],
    embed: Callable[[list[str]], list[list[float]]],
    embedding_model: str,
) -> int:
    """Replaces the whole index in one transaction, so a failure leaves the old one in place."""
    chunks = [(document, chunk) for document, chunks in contents for chunk in chunks]
    vectors = embed([text_to_embed(document["title"], chunk) for document, chunk in chunks])

    with psycopg.connect(conninfo) as connection, connection.cursor() as cursor:
        cursor.execute("DELETE FROM documents")
        cursor.executemany(
            """
            INSERT INTO documents (id, title, file_name, author, department, version, status,
                created_date, last_updated_date, effective_from, effective_to, locations, access)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            # Only the end date may be missing. Any other gap is an error, above all in "access".
            [
                [document.get(c) if c == "effective_to" else document[c] for c in COLUMNS]
                for document, _ in contents
            ],
        )
        relations = [
            (document["id"], related, "related")
            for document, _ in contents
            for related in document["related_documents"]
        ] + [
            (document["id"], document["supersedes"], "supersedes")
            for document, _ in contents
            if "supersedes" in document
        ]
        cursor.executemany("INSERT INTO document_relations VALUES (%s, %s, %s)", relations)
        cursor.executemany(
            """
            INSERT INTO chunks (document_id, position, section, start_page, end_page, content,
                word_boxes, embedding)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            [
                (
                    document["id"],
                    chunk.position,
                    chunk.section,
                    chunk.start_page,
                    chunk.end_page,
                    chunk.content,
                    json.dumps(chunk.words),
                    json.dumps(vector),
                )
                for (document, chunk), vector in zip(chunks, vectors, strict=True)
            ],
        )
        cursor.execute(
            """
            INSERT INTO index_runs (embedding_model, chunking, documents, chunks)
            VALUES (%s, %s, %s, %s)
            """,
            (embedding_model, CHUNKING, len(contents), len(chunks)),
        )
    return len(chunks)


def main() -> None:
    settings = get_settings()
    apply_schema(settings.database_conninfo)
    with httpx.Client() as client:
        print("Checking the paragraphs. The first time takes two to four minutes.", flush=True)
        contents, held_back = read_checked_folder(client, settings)
        embedder = Embedder(
            client, settings.ollama_url, settings.embedding_model, settings.embedding_on_cpu
        )
        count = write_index(
            settings.database_conninfo, contents, embedder.documents, embedder.model
        )
    print(f"Indexed {len(contents)} documents as {count} chunks with {settings.embedding_model}.")
    if held_back:
        waiting = sum(not paragraph.is_reviewed for paragraph in held_back)
        print(f"Held back {len(held_back)} paragraphs. {waiting} wait for `make review`.")


if __name__ == "__main__":
    main()
