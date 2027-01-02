import json

from app import config
from app.services import auth


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def test_brevo_otp_sender_uses_https_api(monkeypatch):
    monkeypatch.setattr(config, "BREVO_API_KEY", "test-api-key")
    monkeypatch.setattr(config, "BREVO_FROM_EMAIL", "support@example.com")
    monkeypatch.setattr(config, "BREVO_FROM_NAME", "TechStore Support")
    monkeypatch.setattr(config, "OTP_TTL_SECONDS", 600)
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["body"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return FakeResponse({"messageId": "test-message-id"})

    monkeypatch.setattr(auth, "urlopen", fake_urlopen)
    auth._send_otp_via_brevo("customer@example.com", "123456")

    assert captured["url"] == "https://api.brevo.com/v3/smtp/email"
    assert captured["headers"]["Api-key"] == "test-api-key"
    assert captured["body"]["to"] == [{"email": "customer@example.com"}]
    assert captured["body"]["sender"]["email"] == "support@example.com"
    assert "123456" in captured["body"]["textContent"]
    assert "10 minute(s)" in captured["body"]["textContent"]
    assert captured["timeout"] == 15


def test_brevo_sender_fails_closed_without_message_id(monkeypatch):
    monkeypatch.setattr(config, "BREVO_API_KEY", "test-api-key")
    monkeypatch.setattr(config, "BREVO_FROM_EMAIL", "support@example.com")
    monkeypatch.setattr(auth, "urlopen", lambda *args, **kwargs: FakeResponse({}))
    try:
        auth._send_otp_via_brevo("customer@example.com", "123456")
    except RuntimeError as exc:
        assert "did not confirm" in str(exc)
    else:
        raise AssertionError("Expected Brevo acceptance without messageId to fail.")
