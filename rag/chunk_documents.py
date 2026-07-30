# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

CHUNK_SIZE = 700
CHUNK_OVERLAP = 100


@dataclass
class PageText:
    page_number: int
    text: str


@dataclass
class Chunk:
    text: str
    page_number: int | None


def chunk_pages(pages: list[PageText]) -> list[Chunk]:
    """Split each page's text into overlapping chunks, keeping page_number metadata."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks: list[Chunk] = []
    for page in pages:
        if not page.text.strip():
            continue
        for piece in splitter.split_text(page.text):
            chunks.append(Chunk(text=piece, page_number=page.page_number))
    return chunks
