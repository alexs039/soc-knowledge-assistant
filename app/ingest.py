"""Load documents (PDF, Markdown, text) and split them into overlapping chunks."""

import io
from dataclasses import dataclass, field

from pypdf import PdfReader

ALLOWED_EXTENSIONS = {".pdf", ".md", ".txt"}


@dataclass
class Chunk:
    text: str
    source: str
    index: int
    metadata: dict = field(default_factory=dict)


def extract_text(filename: str, content: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    if name.endswith((".md", ".txt")):
        return content.decode("utf-8", errors="replace")
    raise ValueError(f"Unsupported file type: {filename}")


def split_text(text: str, chunk_size: int = 800, overlap: int = 150) -> list[str]:
    """Paragraph-aware splitter: packs paragraphs into chunks, keeps an overlap
    between consecutive chunks so context is not lost at the boundaries."""
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    pieces: list[str] = []
    for p in paragraphs:  # cut paragraphs that are longer than a chunk
        while len(p) > chunk_size:
            cut = p.rfind(" ", 0, chunk_size)
            cut = cut if cut > 0 else chunk_size
            pieces.append(p[:cut].strip())
            p = p[cut:].strip()
        if p:
            pieces.append(p)

    chunks: list[str] = []
    current = ""
    for piece in pieces:
        candidate = f"{current}\n\n{piece}" if current else piece
        if len(candidate) <= chunk_size:
            current = candidate
            continue
        chunks.append(current)
        tail = current[-overlap:]
        space = tail.find(" ")
        tail = tail[space + 1 :] if space != -1 else tail
        current = f"{tail}\n\n{piece}" if len(tail) + len(piece) + 2 <= chunk_size else piece
    if current:
        chunks.append(current)
    return chunks


def load_and_split(filename: str, content: bytes, chunk_size: int, overlap: int) -> list[Chunk]:
    text = extract_text(filename, content)
    return [
        Chunk(text=t, source=filename, index=i)
        for i, t in enumerate(split_text(text, chunk_size, overlap))
    ]
