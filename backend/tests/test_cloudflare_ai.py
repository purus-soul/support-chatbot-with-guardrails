import json

from app import config
from app.services import cloudflare_ai


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def test_cloudflare_chat_maps_ollama_messages_and_json_mode(monkeypatch):
    monkeypatch.setattr(config, "CLOUDFLARE_ACCOUNT_ID", "account-test")
    monkeypatch.setattr(config, "CLOUDFLARE_API_TOKEN", "test-token")
    monkeypatch.setattr(config, "CLOUDFLARE_MODEL_NAME", "@cf/meta/llama-3.1-8b-instruct")
    monkeypatch.setattr(config, "CLOUDFLARE_MAX_TOKENS", 256)
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["body"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return FakeResponse({
            "success": True,
            "result": {"response": '{"supported": true, "reason": "ok"}'},
        })

    monkeypatch.setattr(cloudflare_ai, "urlopen", fake_urlopen)
    client = cloudflare_ai.CloudflareAIClient(timeout=12)
    response = client.chat(
        model="ignored-local-model",
        messages=[{"role": "user", "content": "verify this"}],
        format="json",
        options={"temperature": 0},
    )

    assert response.message.content == '{"supported": true, "reason": "ok"}'
    assert captured["url"].endswith(
        "/accounts/account-test/ai/run/@cf/meta/llama-3.1-8b-instruct"
    )
    assert captured["headers"]["Authorization"] == "Bearer test-token"
    assert captured["body"]["response_format"] == {"type": "json_object"}
    assert captured["body"]["temperature"] == 0
    assert captured["body"]["max_tokens"] == 256
    assert captured["timeout"] == 12


def test_cloudflare_chat_rejects_empty_model_response(monkeypatch):
    monkeypatch.setattr(config, "CLOUDFLARE_ACCOUNT_ID", "account-test")
    monkeypatch.setattr(config, "CLOUDFLARE_API_TOKEN", "test-token")
    monkeypatch.setattr(cloudflare_ai, "urlopen", lambda *args, **kwargs: FakeResponse(
        {"success": True, "result": {"response": ""}}
    ))
    client = cloudflare_ai.CloudflareAIClient()
    try:
        client.chat(messages=[{"role": "user", "content": "hello"}])
    except RuntimeError as exc:
        assert "empty response" in str(exc)
    else:
        raise AssertionError("Expected an empty response to fail closed.")



def test_cloudflare_chat_serializes_structured_json_response(monkeypatch):
    monkeypatch.setattr(config, "CLOUDFLARE_ACCOUNT_ID", "account-test")
    monkeypatch.setattr(config, "CLOUDFLARE_API_TOKEN", "test-token")
    monkeypatch.setattr(
        cloudflare_ai,
        "urlopen",
        lambda *args, **kwargs: FakeResponse(
            {"success": True, "result": {"response": {"supported": True}}}
        ),
    )
    client = cloudflare_ai.CloudflareAIClient()
    response = client.chat(
        messages=[{"role": "user", "content": "verify this"}],
        format="json",
    )
    assert json.loads(response.message.content) == {"supported": True}
