import os

import numpy as np
import pytest

from handbook_assistant.chunking import Chunk
from handbook_assistant.store import connect, ingest, keyword_search, search

pytestmark = pytest.mark.skipif(
    "DATABASE_URL" not in os.environ, reason="needs a database"
)


class FakeModel:
    def embed(self, texts):
        return [np.ones(384) for _ in texts]

    def query_embed(self, question):
        return iter([np.ones(384)])


CHUNKS = [
    Chunk("leave.md", "Annual leave", "everyone", "Band of days off."),
    Chunk("salaries.md", "Salary bands", "hr", "Band C salary."),
]


@pytest.fixture
def conn():
    connection = connect()
    # A temporary table hides the real "chunks" table from this connection only.
    connection.execute(
        "CREATE TEMP TABLE chunks (source text, heading text, role text, "
        "text text, embedding vector(384)) ON COMMIT DROP"
    )
    ingest(connection, CHUNKS, FakeModel())
    yield connection
    connection.rollback()  # throw everything away
    connection.close()


def roles(chunks):
    return sorted(chunk.role for chunk in chunks)


def test_vector_search_respects_roles(conn):
    for role, expected in [("everyone", ["everyone"]), ("hr", ["everyone", "hr"])]:
        results = search(conn, "band", FakeModel(), role, limit=10)
        assert roles(chunk for _, chunk in results) == expected


def test_keyword_search_respects_roles(conn):
    assert roles(keyword_search(conn, "band salary", "everyone")) == ["everyone"]
    assert roles(keyword_search(conn, "band salary", "hr")) == ["everyone", "hr"]
