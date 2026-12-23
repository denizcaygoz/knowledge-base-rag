import psycopg
import pytest

from app.db import apply_schema, vector_extension_version

pytestmark = pytest.mark.database


def test_schema_can_be_applied_twice(database):
    apply_schema(database)
    assert vector_extension_version(database) is not None


def test_cosine_distance_orders_vectors_by_direction(database):
    with psycopg.connect(database) as connection:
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
