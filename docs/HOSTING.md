# Self-Hosting & Security Guide (Docker Compose + Ollama)

This project runs locally with **FastAPI + ChromaDB + Ollama (`llama3.2:3b`)** and ships with a hardened `Dockerfile` and `docker-compose.yml` for self-hosting on a VPS.

## 1. Recommended server specs

- **CPU:** 2–4 vCPUs (x86_64 or ARM64; Oracle Cloud Always Free ARM, Hetzner, or DigitalOcean work well).
- **RAM:** **6–8 GB recommended** (minimum ~4–6 GB: ~2–4 GB for Ollama + `llama3.2:3b`, ~1 GB for FastAPI + ChromaDB ONNX embeddings).
- **Disk:** 15+ GB (container images + ~2 GB model weights).
- **OS:** Ubuntu 22.04/24.04 LTS with Docker Engine + Compose v2.

## 2. Generate a strong `AUTH_SECRET`

`docker-compose.yml` enforces `AUTH_REQUIRED=true` and refuses to start unless `AUTH_SECRET` is set to at least 32 random characters. Generate one locally on the server:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Or with OpenSSL if Python is not installed on the host:

```bash
openssl rand -base64 48
```

Never commit `.env` or reuse example/placeholder secrets.

## 3. Configure SMTP for email OTP authentication

Email OTP codes are sent over TLS (`STARTTLS` on port `587` or `SMTP_SSL` on port `465`). `AUTH_DEV_LOG_OTP` is forced `"false"` inside `docker-compose.yml`, so `SMTP_HOST` and a sender address are required for real logins.

Example `.env` snippet for a STARTTLS SMTP relay (replace with your own provider details — never commit real credentials):

```dotenv
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USERNAME=your-smtp-username
SMTP_PASSWORD=your-smtp-app-password
SMTP_FROM_EMAIL=noreply@yourdomain.com
SMTP_USE_SSL=false
```

For implicit TLS (port `465`):

```dotenv
SMTP_PORT=465
SMTP_USE_SSL=true
```

Optionally restrict access to specific email domains:

```dotenv
ALLOWED_EMAIL_DOMAINS=yourdomain.com,partner.org
```

## 4. Environment variables reference

| Variable | Required in Compose | Default | Purpose |
|---|---|---|---|
| `AUTH_SECRET` | **Yes** (32+ chars) | *(none — fails fast)* | HMAC-SHA256 secret for signing sessions and hashing OTPs |
| `SMTP_HOST` | **Yes** (for OTP email) | `""` | SMTP relay hostname |
| `SMTP_FROM_EMAIL` | **Yes** (or `SMTP_USERNAME`) | `""` | Sender email address for OTP emails |
| `SMTP_PORT` | Optional | `587` | SMTP server port (`587` STARTTLS, `465` SSL) |
| `SMTP_USERNAME` | Optional* | `""` | SMTP authentication username (*required by most relays) |
| `SMTP_PASSWORD` | Optional* | `""` | SMTP app password or API key (*never commit) |
| `SMTP_USE_SSL` | Optional | `false` | Set `true` for implicit SSL/TLS (port `465`) |
| `AUTH_REQUIRED` | Optional | `true` (Compose) / `false` (local) | Require email OTP session on `POST /chat` |
| `AUTH_COOKIE_SECURE` | Optional | `true` (Compose) / `false` (local) | Mark session cookie `Secure` (HTTPS). Only set `false` for temporary plain-HTTP local testing |
| `SESSION_TTL_SECONDS` | Optional | `86400` | Session cookie lifetime in seconds (24 hours) |
| `ALLOWED_EMAIL_DOMAINS` | Optional | `""` (all valid domains) | Comma-separated allowlist for OTP requests |
| `ALLOWED_ORIGINS` | Optional | `""` | Comma-separated allowed browser origins for CSRF checks (e.g. `https://support.yourdomain.com`) |
| `TRUST_PROXY_HEADERS` | Optional | `false` | Set `true` **only** behind a trusted proxy overwriting `X-Forwarded-For` |
| `OLLAMA_IMAGE` | Optional | `ollama/ollama:0.40.26` | Ollama image tag or `@sha256:...` digest pin |
| `OLLAMA_MODEL` | Optional | `llama3.2:3b` | Ollama model pulled and used for generation/verification |
| `OLLAMA_TIMEOUT_SECONDS` | Optional | `60` | Per-request timeout for Ollama calls |
| `ENABLE_API_DOCS` | Optional | `false` (Compose) / `true` (local) | Expose `/docs`, `/redoc`, `/openapi.json` |
| `RATE_LIMIT_REQUESTS` | Optional | `20` | Max `POST /chat` requests per client window |
| `RATE_LIMIT_WINDOW_SECONDS` | Optional | `60` | Sliding-window duration in seconds for `/chat` |
| `MAX_REQUEST_BODY_BYTES` | Optional | `16384` | Maximum allowed raw `POST` body size in bytes |

## 5. Quick start with Docker Compose

From the repository root on the server:

