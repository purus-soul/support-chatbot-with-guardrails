import logging
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from ollama import ResponseError
from pydantic import BaseModel, Field

from app import config
from app.config import FRONTEND_DIR, MODEL_NAME
from app.services import auth, rate_limiter
from app.services.ollama_service import (
    generate_response,
    get_response_metadata,
    response_metadata,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    config.validate_runtime_config()
    auth.validate_auth_config()
    yield


app = FastAPI(
    title="Support Chatbot API",
    description="AI-powered customer support chatbot with guardrails",
    version="0.6.0",
    docs_url="/docs" if config.ENABLE_API_DOCS else None,
    redoc_url="/redoc" if config.ENABLE_API_DOCS else None,
    openapi_url="/openapi.json" if config.ENABLE_API_DOCS else None,
    lifespan=lifespan,
)

app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_DIR),
    name="static",
)


def reset_rate_limiter() -> None:
    """Clear rate-limiter state (used by automated tests)."""
    rate_limiter.reset_rate_limiter()


def _get_client_id(request: Request) -> str:
    if config.TRUST_PROXY_HEADERS:
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            first_ip = forwarded_for.split(",")[0].strip()
            if first_ip:
                return first_ip

    if request.client and request.client.host:
        return request.client.host

    return "unknown"


async def _read_body_with_limit(request: Request, max_bytes: int) -> bytes | None:
    """
    Stream the raw request body incrementally, rejecting it as soon as it
    exceeds max_bytes. Returns the body bytes (cached on the request) or
    None when the body is too large.

    Bounded streaming prevents chunked requests without a Content-Length
    header from exhausting memory before the limit check runs.
    """
    if hasattr(request, "_body"):
        body: bytes = request._body
        return body if len(body) <= max_bytes else None

    chunks: list[bytes] = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > max_bytes:
            return None
        chunks.append(chunk)

    body = b"".join(chunks)
    request._body = body
    return body


def _is_origin_allowed(request: Request) -> bool:
    """Basic CSRF defense for cookie-authenticated POST endpoints."""
    origin = request.headers.get("origin")
    if not origin:
        return True

    normalized_origin = origin.strip().rstrip("/")
    if config.ALLOWED_ORIGINS and normalized_origin in config.ALLOWED_ORIGINS:
        return True

    parsed_origin = urlparse(normalized_origin)
    request_host = request.headers.get("host", "")
    if parsed_origin.netloc and request_host:
        return parsed_origin.netloc.lower() == request_host.lower()

    return False


# --------------------------------------------------
# SECURITY HEADERS, CSRF, BODY LIMIT & RATE LIMITING
# --------------------------------------------------

_CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)

_PROTECTED_POST_PATHS = {
    "/chat",
    "/auth/request-otp",
    "/auth/verify-otp",
    "/auth/logout",
}


def _apply_security_headers(response, path: str) -> None:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = (
        "camera=(), microphone=(), geolocation=()"
    )
    if path not in ("/docs", "/redoc"):
        response.headers["Content-Security-Policy"] = _CSP_POLICY
    if path == "/chat" or path.startswith("/auth/"):
        response.headers["Cache-Control"] = "no-store"


def _json_error(
    status_code: int,
    detail: str,
    path: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    response = JSONResponse(
        status_code=status_code,
        content={"detail": detail},
        headers=headers,
    )
    _apply_security_headers(response, path)
    return response


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    path = request.url.path

    if request.method == "POST" and path in _PROTECTED_POST_PATHS:
        if not _is_origin_allowed(request):
            logger.warning("Rejected cross-origin POST to %s", path)
            return _json_error(403, "Cross-origin request forbidden.", path)

        # Browsers send an Origin header on cross-origin (and same-origin)
        # POSTs. A cookie-authenticated POST without one is treated as a
        # CSRF attempt; non-browser clients without a session cookie are
        # unaffected.
        if (
            request.cookies.get(config.AUTH_COOKIE_NAME)
            and not request.headers.get("origin")
        ):
            logger.warning("Rejected cookie-authenticated POST without Origin to %s", path)
            return _json_error(403, "Cross-origin request forbidden.", path)

        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > config.MAX_REQUEST_BODY_BYTES:
                    return _json_error(413, "Request body is too large.", path)
            except ValueError:
                return _json_error(400, "Invalid Content-Length header.", path)

        # Enforce the limit while streaming so chunked bodies without a
        # Content-Length header cannot exhaust memory before the check.
        if await _read_body_with_limit(request, config.MAX_REQUEST_BODY_BYTES) is None:
            return _json_error(413, "Request body is too large.", path)

        client_id = _get_client_id(request)
        if path == "/chat":
            allowed, retry_after = rate_limiter.check_rate_limit(
                f"chat:{client_id}",
                max_requests=config.RATE_LIMIT_REQUESTS,
                window_seconds=config.RATE_LIMIT_WINDOW_SECONDS,
            )
        elif path == "/auth/request-otp":
            allowed, retry_after = rate_limiter.check_rate_limit(
                f"otp_req:{client_id}",
                max_requests=config.AUTH_OTP_REQUEST_LIMIT,
                window_seconds=config.AUTH_RATE_LIMIT_WINDOW_SECONDS,
            )
        elif path == "/auth/verify-otp":
            allowed, retry_after = rate_limiter.check_rate_limit(
                f"otp_ver:{client_id}",
                max_requests=config.AUTH_OTP_VERIFY_LIMIT,
                window_seconds=config.AUTH_RATE_LIMIT_WINDOW_SECONDS,
            )
        else:
            allowed, retry_after = True, 0

        if not allowed:
            logger.warning("Rate limit exceeded on %s for client=%s", path, client_id)
            return _json_error(
                429,
                "Too many requests. Please slow down and try again.",
                path,
                headers={"Retry-After": str(retry_after)},
            )

    response = await call_next(request)
    _apply_security_headers(response, path)
    return response


# --------------------------------------------------
# MODELS & AUTH HELPERS
# --------------------------------------------------

class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=2000,
        description="Customer support question",
    )


