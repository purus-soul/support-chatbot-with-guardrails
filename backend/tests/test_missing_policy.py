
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
