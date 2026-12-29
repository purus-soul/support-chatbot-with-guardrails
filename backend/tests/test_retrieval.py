
from app.services import retrieval


class FakeCollection:
    def __init__(self, distances):
        self.distances = distances

    def count(self):
        return len(self.distances)

    def query(self, **kwargs):
        return {
            "documents": [
                [f"Test document {i}" for i in range(len(self.distances))]
            ],
            "metadatas": [
                [
                    {"source": f"doc{i}.txt", "chunk_index": i}
                    for i in range(len(self.distances))
                ]
            ],
            "distances": [self.distances],
        }


def test_relevant_query_returns_chunks(monkeypatch):
    monkeypatch.setattr(
        retrieval,
        "get_collection",
        lambda: FakeCollection([0.25, 0.45, 0.80]),
    )

    results = retrieval.retrieve_context("track my order")

    assert len(results) == 2
    assert results[0]["source"] == "doc0.txt"


def test_unrelated_query_returns_no_chunks(monkeypatch):
    monkeypatch.setattr(
        retrieval,
        "get_collection",
        lambda: FakeCollection([0.90, 0.95]),
    )

    results = retrieval.retrieve_context("explain quantum physics")

    assert results == []


def test_empty_query_is_rejected():
    import pytest

    with pytest.raises(ValueError, match="Query cannot be empty"):
        retrieval.retrieve_context("   ")


def test_zero_results_is_rejected():
    import pytest

    with pytest.raises(ValueError, match="n_results must be at least 1"):
        retrieval.retrieve_context("track my order", n_results=0)
