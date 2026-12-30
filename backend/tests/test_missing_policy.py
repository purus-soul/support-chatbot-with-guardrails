
from app.services.ollama_service import (
    answer_known_unavailable_delivery_time,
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
        context
    )

    assert answer is not None
    assert "not specified" in answer.lower()


def test_delivery_question_without_policy_evidence():
    question = "When will my order arrive?"
    context = "Customers can track orders through My Orders."

    answer = answer_known_unavailable_delivery_time(
        question,
        context
    )

    assert answer is None


def test_unrelated_question_does_not_trigger_delivery_rule():
    question = "How can I contact customer support?"

    context = """
    Estimated delivery timelines are not specified.
    """

    answer = answer_known_unavailable_delivery_time(
        question,
        context
    )

    assert answer is None


def test_delivery_question_without_order_reference():
    question = "When will the package arrive?"

    context = """
    Estimated delivery timelines are not specified.
    """

    answer = answer_known_unavailable_delivery_time(
        question,
        context
    )

    assert answer is None

from app.services.ollama_service import answer_known_return_policy


def test_return_question_with_verified_policy():
    question = "Can I return a product after 5 days?"

    context = """
    Source: returns_policy.txt
    Eligible products can be returned within 7 days of delivery.
    Products must be unused and in their original packaging.
    Clearance products are not eligible.
    """

    answer = answer_known_return_policy(question, context)

    assert answer is not None
    assert "7 days" in answer
    assert "unused" in answer
    assert "original packaging" in answer
    assert "clearance products" in answer.lower()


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
