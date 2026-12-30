import pytest

from app.services import retrieval
from app.services.trusted_sources import TRUSTED_SOURCE_HASHES


class FakeCollection:
    def __init__(self, distances):
        self.distances = distances

    def count(self):
        return len(self.distances)

    def query(self, **kwargs):
        documents = [
            f"Test document {i}"
            for i in range(len(self.distances))
        ]

        metadatas = []

        for i, document in enumerate(documents):
            metadatas.append({
                "source": "company_info.txt",
                "chunk_index": i,
                "source_sha256": TRUSTED_SOURCE_HASHES[
                    "company_info.txt"
                ],
                "chunk_sha256": retrieval.calculate_sha256(
                    document
                ),
            })

        return {
            "documents": [documents],
            "metadatas": [metadatas],
            "distances": [self.distances],
        }


def test_relevant_query_returns_chunks(monkeypatch):
    monkeypatch.setattr(
        retrieval,
        "get_collection",
        lambda: FakeCollection([0.25, 0.45, 0.80]),
    )

    # Isolate similarity ranking from source-integrity verification.
    monkeypatch.setattr(
        retrieval,
        "verify_retrieved_chunk",
        lambda document, metadata: True,
    )

    results = retrieval.retrieve_context("track my order")

    assert len(results) == 2
    assert results[0]["source"] == "company_info.txt"
    assert results[0]["distance"] == 0.25
    assert results[1]["distance"] == 0.45


def test_unrelated_query_returns_no_chunks(monkeypatch):
    monkeypatch.setattr(
        retrieval,
        "get_collection",
        lambda: FakeCollection([0.90, 0.95]),
    )

    monkeypatch.setattr(
        retrieval,
        "verify_retrieved_chunk",
        lambda document, metadata: True,
    )

    results = retrieval.retrieve_context("explain quantum physics")

    assert results == []


def test_expand_query_adds_delivery_variant():
    expanded = retrieval.expand_query("When will my order arrive?")
    assert len(expanded) == 2
    assert expanded[0] == "When will my order arrive?"
    assert "delivery timeline" in expanded[1].lower()

    unchanged = retrieval.expand_query("What payment methods do you accept?")
    assert unchanged == ["What payment methods do you accept?"]


def test_retrieve_context_deduplicates_and_keeps_best_distance(monkeypatch):
    distances_by_query = iter([
        [0.45],
        [0.20],
    ])

    class MultiQueryCollection:
        def count(self):
            return 1

        def query(self, **kwargs):
            distance = next(distances_by_query)
            doc = "Delivery timeline is not specified."
            return {
                "documents": [[doc]],
                "metadatas": [[{
                    "source": "shipping_policy.txt",
                    "chunk_index": 0,
                    "source_sha256": TRUSTED_SOURCE_HASHES["shipping_policy.txt"],
                    "chunk_sha256": retrieval.calculate_sha256(doc),
                }]],
                "distances": [distance],
            }

    monkeypatch.setattr(retrieval, "get_collection", lambda: MultiQueryCollection())
    monkeypatch.setattr(retrieval, "verify_retrieved_chunk", lambda doc, meta: True)

    results = retrieval.retrieve_context("When will my order arrive?")

    assert len(results) == 1
    assert results[0]["distance"] == 0.20


def test_empty_query_is_rejected():
    with pytest.raises(ValueError, match="Query cannot be empty"):
        retrieval.retrieve_context("   ")


def test_zero_results_is_rejected():
    with pytest.raises(
        ValueError,
        match="n_results must be at least 1",
    ):
        retrieval.retrieve_context(
            "track my order",
            n_results=0,
        )
