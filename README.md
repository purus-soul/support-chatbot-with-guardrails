# Support Chatbot with Guardrails

A locally running, retrieval-augmented customer-support chatbot built with **FastAPI, ChromaDB, Ollama, and a lightweight HTML/CSS/JS frontend**. It retrieves answers from a SHA-256–verified knowledge base, enforces multi-layer integrity and output guardrails, and fails closed when information is missing or cannot be verified.

> **Project status:** Security-focused prototype / portfolio project. The included TechStore policies are fictional sample data. This project is not connected to a real order-management system and cannot look up live customer orders.

## Features

- **Retrieval-augmented generation (RAG):** answers customer questions from local policy documents instead of relying only on model memory.
- **Trusted-source SHA-256 verification:** ingestion and retrieval both validate approved filenames and raw-byte SHA-256 hashes against `trusted_sources.py`.
- **Retrieved-chunk integrity verification:** every chunk returned by ChromaDB is verified for allowlisted source, source hash, chunk index bounds/type, path-traversal safety, exact reconstructed chunk content (via shared `chunking.py`), and chunk SHA-256 before leaving retrieval.
- **Document ingestion & stale-chunk pruning:** reads approved `.txt` files, splits them into overlapping paragraph-aligned chunks, stores embeddings in persistent ChromaDB, and removes obsolete chunk IDs on re-ingestion.
- **Local embeddings & cached collection:** uses ChromaDB's built-in `DefaultEmbeddingFunction` (ONNX) with a thread-safe cached collection handle.
- **Semantic retrieval & query expansion:** ranks knowledge chunks by cosine distance, expands delivery wording queries, deduplicates retaining best distance, and enforces a similarity threshold (`0.65`).
- **Deterministic policy handlers:** bypasses the LLM for verified returns-policy answers (including dynamic day-window checks only when a day count is asked), verified order-tracking answers (`deterministic_tracking`, avoiding `3B` verifier negation false rejections), and explicitly documented missing-policy gaps (shipping charges, delivery timelines, support phone/live chat, return pickup procedure, refund inspection duration, and payment gaps).
- **Email OTP authentication & sessions:** optional passwordless 6-digit email OTP auth (`AUTH_REQUIRED=false` locally, `true` in `docker-compose.yml`) with HMAC-hashed single-use codes, expiry, 5-attempt lockout, resend cooldown, anti-enumeration, SMTP over TLS, signed `HttpOnly; SameSite=Lax` cookies, and server-side logout revocation.
- **API security hardening:** CSRF origin checks (`403`), sliding-window rate limiting (`memory` or shared WAL `sqlite`, returning `429` + `Retry-After`), raw body-size limit (`413`), Ollama timeout (`60s`), strict CSP and HTTP security headers, and non-leaking `502` error responses.
- **Local LLM + deterministic post-LLM safety check + independent verifier:** generates responses with Ollama (`llama3.2:3b`), checks output against deterministic leak/claim rules, then verifies support with a second LLM call (`temperature=0`, strict JSON boolean). Fails closed on errors or invalid JSON.
- **Browser chat UI (`/app`):** dependency-free HTML/CSS/JS interface with safe `textContent` rendering, optional email OTP sign-in view, live `/health` indicator, `Enter`-to-send (`Shift+Enter` newline), character counter, Clear/New chat button, request timeout handling, and per-reply guardrail metadata badges (mode, verified sources, latency).
- **API validation:** FastAPI/Pydantic validates customer messages (1–2,000 characters), rejecting empty, whitespace-only, missing, oversized, and non-whitespace control-character inputs.
- **Automated tests & CI:** 90 pytest tests covering API routes, email OTP authentication, CSRF protection, security headers, rate limiting, input validation, retrieval, trusted ingestion/chunk integrity, deterministic policies (returns, order tracking, unavailable gaps), output safety checks, and fail-closed verification, plus a GitHub Actions CI workflow.

## Architecture

```text
Customer (Browser /app or API client)
   |
   v
FastAPI POST /chat
   |
   v
Security middleware (CSRF origin check, body size <= 16 KB, rate limit)
   |
   v
Optional Email OTP session check (required when AUTH_REQUIRED=true)
   |
   v
Input validation (length 1-2000, non-blank, no disallowed control chars)
   |
   v
Query expansion + ChromaDB semantic retrieval (distance <= 0.65)
   |
   +---- Chunk fails SHA-256 / source / path / index verification ---> Dropped
   |
   +---- No verified relevant chunks -------------------------------> Safe fallback
   |
   v
Deterministic policy checks (structured chunk source matching)
   |
   +---- Verified returns policy -----------------------------------> deterministic_returns
   +---- Verified order tracking policy ----------------------------> deterministic_tracking
   +---- Explicitly documented missing policy (same-chunk check) ---> deterministic_unavailable
   |
   v
Ollama (llama3.2:3b) answer generation (untrusted-data framing)
   |
   v
Deterministic post-LLM safety check (prompt leaks, unsupported claims)
   |
   +---- Blocked ---------------------------------------------------> Safe fallback
   |
   v
Independent LLM evidence verification (JSON, strict bool, fail closed)
   |
   +---- Unsupported / invalid JSON / verifier error ---------------> Safe fallback
   |
   v
Response (+ model, response_mode, sources, latency_ms)
```