class OtpRequest(BaseModel):
    email: str = Field(
        min_length=3,
        max_length=254,
        description="Email address to verify",
    )


class OtpVerifyRequest(BaseModel):
    email: str = Field(
        min_length=3,
        max_length=254,
        description="Email address being verified",
    )
    code: str = Field(
        min_length=6,
        max_length=6,
        description="6-digit verification code",
    )


def _contains_disallowed_control_chars(text: str) -> bool:
    """Reject null bytes and non-whitespace ASCII control characters."""
    return any(
        ord(ch) < 32 and ch not in ("\n", "\r", "\t")
        for ch in text
    )


def _current_session(request: Request) -> dict | None:
    token = request.cookies.get(config.AUTH_COOKIE_NAME)
    if not token:
        return None
    return auth.verify_session_token(token)


# --------------------------------------------------
# PUBLIC & AUTH ENDPOINTS
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Support Chatbot API is running!",
        "status": "success",
    }


@app.get("/app", include_in_schema=False)
def frontend():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "Support Chatbot",
    }


@app.get("/auth/status")
def auth_status(request: Request):
    session = _current_session(request)
    return {
        "auth_required": config.AUTH_REQUIRED,
        "authenticated": session is not None,
        "email": session["sub"] if session else None,
    }


@app.post("/auth/request-otp")
def auth_request_otp(payload: OtpRequest):
    email = auth.normalize_and_validate_email(payload.email)
    if email is None:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")

    try:
        auth.request_otp(email)
    except auth.AuthConfigError as error:
        logger.error("Auth configuration error: %s", error)
        raise HTTPException(status_code=503, detail="Authentication is misconfigured.")
    except Exception:
        logger.exception("Failed to send OTP email.")
        raise HTTPException(
            status_code=503,
            detail="Could not send verification email right now. Please try again later.",
        )

    # Generic response prevents email enumeration.
    return {
        "message": "If the email is eligible, a 6-digit verification code has been sent."
    }


@app.post("/auth/verify-otp")
def auth_verify_otp(payload: OtpVerifyRequest, response: Response):
    email = auth.normalize_and_validate_email(payload.email)
    if email is None:
        raise HTTPException(status_code=400, detail="Invalid email or verification code.")

    try:
        token = auth.verify_otp(email, payload.code)
    except auth.AuthConfigError as error:
        logger.error("Auth configuration error: %s", error)
        raise HTTPException(status_code=503, detail="Authentication is misconfigured.")

    if token is None:
        raise HTTPException(status_code=401, detail="Invalid or expired verification code.")

    response.set_cookie(
        key=config.AUTH_COOKIE_NAME,
        value=token,
        max_age=config.SESSION_TTL_SECONDS,
        httponly=True,
        secure=config.AUTH_COOKIE_SECURE,
        samesite="lax",
        path="/",
    )
    return {
        "authenticated": True,
        "email": email,
    }


@app.post("/auth/logout")
def auth_logout(request: Request, response: Response):
    token = request.cookies.get(config.AUTH_COOKIE_NAME)
    if token:
        auth.revoke_session_token(token)

    response.delete_cookie(
        key=config.AUTH_COOKIE_NAME,
        httponly=True,
        secure=config.AUTH_COOKIE_SECURE,
        samesite="lax",
        path="/",
    )
    return {"authenticated": False}


# --------------------------------------------------
# CHAT ENDPOINT
# --------------------------------------------------

@app.post("/chat")
def chat_endpoint(request: ChatRequest, http_request: Request):
    if config.AUTH_REQUIRED and _current_session(http_request) is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required. Please sign in with your email.",
        )

    if not request.message.strip():
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty",
        )

    if _contains_disallowed_control_chars(request.message):
        raise HTTPException(
            status_code=400,
            detail="Message contains invalid control characters",
        )

    with response_metadata():
        try:
            answer = generate_response(request.message)
            metadata = get_response_metadata() or {
                "response_mode": "unknown",
                "sources": [],
                "latency_ms": None,
            }

            return {
                "question": request.message,
                "answer": answer,
                "model": MODEL_NAME,
                "response_mode": metadata["response_mode"],
                "sources": metadata["sources"],
                "latency_ms": metadata["latency_ms"],
            }

        except ResponseError as error:
            # Log detailed error server-side; do not leak internal details to clients.
            logger.error("Local Ollama provider error: %s", error.error)
            raise HTTPException(
                status_code=502,
                detail="Ollama error: The AI service could not process the request.",
            )

        except Exception:
            logger.exception("Unhandled error in /chat endpoint.")
            raise HTTPException(
                status_code=503,
                detail="Could not connect to the configured AI service. Please try again later.",
            )
