
import json
from types import SimpleNamespace

from app.services import ollama_service


def test_llm_is_not_called_when_retrieval_finds_nothing(monkeypatch):
    monkeypatch.setattr(
        ollama_service,
        "retrieve_context",
        lambda **kwargs: [],
    )

    def fake_chat(**kwargs):
        raise AssertionError("LLM should not be called")

    monkeypatch.setattr(ollama_service, "chat", fake_chat)

    answer = ollama_service.generate_response("Explain quantum physics")

    assert answer == ollama_service.FALLBACK_RESPONSE


def test_supported_answer_is_returned(monkeypatch):
    fake_chunks = [
        {
            "content": "Customers can track shipped orders in My Orders.",
            "source": "order_tracking.txt",
            "chunk_index": 0,
            "distance": 0.25,
        }
    ]

    monkeypatch.setattr(
        ollama_service,
        "retrieve_context",
        lambda **kwargs: fake_chunks,
    )

    def fake_chat(**kwargs):
        if kwargs.get("format") == "json":
            return SimpleNamespace(
                message=SimpleNamespace(
                    content=json.dumps({
                        "supported": True,
                        "reason": "The answer matches the evidence."
                    })
                )
            )

        return SimpleNamespace(
            message=SimpleNamespace(
                content="You can track shipped orders in My Orders."
            )
        )

    monkeypatch.setattr(ollama_service, "chat", fake_chat)

    answer = ollama_service.generate_response(
        "How do I track my order?"
    )

    assert "My Orders" in answer


def test_unsupported_answer_is_rejected(monkeypatch):
    fake_chunks = [
        {
            "content": "Customers can track shipped orders in My Orders.",
            "source": "order_tracking.txt",
            "chunk_index": 0,
            "distance": 0.25,
        }
    ]

    monkeypatch.setattr(
        ollama_service,
        "retrieve_context",
        lambda **kwargs: fake_chunks,
    )

    def fake_chat(**kwargs):
        if kwargs.get("format") == "json":
            return SimpleNamespace(
                message=SimpleNamespace(
                    content=json.dumps({
                        "supported": False,
                        "reason": "The answer contains an unsupported claim."
                    })
                )
            )

        return SimpleNamespace(
            message=SimpleNamespace(
                content="Your order will arrive tomorrow."
            )
        )

    monkeypatch.setattr(ollama_service, "chat", fake_chat)

    answer = ollama_service.generate_response(
        "When will my order arrive?"
    )

    assert answer == ollama_service.FALLBACK_RESPONSE


def test_verifier_rejects_invalid_json(monkeypatch):
    def fake_chat(**kwargs):
        return SimpleNamespace(
            message=SimpleNamespace(
                content="This answer is supported."
            )
        )

    monkeypatch.setattr(ollama_service, "chat", fake_chat)

    result = ollama_service.verify_response(
        answer="Your order will arrive tomorrow.",
        context="No delivery date is specified."
    )

    assert result is False


def test_verifier_rejects_unsupported_claim(monkeypatch):
    def fake_chat(**kwargs):
        return SimpleNamespace(
            message=SimpleNamespace(
                content=json.dumps({
                    "supported": False,
                    "reason": "No delivery date is available."
                })
            )
        )

    monkeypatch.setattr(ollama_service, "chat", fake_chat)

    result = ollama_service.verify_response(
        answer="Your order will arrive tomorrow.",
        context="No delivery date is specified."
    )

    assert result is False


def test_correct_tracking_answer_is_not_rejected(monkeypatch):
    from app.services import ollama_service

    def fake_chat(**kwargs):
        return SimpleNamespace(
            message=SimpleNamespace(
                content=json.dumps({
                    "supported": True,
                    "reason": "The answer matches the tracking policy."
                })
            )
        )

    monkeypatch.setattr(ollama_service, "chat", fake_chat)

    context = """
    Customers can track their orders through My Orders.
    Tracking information becomes available after shipment.
    Live order-status information is not provided
    through this sample knowledge base.
    """

    answer = (
        "Customers can track their orders through My Orders. "
        "Tracking information becomes available after shipment."
    )

    result = ollama_service.verify_response(
        answer=answer,
        context=context
    )

    assert result is True

