"""Cloudflare Workers AI adapter with an Ollama-compatible chat response shape."""
import json
import logging
from types import SimpleNamespace
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app import config

logger = logging.getLogger(__name__)


class CloudflareAIClient:
    """Small synchronous client for the Workers AI REST API."""

    def __init__(self, timeout: float | None = None):
        if not config.CLOUDFLARE_ACCOUNT_ID or not config.CLOUDFLARE_API_TOKEN:
            raise RuntimeError("Cloudflare Workers AI credentials are not configured.")
        self.timeout = timeout or config.OLLAMA_TIMEOUT_SECONDS

    def chat(self, **kwargs):
        messages = kwargs.get("messages")
        if not isinstance(messages, list) or not messages:
            raise ValueError("Cloudflare chat requires a non-empty messages list.")

        options = kwargs.get("options") or {}
        payload = {
            "messages": messages,
            "temperature": options.get("temperature", 0.2),
            "max_tokens": config.CLOUDFLARE_MAX_TOKENS,
        }
        if kwargs.get("format") == "json":
            payload["response_format"] = {"type": "json_object"}

        url = (
            "https://api.cloudflare.com/client/v4/accounts/"
            f"{config.CLOUDFLARE_ACCOUNT_ID}/ai/run/{config.CLOUDFLARE_MODEL_NAME}"
        )
        request = Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {config.CLOUDFLARE_API_TOKEN}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            # Do not include request headers or credentials in logs/errors.
            logger.warning("Cloudflare Workers AI returned HTTP %s.", exc.code)
            raise RuntimeError(
                f"Cloudflare Workers AI request failed with HTTP {exc.code}."
            ) from exc
        except (URLError, TimeoutError, OSError) as exc:
            logger.warning("Cloudflare Workers AI request could not be completed.")
            raise RuntimeError("Cloudflare Workers AI request failed.") from exc
        except (ValueError, UnicodeDecodeError) as exc:
            raise RuntimeError("Cloudflare Workers AI returned invalid JSON.") from exc

        if result.get("success") is not True:
            errors = result.get("errors") or []
            detail = "; ".join(
                str(item.get("message", "Unknown provider error"))
                for item in errors
                if isinstance(item, dict)
            )
            raise RuntimeError(
                "Cloudflare Workers AI rejected the request."
                + (f" {detail[:300]}" if detail else "")
            )

        result_body = result.get("result")
        content = result_body.get("response") if isinstance(result_body, dict) else None
        if isinstance(content, (dict, list)):
            content = json.dumps(content, ensure_ascii=False)
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("Cloudflare Workers AI returned an empty response.")

        return SimpleNamespace(message=SimpleNamespace(content=content))
