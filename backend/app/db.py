"""Database access. Run `python -m app.db` to create or update the schema."""

from pathlib import Path

import psycopg

from app.settings import get_settings

SCHEMA_FILE = Path(__file__).with_name("schema.sql")


def apply_schema(conninfo: str) -> None:
    with psycopg.connect(conninfo) as connection:
        connection.execute(SCHEMA_FILE.read_bytes())


def vector_extension_version(conninfo: str) -> str | None:
    """Return the version of pgvector in this database, or None if it is not enabled."""
    with psycopg.connect(conninfo) as connection:
        row = connection.execute(
            "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
        ).fetchone()
    return row[0] if row else None


if __name__ == "__main__":
    apply_schema(get_settings().database_conninfo)
    print("Schema is up to date.")
