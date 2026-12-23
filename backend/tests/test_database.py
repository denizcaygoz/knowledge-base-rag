"""These tests run against a real PostgreSQL. In CI they must never be skipped."""

import os

import psycopg
import pytest
from pydantic import ValidationError

from app.db import apply_schema, vector_extension_version
from app.settings import Settings

pytestmark = pytest.mark.database


@pytest.fixture(scope="module")
def conninfo() -> str:
    try:
        conninfo = Settings().database_conninfo
        psycopg.connect(conninfo).close()
    except (ValidationError, psycopg.OperationalError):
        if os.environ.get("CI"):
            raise
        pytest.skip("PostgreSQL is not running")
    return conninfo


def test_schema_can_be_applied_twice(conninfo):
    apply_schema(conninfo)
    apply_schema(conninfo)
    assert vector_extension_version(conninfo) is not None


def test_cosine_distance_orders_vectors_by_direction(conninfo):
    apply_schema(conninfo)
    with psycopg.connect(conninfo) as connection:
        rows = connection.execute(
            """
            SELECT name FROM (VALUES
                ('opposite', '[-1,0]'::vector),
                ('same direction', '[5,0]'::vector),
                ('right angle', '[0,1]'::vector)
            ) AS v(name, embedding)
            ORDER BY embedding <=> '[1,0]'::vector
            """
        ).fetchall()
    assert [name for (name,) in rows] == ["same direction", "right angle", "opposite"]
