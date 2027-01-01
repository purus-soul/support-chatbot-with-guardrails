import logging
import threading

import chromadb

from app.config import (
    CHROMA_DIR,
    COLLECTION_NAME,
    DOCUMENTS_DIR,
    MAX_DISTANCE,
)
from app.services.chunking import (
    calculate_sha256,
    calculate_source_sha256,
    normalize_source_text,
    split_into_chunks,
)
from app.services.trusted_sources import TRUSTED_SOURCE_HASHES

logger = logging.getLogger(__name__)

_collection_lock = threading.Lock()
_cached_key: tuple[str, str] | None = None
_cached_client = None
_cached_embedding_function = None
_cached_collection = None


def clear_collection_cache() -> None:
    """Reset cached ChromaDB client/collection handles."""
    global _cached_key, _cached_client, _cached_embedding_function, _cached_collection

    with _collection_lock:
        _cached_key = None
        _cached_client = None
        _cached_embedding_function = None
        _cached_collection = None


def verify_retrieved_chunk(document: str, metadata: dict) -> bool:
    """
    Verify that a retrieved chunk:
    1. Comes from an approved source.
    2. Has the approved source hash.
    3. Matches the current source file.
    4. Has a valid chunk hash.
    5. Exactly matches the expected chunk at its recorded index.

    Reject anything that cannot be verified.
    """
    if not isinstance(document, str) or not isinstance(metadata, dict):
        return False

    source = metadata.get("source")

    if not isinstance(source, str):
        return False

    if source not in TRUSTED_SOURCE_HASHES:
        return False

    expected_source_hash = TRUSTED_SOURCE_HASHES[source]

    # Verify the source hash stored in ChromaDB.
    stored_source_hash = metadata.get("source_sha256")

    if stored_source_hash != expected_source_hash:
        return False

    # Validate the chunk index.
    chunk_index = metadata.get("chunk_index")

    if (
        not isinstance(chunk_index, int)
        or isinstance(chunk_index, bool)
        or chunk_index < 0
    ):
        return False

    # Only permit approved files directly inside data/raw.
    source_path = (DOCUMENTS_DIR / source).resolve()

    if source_path.parent != DOCUMENTS_DIR.resolve():
        return False

    if not source_path.is_file():
        return False

    # Read the original bytes and verify the trusted file hash.
    try:
        original_file_bytes = source_path.read_bytes()

        actual_source_hash = calculate_source_sha256(
            original_file_bytes
        )

        if actual_source_hash != expected_source_hash:
            return False

        original_text = normalize_source_text(
            original_file_bytes.decode("utf-8")
        )

    except (OSError, UnicodeDecodeError):
        return False

    # Reconstruct the expected chunks using the shared ingestion algorithm.
    expected_chunks = split_into_chunks(original_text)

    if chunk_index >= len(expected_chunks):
        return False

    expected_chunk = expected_chunks[chunk_index]

    # Verify that the retrieved content is exactly from the source.
    if document != expected_chunk:
        return False

    # Independently verify the stored chunk hash.
    stored_chunk_hash = metadata.get("chunk_sha256")

    if not isinstance(stored_chunk_hash, str):
        return False

    actual_chunk_hash = calculate_sha256(document)

    return actual_chunk_hash == stored_chunk_hash


def get_collection():
    """Return a cached connection to the persistent ChromaDB collection."""
    global _cached_key, _cached_client, _cached_embedding_function, _cached_collection

    cache_key = (str(CHROMA_DIR.resolve()), COLLECTION_NAME)

    with _collection_lock:
        if _cached_collection is not None and _cached_key == cache_key:
            try:
                _cached_collection.count()
                return _cached_collection
            except Exception:  # noqa: BLE001 - reconnect if cached collection fails
                logger.warning("Cached ChromaDB collection unavailable; reconnecting.")
                _cached_collection = None

        _cached_client = chromadb.PersistentClient(
            path=str(CHROMA_DIR)
        )

        _cached_embedding_function = (
            chromadb.utils.embedding_functions.DefaultEmbeddingFunction()
        )

        _cached_collection = _cached_client.get_collection(
            name=COLLECTION_NAME,
            embedding_function=_cached_embedding_function,
        )
        _cached_key = cache_key

        return _cached_collection


def expand_query(query: str) -> list[str]:
    """
    Add a targeted alternative query for order-delivery questions.
    Keep the original customer question unchanged.
    """
    normalized_query = query.lower()

    delivery_terms = (
        "arrive",
        "arrival",
        "delivered",
        "delivery",
        "reach",
        "receive",
    )

    queries = [query]

    if (
        "order" in normalized_query
        and any(term in normalized_query for term in delivery_terms)
    ):
        queries.append(
            "What is the estimated delivery timeline for an order?"
        )

    return queries


def retrieve_context(query: str, n_results: int = 3):
    """
    Retrieve relevant chunks from ChromaDB.

    A chunk is returned only if:
    1. Its source is in the trusted-source registry.
    2. Its stored source hash matches the trusted hash.
    3. The current source file matches the trusted hash.
    4. Its index exists in the reconstructed source chunks.
    5. Its content exactly matches the expected source chunk.
    6. Its stored chunk hash matches its actual content.
    7. Its similarity distance passes the configured threshold.
    """
    if not query or not query.strip():
        raise ValueError("Query cannot be empty.")

    if n_results < 1:
        raise ValueError("n_results must be at least 1.")

    collection = get_collection()
    total_chunks = collection.count()

    if total_chunks == 0:
        return []

    query_variants = expand_query(query)

    # Keep unique chunks and retain their best distance.
    retrieved = {}

    for search_query in query_variants:
        results = collection.query(
            query_texts=[search_query],
            n_results=min(n_results, total_chunks),
            include=[
                "documents",
                "metadatas",
                "distances",
            ],
        )

        documents = results["documents"][0]
        metadatas = results["metadatas"][0]
        distances = results["distances"][0]

        for document, metadata, distance in zip(
            documents,
            metadatas,
            distances,
        ):
            if not verify_retrieved_chunk(document, metadata):
                logger.warning(
                    "Rejected retrieved chunk because integrity verification failed."
                )
                continue

            key = (
                metadata["source"],
                metadata["chunk_index"],
                document,
            )

            if (
                key not in retrieved
                or distance < retrieved[key]["distance"]
            ):
                retrieved[key] = {
                    "content": document,
                    "source": metadata["source"],
                    "chunk_index": metadata["chunk_index"],
                    "distance": distance,
                }

    if not retrieved:
        return []

    ranked_chunks = sorted(
        retrieved.values(),
        key=lambda chunk: chunk["distance"],
    )

    best_distance = ranked_chunks[0]["distance"]

    if best_distance > MAX_DISTANCE:
        logger.info(
            "Retrieval rejected. Best distance: %.4f (max: %.4f)",
            best_distance,
            MAX_DISTANCE,
        )
        return []

    relevant_chunks = [
        chunk
        for chunk in ranked_chunks
        if chunk["distance"] <= MAX_DISTANCE
    ]

    return relevant_chunks[:n_results]
