from handbook_assistant.chunking import chunk_document

def test_splits_by_heading():
    text = "---\nrole: hr\n---\n# Pay\n\n## Bands\nA to E.\n\n## Reviews\nYearly.\n"
    chunks = chunk_document(text, source="pay.md")

    assert [c.heading for c in chunks] == ["Bands", "Reviews"]
    assert chunks[0].text == "A to E."
    assert chunks[0].role == "hr"
    assert chunks[0].source == "pay.md"