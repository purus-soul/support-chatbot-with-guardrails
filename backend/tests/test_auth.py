import pytest
from app import config, main
from app.services import auth, ollama_service, rate_limiter
from fastapi.testclient import TestClient

STRONG_SECRET = "s" * 48


@pytest.fixture
def auth_client(monkeypatch, tmp_path):
    auth.reset_auth_store(tmp_path / "auth.db")
    rate_limiter.reset_rate_limiter(tmp_path / "rate_limit.db")

    monkeypatch.setattr(config, "AUTH_REQUIRED", True)
    monkeypatch.setattr(config, "AUTH_SECRET", STRONG_SECRET)
    monkeypatch.setattr(config, "AUTH_COOKIE_SECURE", False)
    monkeypatch.setattr(config, "ALLOWED_EMAIL_DOMAINS", set())
    monkeypatch.setattr(config, "RATE_LIMIT_BACKEND", "memory")
    monkeypatch.setattr(config, "AUTH_OTP_REQUEST_LIMIT", 20)
    monkeypatch.setattr(config, "AUTH_OTP_VERIFY_LIMIT", 20)
    monkeypatch.setattr(config, "OTP_RESEND_COOLDOWN_SECONDS", 60)
    monkeypatch.setattr(main, "generate_response", lambda message: "Authenticated reply.")

    sent = []

    def fake_send(email, code):
        sent.append((email, code))

    monkeypatch.setattr(auth, "send_otp_email", fake_send)

    client = TestClient(main.app)
    yield client, sent

    auth.reset_auth_store()
    rate_limiter.reset_rate_limiter()


def test_validate_auth_config_requires_strong_secret(monkeypatch):
    monkeypatch.setattr(config, "AUTH_REQUIRED", True)
    monkeypatch.setattr(config, "AUTH_SECRET", "too-short")

    with pytest.raises(auth.AuthConfigError):
        auth.validate_auth_config()


def test_chat_requires_auth_when_enabled(auth_client):
    client, _ = auth_client

    status = client.get("/auth/status")
    assert status.status_code == 200
    assert status.json() == {
        "auth_required": True,
        "authenticated": False,
        "email": None,
    }

    response = client.post("/chat", json={"message": "Hello"})
    assert response.status_code == 401


@pytest.mark.parametrize("bad_email", ["not-an-email", "a@b\r\nBcc:evil@x.com", ""])
def test_invalid_email_is_rejected(auth_client, bad_email):
    client, sent = auth_client
    response = client.post("/auth/request-otp", json={"email": bad_email})
    assert response.status_code in (400, 422)
    assert sent == []


def test_full_otp_auth_flow_and_logout_revocation(auth_client):
    client, sent = auth_client

    req = client.post("/auth/request-otp", json={"email": "User@Example.com"})
    assert req.status_code == 200
    assert len(sent) == 1
    email, code = sent[0]
    assert email == "user@example.com"
    assert len(code) == 6 and code.isdigit()

    verify = client.post(
        "/auth/verify-otp",
        json={"email": email, "code": code},
        headers={"Origin": "http://testserver"},
    )
    assert verify.status_code == 200
    assert verify.json() == {"authenticated": True, "email": "user@example.com"}
    assert "httponly" in verify.headers["set-cookie"].lower()
    assert "samesite=lax" in verify.headers["set-cookie"].lower()

    # Single-use: OTP cannot be replayed.
    replay = client.post(
        "/auth/verify-otp",
        json={"email": email, "code": code},
        headers={"Origin": "http://testserver"},
    )
    assert replay.status_code == 401

    status = client.get("/auth/status")
    assert status.json()["authenticated"] is True
    assert status.json()["email"] == "user@example.com"

    chat_ok = client.post(
        "/chat",
        json={"message": "How can I track my order?"},
        headers={"Origin": "http://testserver"},
    )
    assert chat_ok.status_code == 200

    # Save cookie to verify server-side revocation even if replayed after logout.
    saved_cookie = client.cookies.get(config.AUTH_COOKIE_NAME)
    logout = client.post(
        "/auth/logout",
        headers={"Origin": "http://testserver"},
    )
    assert logout.status_code == 200

    client.cookies.set(config.AUTH_COOKIE_NAME, saved_cookie)
    replay_cookie = client.post(
        "/chat",
        json={"message": "Still allowed?"},
        headers={"Origin": "http://testserver"},
    )
    assert replay_cookie.status_code == 401


def test_disallowed_email_domain_is_anti_enumeration(auth_client, monkeypatch):
    client, sent = auth_client
    monkeypatch.setattr(config, "ALLOWED_EMAIL_DOMAINS", {"allowed.example"})

    resp = client.post("/auth/request-otp", json={"email": "user@blocked.example"})
    assert resp.status_code == 200
    assert "If the email is eligible" in resp.json()["message"]
    assert sent == []


