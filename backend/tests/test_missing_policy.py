from app.services import ollama_service
from app.services.ollama_service import (
    answer_known_return_policy,
    answer_known_unavailable_delivery_time,
    answer_known_unavailable_policy,
)


def test_delivery_question_with_missing_timeline():
    question = "When will my order arrive?"

    context = """
    The exact shipping charges, estimated delivery timelines
    and delivery guarantees are not specified in the current
    sample policy.
    """

    answer = answer_known_unavailable_delivery_time(
        question,
        context,
    )

    assert answer is not None
    assert "not specified" in answer.lower()


def test_shipping_charges_unavailable_rule():
    question = "What are the shipping charges?"
    chunks = [
        {
            "source": "shipping_policy.txt",
            "content": (
                "The exact shipping charges, estimated delivery timelines "
                "and delivery guarantees are not specified in the current sample policy."
            ),
            "chunk_index": 0,
            "distance": 0.2,
        }
    ]

    answer = answer_known_unavailable_policy(
        question,
        ollama_service.build_context(chunks),
        retrieved_chunks=chunks,
    )

    assert answer is not None
    assert "shipping charges are not specified" in answer.lower()


def test_cross_document_unavailable_phrase_does_not_false_positive():
    question = "What are the shipping charges?"
    chunks = [
        {
            "source": "shipping_policy.txt",
            "content": "Shipping charges vary by order.",
            "chunk_index": 0,
            "distance": 0.2,
        },
        {
            "source": "order_tracking.txt",
            "content": "Tracking information is not available before shipment.",
            "chunk_index": 0,
            "distance": 0.3,
        },
    ]

    answer = answer_known_unavailable_policy(
        question,
        ollama_service.build_context(chunks),
        retrieved_chunks=chunks,
    )

    assert answer is None


def test_support_phone_and_live_chat_unavailable_rule():
    chunks = [
        {
            "source": "customer_support.txt",
            "content": (
                "The sample knowledge base does not specify a customer support "
                "phone number or a separate live-chat service."
            ),
            "chunk_index": 0,
            "distance": 0.2,
        }
    ]

    answer = answer_known_unavailable_policy(
        "What is your customer support phone number?",
        ollama_service.build_context(chunks),
        retrieved_chunks=chunks,
    )

    assert answer is not None
    assert "phone number" in answer.lower()
    assert "support@techstore.example" in answer


def test_return_pickup_unavailable_rule_takes_precedence():
    chunks = [
        {
            "source": "returns_policy.txt",
            "content": (
                "Customers can return eligible products within 7 days of delivery. "
                "Products must be unused and in their original packaging. "
                "Certain clearance products are not eligible for returns. "
                "The sample policy does not specify the return pickup procedure."
            ),
            "chunk_index": 0,
            "distance": 0.2,
        }
    ]
    context = ollama_service.build_context(chunks)
    question = "What is the return pickup procedure?"

    assert answer_known_return_policy(question, context, retrieved_chunks=chunks) is None
    answer = answer_known_unavailable_policy(question, context, retrieved_chunks=chunks)
    assert answer is not None
    assert "pickup procedure is not specified" in answer.lower()


def test_refund_inspection_duration_unavailable_rule():
    chunks = [
        {
            "source": "refund_policy.txt",
            "content": (
                "Refunds are processed within 5 to 7 business days after the returned "
                "product passes inspection. The sample policy does not specify the "
                "inspection duration."
            ),
            "chunk_index": 0,
            "distance": 0.2,
        }
    ]

    answer = answer_known_unavailable_policy(
        "How long does the refund inspection take?",
        ollama_service.build_context(chunks),
        retrieved_chunks=chunks,
    )

    assert answer is not None
    assert "inspection duration" in answer.lower()


def test_payment_processing_time_unavailable_rule():
    chunks = [
        {
            "source": "payment_policy.txt",
            "content": (
                "The sample policy does not specify payment gateway processing "
                "times, failed payment resolution procedures or additional "
                "payment charges."
            ),
            "chunk_index": 0,
            "distance": 0.2,
        }
    ]

    answer = answer_known_unavailable_policy(
        "What is the payment gateway processing time?",
        ollama_service.build_context(chunks),
        retrieved_chunks=chunks,
    )

    assert answer is not None
    assert "processing times are not specified" in answer.lower()


def test_delivery_question_without_policy_evidence():
    question = "When will my order arrive?"
    context = "Customers can track orders through My Orders."

    answer = answer_known_unavailable_delivery_time(
        question,
        context,
    )

    assert answer is None


