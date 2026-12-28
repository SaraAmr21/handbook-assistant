import numpy as np

from handbook_assistant.chunking import Chunk
from handbook_assistant.search import search


class FakeModel:
    """Stands in for the embedding model: fast, offline and predictable."""

    def embed(self, texts):
        return (np.array([1.0, 0.0]) for _ in texts)

    def query_embed(self, question):
        return iter([np.array([1.0, 0.0])])


CHUNKS = [
    Chunk("leave.md", "Annual leave", "everyone", "25 days."),
    Chunk("salaries.md", "Salary bands", "hr", "Band C is 45,000 to 58,000."),
]


def roles_returned(role):
    # The limit covers every chunk, so only the role filter can leave one out.
    results = search("What is band C?", CHUNKS, FakeModel(), role, limit=len(CHUNKS))
    return [chunk.role for _, chunk in results]


def test_everyone_never_sees_hr_chunks():
    assert roles_returned("everyone") == ["everyone"]


def test_hr_sees_both():
    assert sorted(roles_returned("hr")) == ["everyone", "hr"]


def test_unknown_role_gets_no_hr_chunks():
    assert roles_returned("intern") == ["everyone"]