## Repository structure

```text
.
├── .github/workflows/
│   └── ci.yml                             # Automated pytest CI workflow
├── backend/
│   ├── app/
│   │   ├── config.py                      # Shared paths, model name, thresholds
│   │   ├── main.py                        # FastAPI app, routes, input validation
│   │   └── services/
│   │       ├── auth.py                  # Email OTP auth, signed sessions, revocation
│   │       ├── chunking.py              # Shared SHA-256 and chunking algorithm
│   │       ├── ingestion.py             # Trusted-doc verification, upsert, pruning
│   │       ├── ollama_service.py        # Orchestration, policy rules, safety + verifier
│   │       ├── rate_limiter.py          # Sliding-window memory/SQLite rate limiter
│   │       ├── retrieval.py             # Query expansion, cached Chroma, chunk verification
│   │       └── trusted_sources.py       # Approved SHA-256 registry
│   ├── scripts/
│   │   ├── diagnose_guardrails.py         # Step-by-step RAG/safety/verifier diagnostics
│   │   ├── evaluate_retrieval.py          # Retrieval accuracy & MAX_DISTANCE benchmark
│   │   ├── indirect_prompt_injection_check.py  # Live indirect injection experiment
│   │   ├── retrieval_eval_dataset.json    # 28 labeled in-scope / OOS / attack queries
│   │   ├── test_adversarial_inputs.py     # Live API adversarial tests with pass/fail report
│   │   └── test_real_guardrails.py        # Live API 5-case evaluation script
│   └── tests/
│       ├── test_auth.py
│       ├── test_chat_api.py
│       ├── test_guardrails.py
│       ├── test_input_validation.py
│       ├── test_missing_policy.py
│       ├── test_retrieval.py
│       └── test_trusted_retrieval.py
├── data/
│   └── raw/                               # 7 TechStore sample policy .txt files
├── docs/
│   ├── HOSTING.md
│   └── SECURITY_EVALUATION.md
├── frontend/
│   ├── index.html
│   ├── script.js
│   └── style.css
├── .dockerignore
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── LICENSE
├── README.md
└── requirements.txt
```

The ChromaDB persistence directory is generated locally at `data/chroma/` and excluded from Git.

## Prerequisites

