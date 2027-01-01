import base64
import hashlib
import hmac
import json
import logging
import re
import secrets
import smtplib
import sqlite3
import ssl
import threading
import time
from contextlib import contextmanager
from email.message import EmailMessage
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from pathlib import Path

from app import config
from app.services import database

logger = logging.getLogger(__name__)

_EMAIL_PATTERN = re.compile(
    r"^[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    r"(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$"
)
_OTP_CODE_PATTERN = re.compile(r"^\d{6}$")

_store_lock = threading.Lock()
_ephemeral_secret: str | None = None
_active_db_path: Path | None = None


class AuthConfigError(RuntimeError):
    """Raised when required authentication configuration is missing or weak."""


def _get_signing_secret() -> bytes:
    """
    Return the HMAC signing secret.
    When AUTH_REQUIRED=true, fail closed if AUTH_SECRET is missing or weak.
    For local dev/tests with AUTH_REQUIRED=false, use an ephemeral secret.
    """
    global _ephemeral_secret

    configured = config.AUTH_SECRET
    if config.AUTH_REQUIRED:
        if not configured or len(configured) < 32:
            raise AuthConfigError(
                "AUTH_REQUIRED=true requires AUTH_SECRET to be at least 32 characters."
            )
        return configured.encode("utf-8")

    if configured and len(configured) >= 32:
        return configured.encode("utf-8")

    if _ephemeral_secret is None:
        _ephemeral_secret = secrets.token_urlsafe(32)
    return _ephemeral_secret.encode("utf-8")


def validate_auth_config() -> None:
    """Validate mandatory security settings at startup."""
    if config.AUTH_REQUIRED:
        _get_signing_secret()


def _db_path() -> Path:
    return _active_db_path if _active_db_path is not None else config.AUTH_DB_PATH


@contextmanager
def _connect_db():
    conn = database.connect(config.AUTH_DB_BACKEND, config.DATABASE_URL, _db_path())
    try:
        if config.AUTH_DB_BACKEND == "sqlite":
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS otp_challenges (
                    email TEXT PRIMARY KEY,
                    code_hash TEXT NOT NULL,
                    expires_at REAL NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    last_sent_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS revoked_sessions (
                    jti TEXT PRIMARY KEY,
                    expires_at REAL NOT NULL
                )
                """
            )
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _prune_expired(conn: sqlite3.Connection, now: float) -> None:
    conn.execute("DELETE FROM otp_challenges WHERE expires_at <= ?", (now,))
    conn.execute("DELETE FROM revoked_sessions WHERE expires_at <= ?", (now,))


def reset_auth_store(db_path: Path | None = None) -> None:
    """Reset the auth database path and clear stored challenges/revocations."""
    global _active_db_path, _ephemeral_secret

    if config.AUTH_DB_BACKEND == "postgres":
        raise RuntimeError("reset_auth_store is a local-test helper and cannot clear the cloud database.")

    with _store_lock:
        if db_path is not None:
            _active_db_path = Path(db_path)
        _ephemeral_secret = None
        if _db_path().exists():
            with _connect_db() as conn:
                conn.execute("DELETE FROM otp_challenges")
                conn.execute("DELETE FROM revoked_sessions")
                conn.commit()


def normalize_and_validate_email(email: str) -> str | None:
    """Return normalized lowercase email or None if invalid/unsafe."""
    if not isinstance(email, str):
        return None
    if "\r" in email or "\n" in email or "\x00" in email:
        return None

    normalized = email.strip().lower()
    if not normalized or len(normalized) > 254:
        return None

    if not _EMAIL_PATTERN.match(normalized):
        return None

    return normalized


def is_email_allowed(email: str) -> bool:
    """Check optional ALLOWED_EMAIL_DOMAINS allowlist."""
    if not config.ALLOWED_EMAIL_DOMAINS:
        return True
    domain = email.rsplit("@", 1)[-1].lower()
    return domain in config.ALLOWED_EMAIL_DOMAINS


def _hash_otp(email: str, code: str) -> str:
    message = f"{email}:{code}".encode()
    return hmac.new(_get_signing_secret(), message, hashlib.sha256).hexdigest()


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_session_token(email: str) -> str:
    """Create an HMAC-SHA256 signed session token with expiration and jti."""
    now = int(time.time())
    payload = {
        "sub": email,
        "iat": now,
        "exp": now + config.SESSION_TTL_SECONDS,
        "jti": secrets.token_urlsafe(16),
    }
    encoded_payload = _b64url_encode(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    signature = hmac.new(
        _get_signing_secret(),
        encoded_payload.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{encoded_payload}.{_b64url_encode(signature)}"


def verify_session_token(token: str) -> dict | None:
    """Verify token signature, expiration, and server-side revocation list."""
    if not isinstance(token, str) or token.count(".") != 1:
        return None

    encoded_payload, encoded_sig = token.split(".", 1)
    try:
        payload_bytes = encoded_payload.encode("ascii")
        sig_bytes = encoded_sig.encode("ascii")
    except UnicodeEncodeError:
        return None

    expected_sig = _b64url_encode(
        hmac.new(
            _get_signing_secret(),
            payload_bytes,
            hashlib.sha256,
        ).digest()
    ).encode("ascii")

    if not hmac.compare_digest(sig_bytes, expected_sig):
        return None

    try:
        payload = json.loads(_b64url_decode(encoded_payload).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None

    if not isinstance(payload, dict):
        return None

    email = payload.get("sub")
    exp = payload.get("exp")
    jti = payload.get("jti")
    if (
        not isinstance(email, str)
        or not isinstance(exp, int)
        or not isinstance(jti, str)
    ):
        return None

    now = time.time()
    if exp <= now:
        return None

    with _store_lock, _connect_db() as conn:
        row = conn.execute(
            "SELECT 1 FROM revoked_sessions WHERE jti = ? AND expires_at > ?",
            (jti, now),
        ).fetchone()
        if row is not None:
            return None

    return payload


def revoke_session_token(token: str) -> None:
    """Revoke a session token server-side until its natural expiration."""
    payload = verify_session_token(token)
    if payload is None:
        return

    now = time.time()
    with _store_lock, _connect_db() as conn:
        _prune_expired(conn, now)
        conn.execute(
            "INSERT OR REPLACE INTO revoked_sessions (jti, expires_at) VALUES (?, ?)",
            (payload["jti"], float(payload["exp"])),
        )
        conn.commit()


def _send_otp_via_brevo(email: str, code: str) -> None:
    """Send OTP through Brevo's HTTPS transactional email API."""
    minutes = max(1, config.OTP_TTL_SECONDS // 60)
    payload = {
        "sender": {
            "name": config.BREVO_FROM_NAME,
            "email": config.BREVO_FROM_EMAIL,
        },
        "to": [{"email": email}],
        "subject": "Your Support Assistant Verification Code",
        "textContent": (
            f"Your verification code is: {code}\\n\\n"
            f"This code expires in {minutes} minute(s).\\n"
            "If you did not request this code, you can safely ignore this email."
        ),
    }
    request = Request(
        "https://api.brevo.com/v3/smtp/email",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "api-key": config.BREVO_API_KEY,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        logger.warning("Brevo transactional email returned HTTP %s.", exc.code)
        raise RuntimeError(
            f"Brevo transactional email request failed with HTTP {exc.code}."
        ) from exc
    except (URLError, TimeoutError, OSError) as exc:
        logger.warning("Brevo transactional email request could not be completed.")
        raise RuntimeError("Brevo transactional email request failed.") from exc
    except (ValueError, UnicodeDecodeError) as exc:
        raise RuntimeError("Brevo returned an invalid email API response.") from exc

    if not isinstance(result, dict) or not result.get("messageId"):
        raise RuntimeError("Brevo did not confirm transactional email acceptance.")


def send_otp_email(email: str, code: str) -> None:
    """
    Deliver the OTP verification code via SMTP over TLS.
    When SMTP_HOST is unset, logs the OTP ONLY if AUTH_DEV_LOG_OTP=true;
    otherwise fails closed.
    """
    if config.EMAIL_PROVIDER == "brevo":
        _send_otp_via_brevo(email, code)
        return

    if not config.SMTP_HOST:
        if config.AUTH_DEV_LOG_OTP:
            logger.warning("DEV ONLY - Email OTP for %s: %s", email, code)
            return
        raise RuntimeError(
            "Email delivery is not configured (SMTP_HOST is empty)."
        )

    from_email = config.SMTP_FROM_EMAIL or config.SMTP_USERNAME
    if not from_email:
        raise RuntimeError("SMTP_FROM_EMAIL or SMTP_USERNAME must be configured.")

    minutes = max(1, config.OTP_TTL_SECONDS // 60)
    message = EmailMessage()
    message["Subject"] = "Your Support Assistant Verification Code"
    message["From"] = from_email
    message["To"] = email
    message.set_content(
        f"Your verification code is: {code}\n\n"
        f"This code expires in {minutes} minute(s).\n"
        "If you did not request this code, you can safely ignore this email."
    )

    tls_context = ssl.create_default_context()
    if config.SMTP_USE_SSL or config.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(
            config.SMTP_HOST,
            config.SMTP_PORT,
            context=tls_context,
            timeout=15,
        ) as server:
            if config.SMTP_USERNAME:
                server.login(config.SMTP_USERNAME, config.SMTP_PASSWORD)
            server.send_message(message)
    else:
        with smtplib.SMTP(
            config.SMTP_HOST,
            config.SMTP_PORT,
            timeout=15,
        ) as server:
            server.ehlo()
            server.starttls(context=tls_context)
            server.ehlo()
            if config.SMTP_USERNAME:
                server.login(config.SMTP_USERNAME, config.SMTP_PASSWORD)
            server.send_message(message)


def request_otp(email: str) -> bool:
    """
    Generate, store (hashed), and deliver a single-use 6-digit OTP.
    Returns True if a code was issued and sent, False if suppressed by
    domain allowlist or resend cooldown.
    """
    if not is_email_allowed(email):
        logger.info("OTP request suppressed for disallowed email domain.")
        return False

    now = time.time()
    code = f"{secrets.randbelow(1_000_000):06d}"
    code_hash = _hash_otp(email, code)
    expires_at = now + config.OTP_TTL_SECONDS

    with _store_lock, _connect_db() as conn:
        if config.AUTH_DB_BACKEND == "postgres":
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(?, 0))", (email,))
        _prune_expired(conn, now)
        existing = conn.execute(
            "SELECT last_sent_at FROM otp_challenges WHERE email = ?",
            (email,),
        ).fetchone()
        if (
            existing is not None
            and now - existing[0] < config.OTP_RESEND_COOLDOWN_SECONDS
        ):
            logger.info("OTP request suppressed by resend cooldown.")
            return False

        conn.execute(
            """
                INSERT OR REPLACE INTO otp_challenges
                    (email, code_hash, expires_at, attempts, last_sent_at)
                VALUES (?, ?, ?, 0, ?)
                """,
            (email, code_hash, expires_at, now),
        )
        conn.commit()

    try:
        send_otp_email(email, code)
    except Exception:
        # Remove unusable challenge if email delivery fails.
        with _store_lock, _connect_db() as conn:
            conn.execute("DELETE FROM otp_challenges WHERE email = ?", (email,))
            conn.commit()
        raise

    return True


def verify_otp(email: str, code: str) -> str | None:
    """
    Verify a 6-digit OTP in constant time, enforcing expiry, attempt limit,
    and single-use consumption. Returns a signed session token or None.
    """
    if not isinstance(code, str):
        return None
    cleaned_code = code.strip()
    if not _OTP_CODE_PATTERN.match(cleaned_code):
        return None

    now = time.time()
    candidate_hash = _hash_otp(email, cleaned_code)

    with _store_lock, _connect_db() as conn:
            if config.AUTH_DB_BACKEND == "postgres":
                conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(?, 0))", (email,))
            _prune_expired(conn, now)
            row = conn.execute(
                "SELECT code_hash, expires_at, attempts FROM otp_challenges WHERE email = ?",
                (email,),
            ).fetchone()
            if row is None:
                return None

            stored_hash, expires_at, attempts = row
            if expires_at <= now or attempts >= config.OTP_MAX_ATTEMPTS:
                conn.execute("DELETE FROM otp_challenges WHERE email = ?", (email,))
                conn.commit()
                return None

            if not hmac.compare_digest(candidate_hash, stored_hash):
                new_attempts = attempts + 1
                if new_attempts >= config.OTP_MAX_ATTEMPTS:
                    conn.execute("DELETE FROM otp_challenges WHERE email = ?", (email,))
                else:
                    conn.execute(
                        "UPDATE otp_challenges SET attempts = ? WHERE email = ?",
                        (new_attempts, email),
                    )
                conn.commit()
                return None

            # Single-use: consume OTP immediately on success.
            conn.execute("DELETE FROM otp_challenges WHERE email = ?", (email,))
            conn.commit()

    return create_session_token(email)
