import pytest

from app import config


def test_postgres_backends_require_database_url(monkeypatch):
    monkeypatch.setattr(config, "AUTH_DB_BACKEND", "postgres")
    monkeypatch.setattr(config, "RATE_LIMIT_BACKEND", "postgres")
    monkeypatch.setattr(config, "DATABASE_URL", "")
    with pytest.raises(RuntimeError, match="DATABASE_URL is required"):
        config.validate_runtime_config()


def test_cloudflare_provider_requires_account_credentials(monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "cloudflare")
    monkeypatch.setattr(config, "CLOUDFLARE_ACCOUNT_ID", "")
    monkeypatch.setattr(config, "CLOUDFLARE_API_TOKEN", "")
    with pytest.raises(RuntimeError, match="CLOUDFLARE_ACCOUNT_ID"):
        config.validate_runtime_config()


def test_brevo_provider_requires_api_key_and_sender(monkeypatch):
    monkeypatch.setattr(config, "EMAIL_PROVIDER", "brevo")
    monkeypatch.setattr(config, "BREVO_API_KEY", "")
    monkeypatch.setattr(config, "BREVO_FROM_EMAIL", "")
    with pytest.raises(RuntimeError, match="BREVO_API_KEY"):
        config.validate_runtime_config()
