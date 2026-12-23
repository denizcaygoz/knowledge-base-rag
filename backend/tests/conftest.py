import os

import psycopg
import pytest
from pydantic import ValidationError

from app.db import temporary_schema
from app.documents import DATA
from app.index import read_folder
from app.settings import Settings


@pytest.fixture
def settings() -> Settings:
    """Settings that never read the local .env file and point at closed ports."""
    return Settings(
        _env_file=None,
        postgres_password="unused",
        postgres_port=1,
        ollama_url="http://ollama.test",
        llm_model="test-model:1b",
        embedding_model="test-embedding:1b",
    )


@pytest.fixture(scope="module")
def database():
    """A connection string for an empty, temporary schema. The real index is never touched.

    Needs a running PostgreSQL. In CI these tests must never be skipped.
    """
    try:
        conninfo = Settings().database_conninfo
        psycopg.connect(conninfo).close()
    except (ValidationError, psycopg.OperationalError):
        if os.environ.get("CI"):
            raise
        pytest.skip("PostgreSQL is not running")
    with temporary_schema(conninfo) as temporary:
        yield temporary


@pytest.fixture(scope="session")
def knowledge_base():
    """The 28 real documents, read and split into chunks. No model checks them here."""
    contents, _ = read_folder(DATA, lambda text: False, {})
    return contents
