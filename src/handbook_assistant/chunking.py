"""Split handbook pages into small, searchable chunks."""

from dataclasses import dataclass

VALID_ROLES = {"everyone", "hr"}


@dataclass
class Chunk:
    source: str  
    heading: str  
    role: str  
    text: str 


def chunk_document(text: str, source: str) -> list[Chunk]:
    """Return one chunk for each "## " section of a page."""
    role = None  # no default: a page must say who may read it
    heading = None  
    body: list[str] = []  
    chunks: list[Chunk] = []

    def save_section() -> None:
        content = "\n".join(body).strip()
        if heading and content:  
            chunks.append(Chunk(source, heading, role, content))

    lines = text.splitlines()

    if lines and lines[0] == "---":
        if "---" not in lines[1:]:
            raise ValueError(f"{source}: the top '---' block is never closed")
        end = lines.index("---", 1)
        for line in lines[1:end]:
            if line.startswith("role:"):
                role = line.removeprefix("role:").strip()
        lines = lines[end + 1 :]

    # Fail closed: if we can't tell who may read a page, don't load it.
    if role not in VALID_ROLES:
        raise ValueError(f"{source}: role must be one of {sorted(VALID_ROLES)}, got {role!r}")

    for line in lines:
        if line.startswith("## "):
            save_section()  
            heading = line.removeprefix("## ").strip()
            body = []
        elif heading:
            body.append(line)

    save_section()  
    return chunks
