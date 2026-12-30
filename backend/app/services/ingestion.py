
from pathlib import Path
import hashlib

import chromadb

from app.services.trusted_sources import TRUSTED_SOURCE_HASHES


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DOCUMENTS_DIR = PROJECT_ROOT / "data" / "raw"
CHROMA_DIR = PROJECT_ROOT / "data" / "chroma"

COLLECTION_NAME = "support_knowledge"


def calculate_sha256(content: bytes) -> str:
    """Calculate SHA-256 from original file bytes."""
    return hashlib.sha256(content).hexdigest().upper()


def calculate_text_sha256(text: str) -> str:
    """Calculate SHA-256 for a text chunk."""
    return hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest().upper()


def load_documents():
    """Load only approved documents with matching SHA-256 hashes."""

    documents = []

    if not DOCUMENTS_DIR.exists():
        raise FileNotFoundError(
            f"Knowledge base folder not found: {DOCUMENTS_DIR}"
        )

    for file_path in sorted(DOCUMENTS_DIR.glob("*.txt")):
        filename = file_path.name

        if filename not in TRUSTED_SOURCE_HASHES:
            raise ValueError(
                f"Untrusted document detected: {filename}"
            )

        file_bytes = file_path.read_bytes()
        text = file_bytes.decode("utf-8")

        if not text.strip():
            raise ValueError(
                f"Empty document detected: {filename}"
            )

        actual_hash = calculate_sha256(file_bytes)
        expected_hash = TRUSTED_SOURCE_HASHES[filename]

        if actual_hash != expected_hash:
            raise ValueError(
                f"SHA-256 verification failed for {filename}. "
                "The document may have been modified."
            )

        documents.append({
            "filename": filename,
            "text": text,
            "sha256": actual_hash
        })

        print(f"[TRUSTED] {filename}")

    if not documents:
        raise ValueError(
            f"No approved .txt documents found in {DOCUMENTS_DIR}"
        )

    loaded_filenames = {
        document["filename"]
        for document in documents
    }

    missing_files = (
        set(TRUSTED_SOURCE_HASHES.keys()) - loaded_filenames
    )

    if missing_files:
        raise ValueError(
            "Approved documents are missing: "
            + ", ".join(sorted(missing_files))
        )

    return documents


def split_into_chunks(text: str, chunk_size: int = 600):
    """Split text into smaller overlapping chunks."""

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

            overlap = current_chunk[-100:] if current_chunk else ""
            current_chunk = overlap + "\n" + paragraph

    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    return chunks


def ingest_documents():
    """Verify, chunk, embed and store trusted documents."""

    print("Loading and verifying trusted documents...")

    documents = load_documents()

    client = chromadb.PersistentClient(
        path=str(CHROMA_DIR)
    )

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"}
    )

    all_chunks = []
    all_ids = []
    all_metadata = []

    for document in documents:
        filename = document["filename"]
        source_hash = document["sha256"]

        chunks = split_into_chunks(document["text"])

        for index, chunk in enumerate(chunks):
            chunk_hash = calculate_text_sha256(chunk)

            all_chunks.append(chunk)
            all_ids.append(f"{filename}_{index}")

            all_metadata.append({
                "source": filename,
                "chunk_index": index,
                "source_sha256": source_hash,
                "chunk_sha256": chunk_hash
            })

    print(
        f"Creating embeddings for {len(all_chunks)} chunks..."
    )

    collection.upsert(
        ids=all_ids,
        documents=all_chunks,
        metadatas=all_metadata
    )

    print("\nIngestion completed successfully!")
    print(f"Approved documents: {len(documents)}")
    print(f"Chunks stored: {len(all_chunks)}")
    print(f"Database location: {CHROMA_DIR}")


if __name__ == "__main__":
    ingest_documents()
