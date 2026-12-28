"""Find the handbook chunks whose meaning is closest to a question."""

from pathlib import Path

import numpy as np
from fastembed import TextEmbedding

from handbook_assistant.chunking import Chunk, chunk_document


def load_chunks(folder: str) -> list[Chunk]:
    """Chunk every .md file in the folder into one list."""
    chunks = []
    for path in sorted(Path(folder).glob("*.md")):
        chunks.extend(chunk_document(path.read_text(encoding="utf-8"), path.name))
    return chunks


def similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Cosine similarity: close to 1 means the two vectors point the same way."""
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))


def search(
    question: str,
    chunks: list[Chunk],
    model: TextEmbedding,
    role: str,
    limit: int = 3,
) -> list[tuple[float, Chunk]]:
    """Return the best (score, chunk) pairs among those this role may see."""
    allowed = [c for c in chunks if role == "hr" or c.role == "everyone"]

    vectors = model.embed([f"{c.heading}\n{c.text}" for c in allowed])
    query = list(model.query_embed(question))[0]

    scored = [(similarity(query, v), c) for v, c in zip(vectors, allowed)]
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return scored[:limit]


if __name__ == "__main__":
    model = TextEmbedding("BAAI/bge-small-en-v1.5")
    chunks = load_chunks("data")
    for score, chunk in search("How much holiday do I get?", chunks, model, "everyone"):
        print(f"{score:.2f}  {chunk.source} > {chunk.heading}")
