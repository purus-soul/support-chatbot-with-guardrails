
from pathlib import Path
import chromadb

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CHROMA_DIR = PROJECT_ROOT / "data" / "chroma"
COLLECTION_NAME = "support_knowledge"

# Experimental threshold based on our retrieval tests.
# Lower cosine distance means greater similarity.
MAX_DISTANCE = 0.65


def get_collection():
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    embedding_function = chromadb.utils.embedding_functions.DefaultEmbeddingFunction()

    collection = client.get_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_function
    )
    return collection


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
        "receive"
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
    if not query or not query.strip():
        raise ValueError("Query cannot be empty.")

    if n_results < 1:
        raise ValueError("n_results must be at least 1.")

    collection = get_collection()
    total_chunks = collection.count()

    if total_chunks == 0:
        return []

    query_variants = expand_query(query)

    # Store unique chunks and retain their best distance.
    retrieved = {}

    for search_query in query_variants:
        results = collection.query(
            query_texts=[search_query],
            n_results=min(n_results, total_chunks),
            include=["documents", "metadatas", "distances"]
        )

        documents = results["documents"][0]
        metadatas = results["metadatas"][0]
        distances = results["distances"][0]

        for document, metadata, distance in zip(
            documents, metadatas, distances
        ):
            key = (
                metadata.get("source", "Unknown"),
                metadata.get("chunk_index", -1),
                document
            )

            if key not in retrieved or distance < retrieved[key]["distance"]:
                retrieved[key] = {
                    "content": document,
                    "source": metadata.get("source", "Unknown"),
                    "chunk_index": metadata.get("chunk_index", -1),
                    "distance": distance
                }

    if not retrieved:
        return []

    ranked_chunks = sorted(
        retrieved.values(),
        key=lambda chunk: chunk["distance"]
    )

    best_distance = ranked_chunks[0]["distance"]

    if best_distance > MAX_DISTANCE:
        print(f"Retrieval rejected. Best distance: {best_distance:.4f}")
        return []

    # Keep only chunks that satisfy the original threshold.
    relevant_chunks = [
        chunk for chunk in ranked_chunks
        if chunk["distance"] <= MAX_DISTANCE
    ]

    return relevant_chunks[:n_results]
