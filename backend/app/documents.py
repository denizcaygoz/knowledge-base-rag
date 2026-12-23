"""Where the knowledge base lies on disk, and its metadata records."""

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"


def load_documents(folder: Path = DATA) -> dict[str, dict]:
    records = tomllib.loads((folder / "documents.toml").read_text(encoding="utf-8"))
    return {document_id: {"id": document_id, **record} for document_id, record in records.items()}
