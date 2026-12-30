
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
                )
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
    # Integrity verification will be tested separately.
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


def test_empty_query_is_rejected():
    import pytest

    with pytest.raises(ValueError, match="Query cannot be empty"):
        retrieval.retrieve_context("   ")


def test_zero_results_is_rejected():
    import pytest

    with pytest.raises(
        ValueError,
        match="n_results must be at least 1"
    ):
        retrieval.retrieve_context(
            "track my order",
            n_results=0
        )
