import hashlib

from app.config import CHUNK_OVERLAP, CHUNK_SIZE


def calculate_sha256(content: str | bytes) -> str:
    """Calculate an uppercase SHA-256 hex digest for text or raw bytes."""
    if isinstance(content, str):
        content = content.encode("utf-8")

    return hashlib.sha256(content).hexdigest().upper()


def calculate_text_sha256(text: str) -> str:
    """Calculate an uppercase SHA-256 hex digest for a UTF-8 text chunk."""
    return calculate_sha256(text.encode("utf-8"))


def split_into_chunks(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    overlap_size: int = CHUNK_OVERLAP,
) -> list[str]:
    """
    Split text into overlapping paragraph-aligned chunks.

    Shared by ingestion and retrieval so chunk verification always uses
    the exact same chunking algorithm as ingestion.
    """
    paragraphs = [
        paragraph.strip()
        for paragraph in text.split("\n\n")
        if paragraph.strip()
    ]

    chunks = []
    current_chunk = ""

    for paragraph in paragraphs:
        if len(current_chunk) + len(paragraph) <= chunk_size:
            current_chunk += "\n" + paragraph
        else:
            if current_chunk.strip():
                chunks.append(current_chunk.strip())

            overlap = current_chunk[-overlap_size:] if current_chunk else ""
            current_chunk = overlap + "\n" + paragraph

    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    return chunks