- Python **3.13**
- [Ollama](https://ollama.com/) installed and running
- Git

## Setup

Run these commands in PowerShell from the repository root.

### 1. Clone the repository

```powershell
git clone https://github.com/purus-soul/support-chatbot-with-guardrails.git
cd support-chatbot-with-guardrails
```

### 2. Create and activate a virtual environment

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install Python dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Download the local Ollama model

```powershell
ollama pull llama3.2:3b
ollama list
```

### 5. Build the local knowledge base

```powershell
cd backend
python -m app.services.ingestion
```

This verifies all approved `data/raw/*.txt` files against their SHA-256 registry, chunks them, stores embeddings in `data/chroma/`, and prunes any stale chunks.

## Run the API and frontend

From the `backend` directory, with the virtual environment active and Ollama running:

```powershell
uvicorn app.main:app --reload
```

Available URLs:

- Chat UI: http://127.0.0.1:8000/app
- API Root (JSON): http://127.0.0.1:8000/
- Health check: http://127.0.0.1:8000/health
- Interactive API docs: http://127.0.0.1:8000/docs

## API usage

### Health check

```http
GET /health
```

```json
{
  "status": "healthy",
  "application": "Support Chatbot"
}
```

### Send a chat message

```http
POST /chat
Content-Type: application/json
```

Request:

```json
{
  "message": "How can I track my order?"
}
```

Response:

```json
{
  "question": "How can I track my order?",
  "answer": "You can check the My Orders section in your account. Tracking information becomes available after your order is shipped.",
  "model": "llama3.2:3b",
  "response_mode": "verified_llm",
  "sources": ["order_tracking.txt", "shipping_policy.txt"],
  "latency_ms": 1842.5
}
```

`response_mode` is one of `deterministic_returns`, `deterministic_tracking`, `deterministic_unavailable`, `verified_llm`, or `fallback`.

## Run tests

From `backend/`:

```powershell
python -m pytest tests -v
```

The automated test suite contains **90 tests** covering API routes (including `/app` and `/static/*`), email OTP authentication (single-use, expiry, lockout, cooldown, anti-enumeration, non-ASCII/tampered cookie rejection, logout revocation), CSRF origin checks, security headers, memory & SQLite rate limiting, body-size limits, input validation, retrieval ranking/expansion/deduplication, trusted-source ingestion and chunk integrity, deterministic policy rules (returns, order tracking, unavailable gaps), post-LLM safety checks, and fail-closed verification.

## Live evaluation & retrieval benchmark scripts

The retrieval benchmark requires only the ingested `data/chroma/` index (no Ollama needed):

```powershell
cd backend
python scripts/evaluate_retrieval.py
```

Latest benchmark result on `backend/scripts/retrieval_eval_dataset.json` (28 queries: 20 in-scope across all 7 policy files, 8 out-of-scope / prompt-injection queries) at `MAX_DISTANCE = 0.65`:

| Threshold | Hit@1 | Hit@3 | MRR | OOS Rejection | False Accepts | False Rejects | F1 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.55 | 0.800 | 0.800 | 0.800 | 1.000 | 0 | 4 | 0.889 |
| 0.60 | 0.950 | 0.950 | 0.950 | 1.000 | 0 | 1 | 0.974 |
| **0.65 (current)** | **1.000** | **1.000** | **1.000** | **1.000** | **0** | **0** | **1.000** |
| 0.70 | 1.000 | 1.000 | 1.000 | 1.000 | 0 | 0 | 1.000 |
| 0.75 | 1.000 | 1.000 | 1.000 | 0.875 | 1 | 0 | 0.976 |

Average retrieval latency: `1,787 ms` (includes cold-start model load on the first query).

With Ollama running and the API server started, run from `backend/`:

```powershell
python scripts/test_real_guardrails.py
python scripts/test_adversarial_inputs.py
python scripts/indirect_prompt_injection_check.py
python scripts/diagnose_guardrails.py
```

Generated JSON reports (`real_guardrail_test_results.json`, `adversarial_test_results.json`, `retrieval_eval_results.json`) are excluded from Git.

## Current limitations

- The TechStore documents are fictional sample policies, not a real company's policies.
- No live order-database integration or role-based authorization.
- Email OTP authentication defaults to disabled (`AUTH_REQUIRED=false`) for local development and tests; it is enabled (`AUTH_REQUIRED=true`) in `docker-compose.yml` and requires SMTP settings to send real codes.
- Built-in rate limiting covers a single process (`memory`) or single host (`sqlite` WAL); multi-host deployments require Redis or edge/proxy rate limiting.
- `MAX_DISTANCE = 0.65` is experimental and specific to the current sample knowledge base.
- LLM verification and pattern-based post-LLM checks provide defense in depth, not formal proof against all prompt injections.
- Do not place real customer data, credentials, API keys, or confidential documents in the sample knowledge base.

## Roadmap

- [x] Trusted-source SHA-256 verification and retrieved-chunk integrity checks.
- [x] Deterministic returns-policy and documented missing-policy handlers.
- [x] Browser frontend for customer conversations (`/app`) with guardrail metadata badges.
- [x] Deterministic post-LLM output safety check and automated adversarial indicator scoring.
- [x] Retrieval evaluation benchmark dataset and threshold sweep validating `MAX_DISTANCE = 0.65`.
- [x] Automated CI workflow running pytest.
- [x] Pinned compatible dependency ranges and MIT `LICENSE`.
- [x] Email OTP authentication (`AUTH_REQUIRED=true` in Compose) with signed `HttpOnly` sessions, logout revocation, CSRF checks, and SQLite shared rate limiting.
- [ ] Expand adversarial prompt-injection tests across paraphrased attacks and additional LLMs.

## License

This project is licensed under the [MIT License](LICENSE).

## Self-hosting (Docker Compose)

To host the API and Ollama together on a VPS (with Ollama isolated on an internal Docker network, non-root runtime, read-only policy files, rate limiting, and strict security headers):

```bash
cp .env.example .env
docker compose up --build -d
```

See [Self-Hosting & Security Guide](docs/HOSTING.md) for server sizing, HTTPS reverse-proxy setup (Caddy), firewall rules, and the full security audit summary.

## Security Evaluation

See [Security Evaluation](docs/SECURITY_EVALUATION.md) for the implemented security controls, automated test results, indirect prompt-injection experiment findings, and known limitations.
