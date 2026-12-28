"""Store handbook chunks and their vectors in Postgres, and search them there."""

import os

import psycopg
from fastembed import TextEmbedding
from pgvector.psycopg import register_vector

from handbook_assistant.chunking import Chunk
from handbook_assistant.search import load_chunks

MODEL_NAME = "BAAI/bge-small-en-v1.5"  


def connect() -> psycopg.Connection:
    """Open a connection that understands the vector type."""
    conn = psycopg.connect(os.environ["DATABASE_URL"])
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)  
    return conn


def create_table(conn: psycopg.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS chunks (
            id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            source    text NOT NULL,
            heading   text NOT NULL,
            role      text NOT NULL,
            text      text NOT NULL,
            embedding vector(384) NOT NULL
        )
    """)


def ingest(conn: psycopg.Connection, chunks: list[Chunk], model: TextEmbedding) -> None:
    """Replace the table's contents with these chunks."""
    vectors = model.embed([f"{c.heading}\n{c.text}" for c in chunks])
    rows = [
        (c.source, c.heading, c.role, c.text, v) for c, v in zip(chunks, vectors)
    ]

    with conn.transaction(), conn.cursor() as cur:
        cur.execute("DELETE FROM chunks")
        cur.executemany(
            "INSERT INTO chunks (source, heading, role, text, embedding) "
            "VALUES (%s, %s, %s, %s, %s)",
            rows,
        )


def search(
    conn: psycopg.Connection,
    question: str,
    model: TextEmbedding,
    role: str,
    limit: int = 3,
) -> list[tuple[float, Chunk]]:
    """Return the best (score, chunk) pairs among those this role may see."""
    query = list(model.query_embed(question))[0]

    rows = conn.execute(
        """
        SELECT 1 - (embedding <=> %s), source, heading, role, text
        FROM chunks
        WHERE role = 'everyone' OR %s = 'hr'
        ORDER BY embedding <=> %s
        LIMIT %s
        """,
        (query, role, query, limit),
    ).fetchall()

    return [(score, Chunk(*fields)) for score, *fields in rows]

def keyword_search(conn, question: str, role: str, limit: int = 10) -> list[Chunk]:
    """Return the chunks sharing words with the question, best first."""
    rows = conn.execute(
        """
        WITH q AS (
            SELECT replace(plainto_tsquery('english', %s)::text, '&', '|')::tsquery AS query
        )
        SELECT source, heading, role, text
        FROM chunks, q
        WHERE (role = 'everyone' OR %s = 'hr')
          AND to_tsvector('english', heading || ' ' || text) @@ query
        ORDER BY ts_rank_cd(to_tsvector('english', heading || ' ' || text), query) DESC
        LIMIT %s
        """,
        (question, role, limit),
    ).fetchall()
    return [Chunk(*row) for row in rows]


def fuse(rankings: list[list[tuple]], k: int = 60) -> list[tuple]:
    """Merge several rankings with reciprocal rank fusion, best key first."""
    totals: dict[tuple, float] = {}
    for ranking in rankings:
        for position, key in enumerate(ranking, start=1):
            totals[key] = totals.get(key, 0.0) + 1 / (k + position)
    return sorted(totals, key=totals.get, reverse=True)


def hybrid_search(
    conn: psycopg.Connection,
    question: str,
    model: TextEmbedding,
    role: str,
    limit: int = 3,
) -> list[Chunk]:
    """Combine meaning search and keyword search into one list of chunks."""
    by_meaning = [chunk for _, chunk in search(conn, question, model, role, limit=10)]
    by_words = keyword_search(conn, question, role, limit=10)

    # A Chunk can't be a dictionary key, so identify each by (source, heading).
    found = {(c.source, c.heading): c for c in by_meaning + by_words}
    ranked = fuse(
        [[(c.source, c.heading) for c in results] for results in (by_meaning, by_words)]
    )
    return [found[key] for key in ranked[:limit]]


if __name__ == "__main__":
    model = TextEmbedding(MODEL_NAME)
    with connect() as conn:
        create_table(conn)
        chunks = load_chunks("data")
        ingest(conn, chunks, model)
        print(f"Stored {len(chunks)} chunks")

        question = "What is the salary for band C?"
        for role in ("everyone", "hr"):
            print(f"\n{question} [{role}]")
            for score, chunk in search(conn, question, model, role):
                print(f"  {score:.2f}  {chunk.source} > {chunk.heading}")
