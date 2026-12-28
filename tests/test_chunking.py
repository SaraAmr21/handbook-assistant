import pytest

from handbook_assistant.chunking import chunk_document

def test_splits_by_heading():
    text = "---\nrole: hr\n---\n# Pay\n\n## Bands\nA to E.\n\n## Reviews\nYearly.\n"
    chunks = chunk_document(text, source="pay.md")

    assert [c.heading for c in chunks] == ["Bands", "Reviews"]
    assert chunks[0].text == "A to E."
    assert chunks[0].role == "hr"
    assert chunks[0].source == "pay.md"


@pytest.mark.parametrize(
    "top",
    [
        "",  # no block at all
        "---\ntitle: Pay\n---\n",  # block without a role
        "---\nrole:\n---\n",  # empty role
        "---\nrole: hrr\n---\n",  # misspelled role
        "---\nrole: hr\n",  # block never closed
    ],
)
def test_page_without_a_clear_role_is_rejected(top):
    # The error must name the file, so it is easy to fix.
    with pytest.raises(ValueError, match="pay.md"):
        chunk_document(top + "## Bands\nA to E.\n", source="pay.md")
