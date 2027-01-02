# Support Chatbot with Guardrails

A security-focused retrieval-augmented customer-support chatbot for a fictional retailer, TechStore. The project combines trusted-source integrity checks, deterministic policy handling, layered LLM guardrails, email OTP authentication and shared rate limiting.

<details>
<summary><strong>Live cloud demo</strong></summary>

- **Application:** https://support-chatbot-cloud-demo.onrender.com/
- **Health:** https://support-chatbot-cloud-demo.onrender.com/health
- **Deployment branch:** `cloud-demo`

The public demo runs on free-tier services and may sleep after inactivity. It is a portfolio demonstration, not a production availability commitment.
</details>

## Project highlights

- **Grounded RAG:** Retrieves relevant information from a curated TechStore knowledge base using ChromaDB.
- **Trusted-source integrity:** Checks approved source files and retrieved chunks against SHA-256 hashes and reconstructed chunk content.
- **Deterministic policy handling:** Answers documented returns and order-tracking rules directly, and explicitly declines to invent details absent from policy documents.
- **Layered response guardrails:** Applies deterministic output checks and evidence verification, with fail-closed fallback behavior.
- **Passwordless authentication:** Email OTP with expiry, one-use codes, attempt limits, resend cooldown, signed session cookies and server-side logout revocation.
- **API protections:** CSRF origin checks, request-body limits, security headers and sliding-window rate limiting.
- **Two deployment modes:** Local Docker/Ollama and hosted cloud demo using managed services.

## Architecture

```text
Browser (HTML / CSS / JavaScript)
             |
             v
       FastAPI application
             |
      Security middleware
      - CSRF / origin checks
      - request-size limits
      - rate limiting
             |
      Email OTP / session auth
             |
             v
       RAG orchestration
       - query expansion
       - ChromaDB retrieval
       - SHA-256 source + chunk checks
       - deterministic policy handlers
             |
       LLM answer generation
             |
       output safety + evidence verification
             |
       grounded answer or safe fallback

Cloud adapters:
  FastAPI --> Supabase PostgreSQL (OTP, revocations, rate limits)
  FastAPI --> Cloudflare Workers AI (LLM inference)
  FastAPI --> Brevo HTTPS API (OTP email)

Local adapters:
  FastAPI --> SQLite (local auth / rate limits)
  FastAPI --> Ollama (llama3.2:3b)
```

## Technology stack

| Area | Technologies |
|---|---|
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| Frontend | HTML, CSS, vanilla JavaScript |
| RAG / vector store | ChromaDB, ONNX default embeddings |
| Local LLM | Ollama, `llama3.2:3b` |
| Cloud LLM | Cloudflare Workers AI |
| Cloud database | Supabase PostgreSQL, psycopg |
| Email | Brevo transactional email API (cloud); SMTP adapter (local) |
| Deployment | Docker, Render |
| Testing / CI | pytest, GitHub Actions |

## Run locally

### Prerequisites

- Python 3.13
- Git
- Docker Desktop (recommended) **or** Ollama installed locally

### Option A — Docker Compose

From PowerShell in the repository root:

```powershell
git clone https://github.com/purus-soul/support-chatbot-with-guardrails.git
cd support-chatbot-with-guardrails
Copy-Item .env.example .env
```

Generate a strong `AUTH_SECRET` locally and set it in `.env`. Configure SMTP sender details and `ALLOWED_ORIGINS` for email OTP before starting:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
docker compose up --build -d
docker compose logs -f ollama-pull api
```

Open http://127.0.0.1:8000/ and check http://127.0.0.1:8000/health.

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

Open http://127.0.0.1:8000/ . For local development, authentication defaults to disabled unless configured. Never use development defaults for a public deployment.

## Cloud deployment

The `cloud-demo` branch is deployed on Render and uses Supabase PostgreSQL, Cloudflare Workers AI and Brevo. The service uses a dedicated restricted PostgreSQL runtime role and role-scoped RLS policies.

See **[Cloud Demo Deployment Guide](docs/CLOUD_DEPLOYMENT.md)** for the architecture, Render settings, environment-variable names, database requirements, verification steps and free-tier limitations.

See **[Project Handoff](docs/PROJECT_HANDOFF.md)** for the portfolio description, resume bullets, validation record and demo walkthrough.

## Tests

From the `backend/` directory with the virtual environment active:

```powershell
python -m pytest tests -v
```

The suite covers API routes, authentication, CSRF, security headers, rate limiting, input validation, retrieval, trusted-source/chunk integrity, deterministic policies, output safety and fail-closed verification.

The cloud deployment's recorded acceptance run on 2 January 2027 passed 17/17 manual checks. The payment-method RAG check and follow-up OTP/session/logout checks also passed. See the handoff guide for the scope and limitations of those results.

## Sample knowledge base and limitations

The sample knowledge base contains seven fictional TechStore policy documents covering company information, support, order tracking, payment, refunds, returns and shipping.

- These are fictional policies, not the policies of a real retailer.
- The chatbot does **not** connect to a live order-management system and cannot retrieve a customer's live order status.
- Shipping charges and delivery timelines are not specified in the sample policies; the chatbot should not invent them.
- Prompt-injection mitigations are defense in depth, not a guarantee against every attack.
- The free-tier cloud demo may sleep, experience cold starts or reach provider quotas. It is not designed for high availability or sensitive production workloads.
- Do not add real customer data, secrets or confidential documents to the sample knowledge base.

## Local hosting and security

For the hardened local Docker Compose deployment, reverse-proxy HTTPS setup, server sizing and local security controls, see [Self-Hosting & Security Guide](docs/HOSTING.md).

## License

MIT — see [LICENSE](LICENSE).
