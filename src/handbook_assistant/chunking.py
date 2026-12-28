"""Split handbook pages into small, searchable chunks."""

from dataclasses import dataclass


@dataclass
class Chunk:
    source: str  
    heading: str  
    role: str  
    text: str 


def chunk_document(text: str, source: str) -> list[Chunk]:
    """Return one chunk for each "## " section of a page."""
    role = "everyone"
    heading = None  
    body: list[str] = []  
    chunks: list[Chunk] = []

    def save_section() -> None:
        content = "\n".join(body).strip()
        if heading and content:  
            chunks.append(Chunk(source, heading, role, content))

    lines = text.splitlines()

    if lines and lines[0] == "---":
        end = lines.index("---", 1)
        for line in lines[1:end]:
            if line.startswith("role:"):
                role = line.removeprefix("role:").strip()
        lines = lines[end + 1 :]

    for line in lines:
        if line.startswith("## "):
            save_section()  
            heading = line.removeprefix("## ").strip()
            body = []
        elif heading:
            body.append(line)

    save_section()  
    return chunks