def test_otp_lockout_after_max_failed_attempts(auth_client):
    client, sent = auth_client
    client.post("/auth/request-otp", json={"email": "user@example.com"})
    _, real_code = sent[0]
    wrong_code = "000000" if real_code != "000000" else "999999"

    for _ in range(config.OTP_MAX_ATTEMPTS):
        resp = client.post(
            "/auth/verify-otp",
            json={"email": "user@example.com", "code": wrong_code},
        )
        assert resp.status_code == 401

    # Challenge is deleted after lockout; even the real code must fail.
    after_lockout = client.post(
        "/auth/verify-otp",
        json={"email": "user@example.com", "code": real_code},
    )
    assert after_lockout.status_code == 401


def test_otp_resend_cooldown_suppresses_duplicate_send(auth_client):
    client, sent = auth_client
    first = client.post("/auth/request-otp", json={"email": "user@example.com"})
    second = client.post("/auth/request-otp", json={"email": "user@example.com"})

    assert first.status_code == 200
    assert second.status_code == 200
    assert len(sent) == 1


def test_tampered_session_cookie_is_rejected(auth_client):
    client, _ = auth_client
    fake_token = auth.create_session_token("user@example.com")[:-2] + "XX"
    client.cookies.set(config.AUTH_COOKIE_NAME, fake_token)

    resp = client.post(
        "/chat",
        json={"message": "Hello"},
        headers={"Origin": "http://testserver"},
    )
    assert resp.status_code == 401


def test_non_ascii_session_cookie_returns_unauthenticated(auth_client):
    client, _ = auth_client
    assert auth.verify_session_token("h\xe9llo.w\xf6rld") is None

    # Send raw latin-1 bytes to reach FastAPI cookie parsing directly.
    raw_cookie = f"{config.AUTH_COOKIE_NAME}=h\xe9llo.w\xf6rld".encode("latin-1")
    status = client.get("/auth/status", headers={b"cookie": raw_cookie})
    assert status.status_code == 200
    assert status.json()["authenticated"] is False


def test_expired_otp_is_rejected_and_deleted(auth_client):
    client, sent = auth_client
    client.post("/auth/request-otp", json={"email": "user@example.com"})
    _, code = sent[0]

    with auth._connect_db() as conn:
        conn.execute(
            "UPDATE otp_challenges SET expires_at = 0 WHERE email = ?",
            ("user@example.com",),
        )

    resp = client.post(
        "/auth/verify-otp",
        json={"email": "user@example.com", "code": code},
    )
    assert resp.status_code == 401

    with auth._connect_db() as conn:
        row = conn.execute(
            "SELECT 1 FROM otp_challenges WHERE email = ?",
            ("user@example.com",),
        ).fetchone()
    assert row is None


def test_empty_x_forwarded_for_falls_back_to_client_host(monkeypatch):
    monkeypatch.setattr(config, "TRUST_PROXY_HEADERS", True)
    monkeypatch.setattr(config, "RATE_LIMIT_REQUESTS", 1)
    monkeypatch.setattr(config, "RATE_LIMIT_WINDOW_SECONDS", 60)
    monkeypatch.setattr(main, "generate_response", lambda message: "OK")

    client = TestClient(main.app)
    first = client.post(
        "/chat",
        json={"message": "One"},
        headers={"X-Forwarded-For": " , 203.0.113.5"},
    )
    second = client.post("/chat", json={"message": "Two"})
    assert first.status_code == 200
    assert second.status_code == 429


def test_cross_origin_post_is_rejected(auth_client):
    client, _ = auth_client
    resp = client.post(
        "/chat",
        json={"message": "Hello"},
        headers={"Origin": "https://evil.example"},
    )
    assert resp.status_code == 403


def test_sqlite_rate_limiter_enforces_limit(monkeypatch, tmp_path):
    rate_limiter.reset_rate_limiter(tmp_path / "shared_rl.db")
    monkeypatch.setattr(config, "RATE_LIMIT_BACKEND", "sqlite")

    assert rate_limiter.check_rate_limit("chat:1.2.3.4", max_requests=2, window_seconds=60)[0] is True
    assert rate_limiter.check_rate_limit("chat:1.2.3.4", max_requests=2, window_seconds=60)[0] is True
    allowed, retry_after = rate_limiter.check_rate_limit("chat:1.2.3.4", max_requests=2, window_seconds=60)
    assert allowed is False
    assert retry_after >= 1


def test_deterministic_order_tracking_policy_skips_llm(monkeypatch):
    chunks = [
        {
            "source": "order_tracking.txt",
            "content": (
                "Customers can track their orders by logging into their account "
                "and opening the My Orders section. Tracking information becomes "
                "available after the order is shipped. TechStore does not provide "
                "live order-status information through this sample knowledge base."
            ),
            "chunk_index": 0,
            "distance": 0.28,
        }
    ]

    monkeypatch.setattr(ollama_service, "retrieve_context", lambda **kwargs: chunks)

    def unexpected_chat(**kwargs):
        raise AssertionError("LLM should not be called for deterministic tracking policy.")

    monkeypatch.setattr(ollama_service, "chat", unexpected_chat)

    answer = ollama_service.generate_response("How can I track my order?")
    assert "My Orders" in answer
    assert "cannot check live order status" in answer.lower()
    meta = ollama_service.get_response_metadata()
    assert meta["response_mode"] == "deterministic_tracking"
    assert meta["sources"] == ["order_tracking.txt"]
