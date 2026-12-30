# Self-Hosting & Security Guide (Docker Compose + Ollama)

This project runs locally with **FastAPI + ChromaDB + Ollama (`llama3.2:3b`)** and ships with a hardened `Dockerfile` and `docker-compose.yml` for self-hosting on a VPS.

## 1. Recommended server specs

- **CPU:** 2–4 vCPUs (x86_64 or ARM64; Oracle Cloud Always Free ARM, Hetzner, or DigitalOcean work well).
- **RAM:** **6–8 GB recommended** (minimum ~4–6 GB: ~2–4 GB for Ollama + `llama3.2:3b`, ~1 GB for FastAPI + ChromaDB ONNX embeddings).
- **Disk:** 15+ GB (container images + ~2 GB model weights).
- **OS:** Ubuntu 22.04/24.04 LTS with Docker Engine + Compose v2.

## 2. Quick start with Docker Compose

From the repository root on the server:

```bash
cp .env.example .env
docker compose up --build -d
```

What happens automatically:

1. `ollama` starts on the private `internal_net` bridge network with **no published host ports**.
2. `ollama-pull` downloads `llama3.2:3b` into the persistent `ollama_models` volume and exits.
3. `Dockerfile` runs `python -m app.services.ingestion` **during the image build**, failing the build if any `data/raw/*.txt` file fails SHA-256 verification.
4. `api` starts as non-root `appuser` (UID `10001`) with `data/raw/` locked read-only, `cap_drop: [ALL]`, `no-new-privileges:true`, `--no-server-header`, no `--reload`, and bound only to `127.0.0.1:8000`.

Verify health:

```bash
curl http://127.0.0.1:8000/health
```

## 3. Public HTTPS with Caddy (recommended)

Do **not** expose port `8000` or `11434` directly to the internet. Place Caddy in front of `127.0.0.1:8000` for automatic TLS:

```caddyfile
support.yourdomain.com {
    reverse_proxy 127.0.0.1:8000 {
        header_up X-Forwarded-For {remote_host}
    }
    encode gzip
}
```

When using Caddy on the same host, set `TRUST_PROXY_HEADERS=true` in `.env` (so rate limiting uses the real client IP) and restart:

```bash
docker compose up -d api
```

Enable a host firewall allowing only SSH, HTTP, and HTTPS:

```bash
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

## 4. Security audit summary

| Control | Status | Details |
|---|---|---|
| Email OTP authentication | Implemented | Passwordless 6-digit HMAC-hashed OTP, expiry, 5-attempt lockout, single-use, resend cooldown, anti-enumeration, signed `HttpOnly; SameSite=Lax; Secure` cookie, server-side revocation on logout (`AUTH_REQUIRED=true` in Compose) |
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

## 5. Remaining multi-host / enterprise considerations

- **Multi-host rate limiting:** SQLite WAL shares limits across workers on a single host; for multi-node/Kubernetes scaling, enforce rate limiting at Redis or your edge proxy (e.g., Cloudflare/Nginx).
- **SMTP configuration:** Set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM_EMAIL` in `.env` so OTP codes are delivered over TLS. Never commit `.env` or set `AUTH_DEV_LOG_OTP=true` in production.
- **Supply-chain digest pin:** Override `OLLAMA_IMAGE` with an exact `ollama/ollama@sha256:...` digest for immutable deployments.
- **Centralized observability:** Add external log shipping/alerting if running publicly long-term.
