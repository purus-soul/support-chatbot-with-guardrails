
from fastapi.testclient import TestClient

from app import main


client = TestClient(main.app)


def test_home_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "success"


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_empty_message_is_rejected():
    response = client.post(
        "/chat",
        json={"message": "   "},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Message cannot be empty"


def test_valid_message_returns_answer(monkeypatch):
    monkeypatch.setattr(
        main,
        "generate_response",
        lambda message: "You can track your order in My Orders.",
    )

    response = client.post(
        "/chat",
        json={"message": "How do I track my order?"},
    )

    assert response.status_code == 200
    assert "My Orders" in response.json()["answer"]
    assert response.json()["model"] == "llama3.2:3b"


def test_ai_service_failure_returns_503(monkeypatch):
    def failing_service(message):
        raise RuntimeError("Test connection failure")

    monkeypatch.setattr(main, "generate_response", failing_service)

    response = client.post(
        "/chat",
        json={"message": "How do I track my order?"},
    )

    assert response.status_code == 503