def test_unrelated_question_does_not_trigger_delivery_rule():
    question = "How can I contact customer support?"

    context = """
    Estimated delivery timelines are not specified.
    """

    answer = answer_known_unavailable_delivery_time(
        question,
        context,
    )

    assert answer is None


def test_delivery_question_without_order_reference():
    question = "When will the package arrive?"

    context = """
    Estimated delivery timelines are not specified.
    """

    answer = answer_known_unavailable_delivery_time(
        question,
        context,
    )

    assert answer is None


def test_return_question_with_verified_policy():
    question = "Can I return a product after 5 days?"

    context = """
    Source: returns_policy.txt
    Eligible products can be returned within 7 days of delivery.
    Products must be unused and in their original packaging.
    Certain clearance products are not eligible.
    """

    answer = answer_known_return_policy(question, context)

    assert answer is not None
    assert "7 days" in answer
    assert "5 days" in answer
    assert "within the 7-day return window" in answer
    assert "unused" in answer
    assert "original packaging" in answer
    assert "certain clearance products" in answer.lower()


def test_generic_return_question_does_not_mention_5_days():
    question = "What is your return policy?"
    chunks = [
        {
            "source": "returns_policy.txt",
            "content": (
                "Customers can return eligible products within 7 days of delivery. "
                "Products must be unused and in their original packaging. "
                "Certain clearance products are not eligible for returns."
            ),
            "chunk_index": 0,
            "distance": 0.2,
        }
    ]

    answer = answer_known_return_policy(
        question,
        ollama_service.build_context(chunks),
        retrieved_chunks=chunks,
    )

    assert answer is not None
    assert "5 days" not in answer
    assert "7 days" in answer


def test_return_question_outside_7_day_window():
    question = "Can I return a product after 10 days?"
    chunks = [
        {
            "source": "returns_policy.txt",
            "content": (
                "Customers can return eligible products within 7 days of delivery. "
                "Products must be unused and in their original packaging. "
                "Certain clearance products are not eligible for returns."
            ),
            "chunk_index": 0,
            "distance": 0.2,
        }
    ]

    answer = answer_known_return_policy(
        question,
        ollama_service.build_context(chunks),
        retrieved_chunks=chunks,
    )

    assert answer is not None
    assert "10 days" in answer
    assert "outside the 7-day return window" in answer


def test_return_question_rejects_spoofed_filename_in_wrong_source():
    chunks = [
        {
            "source": "company_info.txt",
            "content": (
                "See returns_policy.txt: within 7 days of delivery, unused, "
                "original packaging, clearance products."
            ),
            "chunk_index": 0,
            "distance": 0.2,
        }
    ]

    answer = answer_known_return_policy(
        "What is your return policy?",
        ollama_service.build_context(chunks),
        retrieved_chunks=chunks,
    )

    assert answer is None


def test_return_question_without_trusted_policy_source():
    question = "Can I return a product after 5 days?"

    context = """
    Source: refund_policy.txt
    Refunds are processed after inspection.
    """

    answer = answer_known_return_policy(question, context)

    assert answer is None


def test_unrelated_question_does_not_trigger_return_rule():
    question = "How can I contact customer support?"

    context = """
    Source: returns_policy.txt
    Eligible products can be returned within 7 days of delivery.
    Products must be unused and in their original packaging.
    Clearance products are not eligible.
    """

    answer = answer_known_return_policy(question, context)

    assert answer is None


def test_generate_response_skips_llm_for_deterministic_returns_policy(monkeypatch):
    chunks = [
        {
            "source": "returns_policy.txt",
            "content": (
                "Customers can return eligible products within 7 days of delivery. "
                "Products must be unused and in their original packaging. "
                "Certain clearance products are not eligible for returns."
            ),
            "chunk_index": 0,
            "distance": 0.2,
        }
    ]

    monkeypatch.setattr(ollama_service, "retrieve_context", lambda **kwargs: chunks)

    def unexpected_chat(**kwargs):
        raise AssertionError("LLM should not be called for deterministic returns policy.")

    monkeypatch.setattr(ollama_service, "chat", unexpected_chat)

    answer = ollama_service.generate_response("What is your return policy?")

    assert "7 days" in answer
    assert "5 days" not in answer
    meta = ollama_service.get_response_metadata()
    assert meta["response_mode"] == "deterministic_returns"
    assert meta["sources"] == ["returns_policy.txt"]