```bash
# 1. Create environment file
cp .env.example .env

# 2. Generate AUTH_SECRET and edit .env to set AUTH_SECRET, SMTP_*, and ALLOWED_ORIGINS
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
nano .env

# 3. Build and start Ollama, pull llama3.2:3b, and start the FastAPI service
docker compose up --build -d

# 4. Watch startup / model download progress
docker compose logs -f ollama-pull api

# 5. Verify health once ready
curl http://127.0.0.1:8000/health
```

What happens automatically:

1. `ollama` starts on the private `internal_net` bridge network with **no published host ports**.
2. `ollama-pull` downloads `llama3.2:3b` into the persistent `ollama_models` volume and exits.
3. `Dockerfile` runs `python -m app.services.ingestion` **during the image build**, failing the build if any `data/raw/*.txt` file fails SHA-256 verification.
4. `api` starts as non-root `appuser` (UID `10001`) with `data/raw/`, `backend/app/`, and `frontend/` locked read-only, writable runtime state isolated in the `app_runtime` volume (`/app/data/runtime`), `cap_drop: [ALL]`, `no-new-privileges:true`, `--no-server-header`, no `--reload`, and bound only to `127.0.0.1:8000`.

Note: Verify that the `OLLAMA_IMAGE` tag exists in your registry/Docker Hub environment before deploying (or override it with a verified tag/digest).

## 6. Public HTTPS with Caddy (recommended)

Do **not** expose port `8000` or `11434` directly to the internet. Place Caddy in front of `127.0.0.1:8000` for automatic TLS:

```caddyfile
support.yourdomain.com {
    reverse_proxy 127.0.0.1:8000 {
        header_up X-Forwarded-For {remote_host}
    }
    encode gzip
}
```

When using Caddy on the same host:

1. Set `TRUST_PROXY_HEADERS=true`, `AUTH_COOKIE_SECURE=true`, and `ALLOWED_ORIGINS=https://support.yourdomain.com` in `.env`.
2. Restart the API container: `docker compose up -d api`.
3. Enable a host firewall allowing only SSH, HTTP, and HTTPS:

```bash
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

## 7. Security audit summary

| Control | Status | Details |
|---|---|---|
| Email OTP authentication | Implemented | Passwordless 6-digit HMAC-hashed OTP, 10-min expiry, 5-attempt lockout, single-use, 60s resend cooldown, anti-enumeration, signed `HttpOnly; SameSite=Lax; Secure` cookie, server-side revocation on logout (`AUTH_REQUIRED=true` in Compose) |
| CSRF origin protection | Implemented | Rejects cross-origin `POST` requests to `/chat` and `/auth/*` (`403`) |
| Shared rate limiting | Implemented | Sliding-window SQLite WAL backend (`RATE_LIMIT_BACKEND=sqlite`) in Compose for multi-worker sharing on one host, with separate buckets for `/chat`, `/auth/request-otp`, and `/auth/verify-otp` |
| Pinned Ollama image tag | Implemented | `${OLLAMA_IMAGE:-ollama/ollama:0.40.26}` (supports `@sha256:...` digest override) |
| Deterministic order-tracking handler | Implemented | Avoids `3B` verifier negation false rejections on `order_tracking.txt` without weakening the verifier |
| Trusted-source SHA-256 verification | Implemented | Enforced at build time (`Dockerfile`), ingestion, and every retrieved chunk |
| Read-only policy docs in container | Implemented | `/app/data/raw`, `/app/backend/app`, `/app/frontend` owned by `root`, non-writable by `appuser` |
| Non-root container + dropped caps | Implemented | `appuser` (UID `10001`), `cap_drop: [ALL]`, `no-new-privileges:true` |
| Ollama network isolation | Implemented | No published ports for `ollama`; reachable only on `internal_net` |
| API bind address | Implemented | Bound to `127.0.0.1:8000` by default for reverse proxy termination |
| Request body size limit | Implemented | `MAX_REQUEST_BODY_BYTES=16384` checked via both `Content-Length` and actual body length (`413`) |
| Ollama request timeout | Implemented | `OLLAMA_TIMEOUT_SECONDS=60` prevents worker starvation on hung inference |
| Security headers & strict CSP | Implemented | `CSP` (no `'unsafe-inline'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, `Cache-Control: no-store` on `/chat` and `/auth/*` |
| Error disclosure prevention | Implemented | Raw `ResponseError` details logged server-side; generic message returned to clients |
| API docs toggle | Implemented | `ENABLE_API_DOCS=false` in `docker-compose.yml` |
| Frontend XSS safety | Implemented | `textContent` only; `rows` auto-resize instead of inline `style` attributes |
| Control-char input validation | Implemented | Rejects null bytes and non-whitespace ASCII control chars (`400`) |

## 8. Remaining multi-host / enterprise considerations

- **Multi-host rate limiting:** SQLite WAL shares limits across workers on a single host; for multi-node/Kubernetes scaling, enforce rate limiting at Redis or your edge proxy (e.g., Cloudflare/Nginx).
- **Supply-chain digest pin:** Override `OLLAMA_IMAGE` with an exact `ollama/ollama@sha256:...` digest for immutable deployments.
- **Centralized observability:** Add external log shipping/alerting if running publicly long-term.
