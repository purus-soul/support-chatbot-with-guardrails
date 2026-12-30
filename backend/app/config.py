import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOCUMENTS_DIR = PROJECT_ROOT / "data" / "raw"
CHROMA_DIR = PROJECT_ROOT / "data" / "chroma"
FRONTEND_DIR = PROJECT_ROOT / "frontend"

COLLECTION_NAME = "support_knowledge"
MODEL_NAME = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
OLLAMA_TIMEOUT_SECONDS = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "60"))

# Lower cosine distance means greater similarity.
MAX_DISTANCE = 0.65

CHUNK_SIZE = 600
CHUNK_OVERLAP = 100

# API hardening defaults (safe for local dev; tightened via docker-compose.yml).
ENABLE_API_DOCS = os.getenv("ENABLE_API_DOCS", "true").lower() == "true"
MAX_REQUEST_BODY_BYTES = int(os.getenv("MAX_REQUEST_BODY_BYTES", "16384"))
RATE_LIMIT_REQUESTS = int(os.getenv("RATE_LIMIT_REQUESTS", "20"))
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))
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

# Email OTP authentication settings.
AUTH_REQUIRED = os.getenv("AUTH_REQUIRED", "false").lower() == "true"
AUTH_SECRET = os.getenv("AUTH_SECRET", "")
AUTH_DB_PATH = Path(
    os.getenv("AUTH_DB_PATH", str(PROJECT_ROOT / "data" / "auth.db"))
)
AUTH_COOKIE_NAME = os.getenv("AUTH_COOKIE_NAME", "support_session")
AUTH_COOKIE_SECURE = os.getenv("AUTH_COOKIE_SECURE", "false").lower() == "true"
SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", "86400"))
OTP_TTL_SECONDS = int(os.getenv("OTP_TTL_SECONDS", "600"))
OTP_MAX_ATTEMPTS = int(os.getenv("OTP_MAX_ATTEMPTS", "5"))
OTP_RESEND_COOLDOWN_SECONDS = int(os.getenv("OTP_RESEND_COOLDOWN_SECONDS", "60"))
AUTH_OTP_REQUEST_LIMIT = int(os.getenv("AUTH_OTP_REQUEST_LIMIT", "5"))
AUTH_OTP_VERIFY_LIMIT = int(os.getenv("AUTH_OTP_VERIFY_LIMIT", "10"))
AUTH_RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("AUTH_RATE_LIMIT_WINDOW_SECONDS", "300"))
ALLOWED_EMAIL_DOMAINS = {
    domain.strip().lower().lstrip("@")
    for domain in os.getenv("ALLOWED_EMAIL_DOMAINS", "").split(",")
    if domain.strip()
}

# SMTP configuration for sending real OTP emails (optional for local dev).
SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL", "").strip()
SMTP_USE_SSL = os.getenv("SMTP_USE_SSL", "false").lower() == "true"
AUTH_DEV_LOG_OTP = os.getenv("AUTH_DEV_LOG_OTP", "false").lower() == "true"

FALLBACK_RESPONSE = (
    "I don't have enough verified information in the "
    "TechStore knowledge base to answer that accurately. "
    "Please contact support@techstore.example for assistance."
)
