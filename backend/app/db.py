"""Database access. Run `python -m app.db` to create or update the schema."""

import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

from app.settings import get_settings

SCHEMA_FILE = Path(__file__).with_name("schema.sql")


def apply_schema(conninfo: str) -> None:
    with psycopg.connect(conninfo) as connection:
        connection.execute(SCHEMA_FILE.read_bytes())


@contextmanager
def temporary_schema(conninfo: str) -> Iterator[str]:
    """Yields a connection string for an empty copy of the tables, which is deleted afterwards.

    Tests and measurements use it, so they never touch the real index.
    """
    name = f"temporary_{secrets.token_hex(4)}"
    with psycopg.connect(conninfo, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(name)))
        try:
            temporary = make_conninfo(conninfo, options=f"-c search_path={name},public")
            apply_schema(temporary)
            yield temporary
        finally:
            connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(name)))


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
