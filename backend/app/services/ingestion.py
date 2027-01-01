import logging

import chromadb

from app.config import (
    CHROMA_DIR,
    COLLECTION_NAME,
    DOCUMENTS_DIR,
)
from app.services.chunking import (
    calculate_source_sha256,
    calculate_text_sha256,
    normalize_source_text,
    split_into_chunks,
)
from app.services.trusted_sources import TRUSTED_SOURCE_HASHES

logger = logging.getLogger(__name__)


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
        text = normalize_source_text(file_bytes.decode("utf-8"))

        if not text.strip():
            raise ValueError(
                f"Empty document detected: {filename}"
            )

        actual_hash = calculate_source_sha256(file_bytes)
        expected_hash = TRUSTED_SOURCE_HASHES[filename]

        if actual_hash != expected_hash:
            raise ValueError(
                f"SHA-256 verification failed for {filename}. "
                "The document may have been modified."
            )

        documents.append({
            "filename": filename,
            "text": text,
            "sha256": actual_hash,
        })

        logger.info("Trusted source verified: %s", filename)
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


def prune_stale_chunks(collection, valid_ids: set[str]) -> int:
    """Remove obsolete chunk IDs not present in the latest verified ingestion."""
    existing = collection.get(include=[])
    existing_ids = set(existing.get("ids") or [])
    stale_ids = sorted(existing_ids - valid_ids)

    if stale_ids:
        collection.delete(ids=stale_ids)
        logger.info("Pruned %d stale chunk(s) from collection.", len(stale_ids))

    return len(stale_ids)


def ingest_documents():
    """Verify, chunk, embed and store trusted documents."""
    print("Loading and verifying trusted documents...")

    documents = load_documents()

    client = chromadb.PersistentClient(
        path=str(CHROMA_DIR)
    )

    embedding_function = (
        chromadb.utils.embedding_functions.DefaultEmbeddingFunction()
    )

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
        embedding_function=embedding_function,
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
                "chunk_sha256": chunk_hash,
            })

    print(
        f"Creating embeddings for {len(all_chunks)} chunks..."
    )

    collection.upsert(
        ids=all_ids,
        documents=all_chunks,
        metadatas=all_metadata,
    )

    pruned_count = prune_stale_chunks(collection, set(all_ids))

    print("\nIngestion completed successfully!")
    print(f"Approved documents: {len(documents)}")
    print(f"Chunks stored: {len(all_chunks)}")
    if pruned_count:
        print(f"Stale chunks pruned: {pruned_count}")
    print(f"Database location: {CHROMA_DIR}")


if __name__ == "__main__":
    ingest_documents()
