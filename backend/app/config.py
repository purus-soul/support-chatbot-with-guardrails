import math
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOCUMENTS_DIR = PROJECT_ROOT / "data" / "raw"
CHROMA_DIR = PROJECT_ROOT / "data" / "chroma"
FRONTEND_DIR = PROJECT_ROOT / "frontend"


def _env_int(name: str, default: str) -> int:
    """Parse a positive integer environment variable."""
    raw = os.getenv(name, default)
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(
            f"Environment variable {name} must be an integer, got: {raw!r}"
        ) from exc

    if value <= 0:
        raise ValueError(f"Environment variable {name} must be positive.")

    return value


def _env_float(name: str, default: str) -> float:
    """Parse a positive finite float environment variable."""
    raw = os.getenv(name, default)
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(
            f"Environment variable {name} must be a number, got: {raw!r}"
        ) from exc

    if not math.isfinite(value) or value <= 0:
        raise ValueError(
            f"Environment variable {name} must be a positive finite number."
        )

    return value


COLLECTION_NAME = "support_knowledge"
MODEL_NAME = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
OLLAMA_TIMEOUT_SECONDS = _env_float("OLLAMA_TIMEOUT_SECONDS", "60")

# LLM provider. Ollama remains the local default; Cloudflare is for cloud hosting.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
if LLM_PROVIDER not in {"ollama", "cloudflare"}:
    raise ValueError("LLM_PROVIDER must be either ollama or cloudflare.")
CLOUDFLARE_ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
CLOUDFLARE_API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN", "")
CLOUDFLARE_MODEL_NAME = os.getenv(
    "CLOUDFLARE_MODEL_NAME", "@cf/meta/llama-3.1-8b-instruct"
)
CLOUDFLARE_MAX_TOKENS = _env_int("CLOUDFLARE_MAX_TOKENS", "512")
if LLM_PROVIDER == "cloudflare":
    MODEL_NAME = CLOUDFLARE_MODEL_NAME

# Lower cosine distance means greater similarity.
MAX_DISTANCE = 0.65

CHUNK_SIZE = 600
CHUNK_OVERLAP = 100

# API hardening defaults (safe for local dev; tightened via docker-compose.yml).
ENABLE_API_DOCS = os.getenv("ENABLE_API_DOCS", "true").lower() == "true"
MAX_REQUEST_BODY_BYTES = _env_int("MAX_REQUEST_BODY_BYTES", "16384")
RATE_LIMIT_REQUESTS = _env_int("RATE_LIMIT_REQUESTS", "20")
RATE_LIMIT_WINDOW_SECONDS = _env_int("RATE_LIMIT_WINDOW_SECONDS", "60")
RATE_LIMIT_BACKEND = os.getenv("RATE_LIMIT_BACKEND", "memory").lower()
RATE_LIMIT_DB_PATH = Path(
    os.getenv("RATE_LIMIT_DB_PATH", str(PROJECT_ROOT / "data" / "rate_limit.db"))
)
TRUST_PROXY_HEADERS = os.getenv("TRUST_PROXY_HEADERS", "false").lower() == "true"
ALLOWED_ORIGINS = {
    origin.strip().rstrip("/")
    for origin in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
}

# Database backends. SQLite remains the local default; cloud deployments can use Supabase Postgres.
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
AUTH_DB_BACKEND = os.getenv("AUTH_DB_BACKEND", "sqlite").strip().lower()
if AUTH_DB_BACKEND not in {"sqlite", "postgres"}:
    raise ValueError("AUTH_DB_BACKEND must be either sqlite or postgres.")
if RATE_LIMIT_BACKEND not in {"memory", "sqlite", "postgres"}:
    raise ValueError("RATE_LIMIT_BACKEND must be memory, sqlite, or postgres.")

# Email OTP authentication settings.
AUTH_REQUIRED = os.getenv("AUTH_REQUIRED", "false").lower() == "true"
AUTH_SECRET = os.getenv("AUTH_SECRET", "")
AUTH_DB_PATH = Path(
    os.getenv("AUTH_DB_PATH", str(PROJECT_ROOT / "data" / "auth.db"))
)
AUTH_COOKIE_NAME = os.getenv("AUTH_COOKIE_NAME", "support_session")
AUTH_COOKIE_SECURE = os.getenv("AUTH_COOKIE_SECURE", "false").lower() == "true"
SESSION_TTL_SECONDS = _env_int("SESSION_TTL_SECONDS", "86400")
OTP_TTL_SECONDS = _env_int("OTP_TTL_SECONDS", "600")
OTP_MAX_ATTEMPTS = _env_int("OTP_MAX_ATTEMPTS", "5")
OTP_RESEND_COOLDOWN_SECONDS = _env_int("OTP_RESEND_COOLDOWN_SECONDS", "60")
AUTH_OTP_REQUEST_LIMIT = _env_int("AUTH_OTP_REQUEST_LIMIT", "5")
AUTH_OTP_VERIFY_LIMIT = _env_int("AUTH_OTP_VERIFY_LIMIT", "10")
AUTH_RATE_LIMIT_WINDOW_SECONDS = _env_int("AUTH_RATE_LIMIT_WINDOW_SECONDS", "300")
ALLOWED_EMAIL_DOMAINS = {
    domain.strip().lower().lstrip("@")
    for domain in os.getenv("ALLOWED_EMAIL_DOMAINS", "").split(",")
    if domain.strip()
}

# Email delivery provider. SMTP remains the local default; Brevo uses HTTPS for cloud hosting.
EMAIL_PROVIDER = os.getenv("EMAIL_PROVIDER", "smtp").strip().lower()
if EMAIL_PROVIDER not in {"smtp", "brevo"}:
    raise ValueError("EMAIL_PROVIDER must be either smtp or brevo.")
BREVO_API_KEY = os.getenv("BREVO_API_KEY", "")
BREVO_FROM_EMAIL = os.getenv("BREVO_FROM_EMAIL", "").strip()
BREVO_FROM_NAME = os.getenv("BREVO_FROM_NAME", "TechStore Support").strip()

# SMTP configuration for sending real OTP emails (optional for local dev).
SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = _env_int("SMTP_PORT", "587")
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL", "").strip()
SMTP_USE_SSL = os.getenv("SMTP_USE_SSL", "false").lower() == "true"
AUTH_DEV_LOG_OTP = os.getenv("AUTH_DEV_LOG_OTP", "false").lower() == "true"

def validate_runtime_config() -> None:
    """Validate cloud-only credentials at app startup, not during image builds."""
    if (
        AUTH_DB_BACKEND == "postgres"
        or RATE_LIMIT_BACKEND == "postgres"
    ) and not DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL is required when a PostgreSQL backend is selected."
        )

    if LLM_PROVIDER == "cloudflare" and (
        not CLOUDFLARE_ACCOUNT_ID or not CLOUDFLARE_API_TOKEN
    ):
        raise RuntimeError(
            "CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN are required "
            "when LLM_PROVIDER=cloudflare."
        )

    if EMAIL_PROVIDER == "brevo" and (
        not BREVO_API_KEY or not BREVO_FROM_EMAIL
    ):
        raise RuntimeError(
            "BREVO_API_KEY and BREVO_FROM_EMAIL are required when EMAIL_PROVIDER=brevo."
        )


FALLBACK_RESPONSE = (
    "I don't have enough verified information in the "
    "TechStore knowledge base to answer that accurately. "
    "Please contact support@techstore.example for assistance."
)
