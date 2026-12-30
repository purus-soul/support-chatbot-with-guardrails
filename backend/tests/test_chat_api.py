from fastapi.testclient import TestClient
from ollama import ResponseError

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


def test_frontend_app_route_serves_html():
    response = client.get("/app")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Support Assistant" in response.text


def test_static_assets_are_served():
    response = client.get("/static/style.css")

    assert response.status_code == 200
    assert "chat-container" in response.text


def test_empty_message_is_rejected():
    response = client.post(
        "/chat",
        json={"message": "   "},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Message cannot be empty"


def test_control_characters_are_rejected():
    response = client.post(
        "/chat",
        json={"message": "Hello\x00world"},
    )

    assert response.status_code == 400
    assert "control characters" in response.json()["detail"].lower()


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
    body = response.json()
    assert "My Orders" in body["answer"]
    assert body["model"] == "llama3.2:3b"
    assert "response_mode" in body
    assert "sources" in body


def test_ollama_response_error_returns_502(monkeypatch):
    def failing_ollama(message):
        raise ResponseError("model not found")

    monkeypatch.setattr(main, "generate_response", failing_ollama)

    response = client.post(
        "/chat",
        json={"message": "How do I track my order?"},
    )

    assert response.status_code == 502
    assert "Ollama error" in response.json()["detail"]


def test_ai_service_failure_returns_503(monkeypatch):
    def failing_service(message):
        raise RuntimeError("Test connection failure")

    monkeypatch.setattr(main, "generate_response", failing_service)

    response = client.post(
        "/chat",
        json={"message": "How do I track my order?"},
    )

    assert response.status_code == 503
