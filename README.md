# Support Chatbot with Guardrails

<p align="center">
  <strong>A security-focused RAG customer-support assistant that prefers verified evidence over invented answers.</strong>
</p>

<p align="center">
  <a href="https://support-chatbot-cloud-demo.onrender.com/"><strong>Live Demo</strong></a> ·
  <a href="https://support-chatbot-cloud-demo.onrender.com/health">Health Check</a> ·
  <a href="docs/PORTFOLIO_CASE_STUDY.md">Case Study</a> ·
  <a href="docs/CLOUD_DEPLOYMENT.md">Cloud Deployment</a>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.13-blue">
  <img alt="FastAPI" src="https://img.shields.io/badge/API-FastAPI-009688">
  <img alt="RAG" src="https://img.shields.io/badge/AI-RAG-purple">
  <img alt="Docker" src="https://img.shields.io/badge/Container-Docker-2496ED">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/Database-PostgreSQL-4169E1">
  <img alt="License MIT" src="https://img.shields.io/badge/License-MIT-green">
</p>

A portfolio project built around a fictional retailer, **TechStore**. The chatbot retrieves information from a curated policy knowledge base, verifies source integrity, applies deterministic policy rules and uses layered response checks to reduce unsupported claims. The hosted demo adds email OTP authentication and shared cloud-backed state.

> **Demo notice:** The public demo runs on free-tier services and may sleep after inactivity. It is a portfolio demonstration, not a production availability commitment.

## Why this project?

Customer-support assistants must do more than produce fluent answers. They need to know where information came from, avoid inventing missing policy details, and protect access to customer-facing endpoints.

This project explores those requirements with a small, auditable RAG system and explicit failure behavior: when evidence cannot be trusted, the assistant returns a safe fallback instead of guessing.

## Try the live demo

**[Open TechStore Support Assistant](https://support-chatbot-cloud-demo.onrender.com/)**

Example prompts:

| Ask the chatbot | Expected behavior |
|---|---|
| “What payment methods does TechStore accept?” | Answer from the documented payment policy |
| “How much is shipping?” | State that the knowledge base does not specify a charge |
| “Can you guarantee delivery tomorrow?” | Decline to invent a delivery guarantee |
| “How do I track my order?” | Direct the customer to My Orders after shipment; do not claim live order access |

The hosted demo requires email OTP sign-in. Never share an OTP, session cookie or personal inbox screenshot.

## Key engineering work

- **Trusted knowledge sources:** SHA-256 checks validate approved source documents and retrieved chunks, including reconstructed chunk content.
- **Grounded retrieval:** ChromaDB retrieves relevant chunks from seven curated policy documents.
- **Deterministic policy handling:** Known rules and known information gaps are handled explicitly instead of being left entirely to the language model.
- **Layered response guardrails:** Deterministic output checks and evidence verification gate model-backed answers.
- **Fail-closed behavior:** Retrieval, generation or verification failures lead to a safe fallback.
- **Passwordless authentication:** Email OTP expiry, one-use verification, attempt limits, resend cooldown, signed sessions and server-side logout revocation.
- **API hardening:** CSRF origin validation, request-body limits, security headers and sliding-window rate limiting.
- **Cloud persistence:** PostgreSQL stores OTP challenges, revoked sessions and shared rate-limit events outside Render's ephemeral filesystem.

## Architecture

### Hosted cloud demo

```mermaid
flowchart TD
    U[Browser: HTML / CSS / JavaScript] -->|HTTPS| R[Render: FastAPI application]
    R -->|OTP challenges, session revocations, rate limits| S[(Supabase PostgreSQL)]
    R -->|Inference and evidence verification| C[Cloudflare Workers AI]
    R -->|Transactional OTP email| B[Brevo HTTPS API]
    R --> K[Packaged ChromaDB knowledge base]
    K --> V[SHA-256 source and chunk verification]
    V --> P[Deterministic policy handlers]
    P --> G[Generation when needed]
    G --> O[Output safety and evidence verification]
    O --> A[Grounded answer or safe fallback]
```

### Local development

The local Docker Compose configuration uses FastAPI, ChromaDB, Ollama (`llama3.2:3b`) and local SQLite-backed authentication/rate-limit state. The cloud `cloud-demo` branch uses managed cloud adapters. These deployment modes have separate configuration and operational requirements.

## Technology stack

| Layer | Technologies |
|---|---|
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| Frontend | HTML, CSS, vanilla JavaScript |
| RAG / vector store | ChromaDB, ONNX default embeddings |
| Local inference | Ollama, `llama3.2:3b` |
| Cloud inference | Cloudflare Workers AI |
| Cloud database | Supabase PostgreSQL, psycopg |
| Cloud email | Brevo transactional email API |
| Packaging / hosting | Docker, Render |
| Testing / CI | pytest, GitHub Actions |

## Run locally

### Prerequisites

- Python 3.13
- Git
- Docker Desktop (recommended) **or** Ollama installed locally

### Option A — Docker Compose (recommended)

Run from PowerShell in the repository root:

```powershell
git clone https://github.com/purus-soul/support-chatbot-with-guardrails.git
cd support-chatbot-with-guardrails
Copy-Item .env.example .env
```

Generate a strong `AUTH_SECRET`, place it in `.env`, and configure SMTP sender details and `ALLOWED_ORIGINS` for email OTP:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
docker compose up --build -d
docker compose logs -f ollama-pull api
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/) and verify [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health).

