"""Load documents (PDF, Markdown, text) and split them into chunks.

Markdown files are split section by section (on # / ## / ### headings) so a
chunk never mixes two sections. Every chunk starts with a context header
(document title > section title) so the embedding "knows" what the chunk is
about, even when the body alone is ambiguous. This is called contextual
chunking.
"""

import io
import re
from dataclasses import dataclass, field

from pypdf import PdfReader

ALLOWED_EXTENSIONS = {".pdf", ".md", ".txt"}
HEADING = re.compile(r"^(#{1,3})\s+(.+?)\s*$")


@dataclass
class Chunk:
    text: str
    source: str
    index: int
    section: str = ""
    metadata: dict = field(default_factory=dict)


@dataclass
class Section:
    path: list[str]  # e.g. ["Procédure : escalade", "Délais de prise en charge"]
    body: str


def extract_text(filename: str, content: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    if name.endswith((".md", ".txt")):
        return content.decode("utf-8", errors="replace")
    raise ValueError(f"Unsupported file type: {filename}")


def split_markdown_sections(text: str) -> list[Section]:
    """Cut a Markdown text at each heading and remember the heading path."""
    sections: list[Section] = []
    path: list[str] = []
    lines: list[str] = []

    def flush():
        body = "\n".join(lines).strip()
        if body:
            sections.append(Section(path=list(path), body=body))
        lines.clear()

    for line in text.splitlines():
        match = HEADING.match(line)
        if match:
            flush()
            level = len(match.group(1))
            path[:] = path[: level - 1] + [match.group(2)]
        else:
            lines.append(line)
    flush()
    return sections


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

    if filename.lower().endswith(".md"):
        sections = split_markdown_sections(text)
    else:  # PDF and plain text have no reliable headings
        sections = [Section(path=[], body=text)]

    # The H1 is the document title: keep it in the header, not as a section
    title = sections[0].path[0] if sections and sections[0].path else filename

    chunks: list[Chunk] = []
    for section in sections:
        section_path = [p for p in section.path if p != title]
        section_name = " > ".join(section_path)
        header = f"{title} > {section_name}" if section_name else title
        for body in split_text(section.body, chunk_size, overlap):
            chunks.append(
                Chunk(
                    text=f"[{header}]\n{body}",
                    source=filename,
                    index=len(chunks),
                    section=section_name,
                )
            )
    return chunks
