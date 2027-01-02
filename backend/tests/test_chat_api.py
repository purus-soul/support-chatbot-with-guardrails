import pytest
from app import config, main
from fastapi.testclient import TestClient
from ollama import ResponseError

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def clear_state(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "AUTH_REQUIRED", False)
    monkeypatch.setattr(config, "RATE_LIMIT_BACKEND", "memory")
    main.reset_rate_limiter()
    yield
    main.reset_rate_limiter()


def test_home_endpoint_serves_frontend_html():
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Support Assistant" in response.text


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


def test_security_headers_are_present(monkeypatch):
    monkeypatch.setattr(main, "generate_response", lambda message: "Safe reply.")

    html_response = client.get("/app")
    assert html_response.headers["x-content-type-options"] == "nosniff"
    assert html_response.headers["x-frame-options"] == "DENY"
    assert html_response.headers["referrer-policy"] == "no-referrer"
    csp = html_response.headers["content-security-policy"]
    assert "default-src 'self'" in csp
    assert "unsafe-inline" not in csp
    assert "frame-ancestors 'none'" in csp

    chat_response = client.post("/chat", json={"message": "Hello"})
    assert chat_response.status_code == 200
    assert chat_response.headers["cache-control"] == "no-store"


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


def test_oversized_raw_body_returns_413(monkeypatch):
    monkeypatch.setattr(config, "MAX_REQUEST_BODY_BYTES", 100)

    response = client.post(
        "/chat",
        json={"message": "a" * 200},
    )

    assert response.status_code == 413
    assert response.headers["x-content-type-options"] == "nosniff"


def test_rate_limiter_returns_429(monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_REQUESTS", 2)
    monkeypatch.setattr(config, "RATE_LIMIT_WINDOW_SECONDS", 60)
    monkeypatch.setattr(main, "generate_response", lambda message: "OK")

    assert client.post("/chat", json={"message": "One"}).status_code == 200
    assert client.post("/chat", json={"message": "Two"}).status_code == 200

    blocked = client.post("/chat", json={"message": "Three"})
    assert blocked.status_code == 429
    assert "retry-after" in blocked.headers


def test_x_forwarded_for_ignored_when_proxy_headers_untrusted(monkeypatch):
    monkeypatch.setattr(config, "TRUST_PROXY_HEADERS", False)
    monkeypatch.setattr(config, "RATE_LIMIT_REQUESTS", 1)
    monkeypatch.setattr(config, "RATE_LIMIT_WINDOW_SECONDS", 60)
    monkeypatch.setattr(main, "generate_response", lambda message: "OK")

    first = client.post(
        "/chat",
        json={"message": "One"},
        headers={"X-Forwarded-For": "203.0.113.1"},
    )
    second = client.post(
        "/chat",
        json={"message": "Two"},
        headers={"X-Forwarded-For": "203.0.113.2"},
    )

    assert first.status_code == 200
    assert second.status_code == 429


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
    assert body["model"] == main.MODEL_NAME
    assert "response_mode" in body
    assert "sources" in body


def test_ollama_response_error_returns_502_without_leaking_details(monkeypatch):
    def failing_ollama(message):
        raise ResponseError("internal secret path /root/.ollama/foo")

    monkeypatch.setattr(main, "generate_response", failing_ollama)

    response = client.post(
        "/chat",
        json={"message": "How do I track my order?"},
    )

    assert response.status_code == 502
    detail = response.json()["detail"]
    assert "Ollama error" in detail
    assert "/root/.ollama" not in detail


def test_ai_service_failure_returns_503(monkeypatch):
    def failing_service(message):
        raise RuntimeError("Test connection failure")

    monkeypatch.setattr(main, "generate_response", failing_service)

    response = client.post(
        "/chat",
        json={"message": "How do I track my order?"},
    )

    assert response.status_code == 503
