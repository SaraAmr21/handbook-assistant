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