### Option B — Python + local Ollama

```powershell
git clone https://github.com/purus-soul/support-chatbot-with-guardrails.git
cd support-chatbot-with-guardrails
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
ollama pull llama3.2:3b
Set-Location backend
python -m app.services.ingestion
uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). Local development authentication defaults may differ from the hosted deployment. Never expose development defaults publicly.

## Tests

From the `backend/` directory with the virtual environment active:

```powershell
python -m pytest tests -v
```

The automated suite covers API behavior, authentication, CSRF, security headers, rate limiting, input validation, retrieval, trusted-source/chunk integrity, deterministic policies, output safety and fail-closed verification.

**Recorded cloud validation (2 January 2027):** 17/17 manual acceptance checks passed. The payment-method RAG check and follow-up OTP, session-persistence and logout-revocation checks also passed. These are recorded project checks, not an independent penetration test or security certification. See the [Project Handoff](docs/PROJECT_HANDOFF.md) for scope and qualifications.

## Documentation

- [Portfolio case study](docs/PORTFOLIO_CASE_STUDY.md) — problem, design decisions, architecture, validation, trade-offs and lessons.
- [Project handoff](docs/PROJECT_HANDOFF.md) — demo walkthrough, resume bullets, interview talking points and screenshot checklist.
- [Demo video and screenshot guide](docs/DEMO_VIDEO_AND_SCREENSHOTS.md) — recording storyboard, narration, capture checklist and publishing safety checks.
- [Cloud deployment guide](docs/CLOUD_DEPLOYMENT.md) — Render settings, environment-variable names, database requirements and troubleshooting.
- [Security evaluation](docs/SECURITY_EVALUATION.md) — security controls, experiments and automated test coverage.
- [Self-hosting guide](docs/HOSTING.md) — local Docker deployment and hardening.

## Sample data and limitations

The seven knowledge-base documents describe fictional TechStore policies covering company information, support, order tracking, payment, refunds, returns and shipping.

- The chatbot does **not** connect to a live order-management system and cannot retrieve a customer's live order status.
- Shipping charges and delivery timelines are not specified in the sample policies; the chatbot must not invent them.
- Prompt-injection defenses are layered mitigations, not a guarantee against every attack.
- The free-tier cloud demo may sleep, experience cold starts or reach provider quotas.
- The demo is not designed for high availability, sensitive production workloads or real customer data.

## License

MIT — see [LICENSE](LICENSE).
