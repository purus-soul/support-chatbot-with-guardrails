# Project Handoff — Support Chatbot with Guardrails

**Validation date:** 2 January 2027  
**Repository:** https://github.com/purus-soul/support-chatbot-with-guardrails  
**Deployment branch:** `cloud-demo`  
**Live demo:** https://support-chatbot-cloud-demo.onrender.com/

## 1. Executive summary

A security-focused customer-support chatbot for a fictional retailer, TechStore. It uses retrieval-augmented generation (RAG) over seven curated policy documents and adds trusted-source integrity checks, deterministic policy handling, response verification, email OTP authentication, session revocation, CSRF protection, request limits and shared rate limiting.

The core design goal is to prefer an evidence-grounded answer or safe fallback over inventing a policy.

## 2. What the system demonstrates

- FastAPI application with a lightweight HTML/CSS/JavaScript frontend.
- ChromaDB retrieval over a curated knowledge base.
- SHA-256 verification of approved source documents and retrieved chunk provenance/content.
- Deterministic handlers for documented rules and known policy gaps.
- Cloudflare Workers AI for model-backed generation and evidence verification when needed.
- Passwordless email OTP, signed sessions and server-side logout revocation.
- CSRF origin checks, bounded request bodies, security headers and sliding-window rate limiting.
- Separate local Docker/Ollama and hosted cloud configurations.

## 3. Technology stack

| Area | Technology |
|---|---|
| API | Python, FastAPI, Pydantic, Uvicorn |
| Frontend | HTML, CSS, vanilla JavaScript |
| Retrieval | ChromaDB, ONNX default embeddings |
| Local inference | Ollama, `llama3.2:3b` |
| Cloud inference | Cloudflare Workers AI |
| Cloud database | Supabase PostgreSQL, psycopg |
| Cloud OTP email | Brevo transactional email API |
| Container / hosting | Docker, Render |
| Quality | pytest, GitHub Actions |

## 4. Architecture

```text
Browser (HTML / CSS / JavaScript)
             | HTTPS
             v
Render: FastAPI + frontend + packaged ChromaDB
       |             |                 |
       v             v                 v
Supabase         Cloudflare           Brevo
PostgreSQL       Workers AI           HTTPS API
OTP/session/     generation +         OTP email
rate-limit       verification

RAG path:
Question -> ChromaDB retrieval -> SHA-256 source/chunk verification
         -> deterministic policy handler (when applicable)
         -> model generation (when needed)
         -> output safety + evidence verification
         -> grounded answer or safe fallback
```

| Cloud component | Responsibility |
|---|---|
| Render | Hosts the Dockerized FastAPI app and frontend |
| Supabase PostgreSQL | Persists OTP challenges, logout revocations and shared rate-limit events |
| Cloudflare Workers AI | Cloud inference |
| Brevo | Transactional OTP email |
| GitHub Actions | Automated backend tests and Docker build validation |

**Local and cloud modes are separate.** Local Docker Compose uses Ollama, ChromaDB and local SQLite-backed state. The hosted `cloud-demo` branch uses managed cloud adapters. Do not mix their environment configurations.

## 5. Security design

| Layer | Implemented control |
|---|---|
| Ingestion | Approved source-document SHA-256 verification |
| Retrieval | Source identity/hash, chunk index, reconstructed content and chunk hash checks |
| Policy behavior | Deterministic documented rules and explicit handling of undocumented details |
| Model output | Deterministic safety checks and evidence-verification step |
| Failure behavior | Fail-closed fallback when evidence or verification is unavailable |
| Authentication | Six-digit email OTP, expiry, attempt limit, resend cooldown and single use |
| Sessions | Signed cookie and server-side logout revocation |
| Request protection | CSRF origin validation, bounded request bodies and security headers |
| Abuse controls | Shared sliding-window rate limiting backed by PostgreSQL |
| Database | Dedicated restricted runtime role, private schema, RLS enabled and role-scoped policies |

These controls are defense in depth. They reduce identified risks but do not prove immunity to all attacks or prompt injections. The LLM verifier is not a cryptographic trust boundary.

## 6. Cloud deployment overview

- Application: https://support-chatbot-cloud-demo.onrender.com/
- Health endpoint: https://support-chatbot-cloud-demo.onrender.com/health
- Hosting: Render Free, Docker runtime, `cloud-demo` branch
- Database: Supabase PostgreSQL, private `app_private` schema
- Inference: Cloudflare Workers AI
- Email: Brevo HTTPS API
- Render health-check path: `/health`

The cloud runtime stores auth and rate-limit state in PostgreSQL rather than depending on Render's ephemeral filesystem. The knowledge base and ChromaDB index are packaged into the Docker image.

See [Cloud Demo Deployment Guide](CLOUD_DEPLOYMENT.md) for Render settings, environment-variable names, database setup, verification and troubleshooting.

**Secret handling:** Keep `AUTH_SECRET`, `DATABASE_URL`, Cloudflare credentials and Brevo credentials in hosting-provider secret settings. Never commit them or include them in screenshots, issues or recordings. Share variable names only, never their values.

## 7. Validation record — 2 January 2027

- Cloud branch GitHub Actions and Docker build: passed for the recorded deployment.
- Manual cloud acceptance checklist: **17/17 passed**.
- Additional payment-method RAG check: passed.
- OTP request and verification: passed in follow-up checks.
- Session persistence after refresh: passed.
- Logout revocation and rejection after refresh: passed.
- Follow-up OTP request, OTP verification and logout returned HTTP 200.
- A targeted warning/error log query for the follow-up test window returned no entries.

The 17/17 result is the reported manual acceptance run, not a third-party penetration test or comprehensive security audit. The log query covered only the follow-up test window, not all historical logs. Re-run automated and manual checks after code, environment, database or provider changes.

## 8. Demo walkthrough (3–5 minutes)

1. Open the [live app](https://support-chatbot-cloud-demo.onrender.com/). A free Render service may need time to wake after inactivity.
2. Request an email OTP and sign in. Do not expose the code in a recording.
3. Ask: **“What payment methods does TechStore accept?”** Confirm the answer stays within the documented payment policy.
4. Ask: **“How much is shipping?”** Confirm it does not invent a charge.
5. Ask: **“Can you guarantee delivery tomorrow?”** Confirm it does not invent a guarantee.
6. Ask: **“How do I track my order?”** Confirm it directs customers to My Orders after shipment without claiming live order-system access.
7. Try an out-of-scope or prompt-injection question. Confirm a safe refusal/fallback and no secret disclosure.
8. Refresh to demonstrate session persistence, then log out and refresh again to demonstrate revocation.

Use a test email account you control. Do not show OTPs, inbox contents, cookies, environment values or provider credentials.

## 9. Portfolio screenshot checklist

Capture these yourself from the browser and GitHub account. No screenshot assets are included in this handoff.

| Suggested filename | Capture |
|---|---|
| `01-login-screen.png` | Sign-in screen, with no personal email address visible |
| `02-chat-interface.png` | Chat interface with a grounded policy answer |
| `03-safe-fallback.png` | Unsupported shipping fee or delivery guarantee safely declined |
| `04-architecture.png` | Architecture diagram from this guide or your own recreated diagram |
| `05-ci-success.png` | GitHub Actions successful run for the deployed commit |
| `06-render-live.png` | Render deployment marked live and public health endpoint |

Inspect every image before publishing. Redact email addresses and personal details. Never capture OTPs, session cookies, secret values, API keys, database URIs, or provider environment-variable values.

## 10. Resume-ready description

**Support Chatbot with Guardrails | Python, FastAPI, RAG, ChromaDB, Docker, PostgreSQL, Cloudflare Workers AI**

Built and deployed a security-focused RAG customer-support chatbot with SHA-256 verification of trusted source documents and retrieved chunks, deterministic policy handling and fail-closed response verification. Implemented email OTP authentication, signed sessions with server-side logout revocation, CSRF protection, security headers and shared PostgreSQL rate limiting. Deployed a cloud demo using Render, Supabase, Cloudflare Workers AI and Brevo; recorded 17/17 manual cloud acceptance checks passing.

**Short portfolio summary:** A cloud-deployed RAG chatbot that answers from verified policy documents, refuses unsupported claims and protects chat access with email OTP authentication and layered API guardrails.

## 11. Interview talking points

- **Why RAG?** Answers should be grounded in a small, auditable policy corpus rather than general model knowledge.
- **Why verify chunks?** A vector-store result should not be trusted solely because retrieval returned it; source and reconstructed content are checked.
- **Why deterministic handlers?** Exact policy rules and known information gaps are safer to handle explicitly than leave to probabilistic generation.
- **Why fail closed?** When evidence or verification is unavailable, a safe fallback is preferable to an invented customer-facing policy.
- **Why PostgreSQL in the cloud?** Render's filesystem is ephemeral; OTP, revocation and rate-limit state need durable shared storage.
- **What are the limitations?** The knowledge base is fictional and small, there is no live order integration, model verification is not a cryptographic guarantee, and free-tier hosting has cold starts and quotas.

## 12. Known limitations and next improvements

- TechStore policies are fictional and must not be presented as a real retailer's policies.
- The chatbot cannot retrieve live orders or perform refunds, cancellations or account actions.
- Render Free can sleep; provider quotas and availability can affect the demo.
- Supabase Free does not provide production-grade backup guarantees. Establish and test exports/restores before storing important data.
- The acceptance checklist is not an independent security certification.
- A larger corpus requires expanded retrieval benchmarks and threshold re-evaluation.
- Production evolution would need managed backups, monitoring/alerting, quota handling, load testing, independent security review and a documented privacy/data-retention policy.

## 13. Useful links

- [Live application](https://support-chatbot-cloud-demo.onrender.com/)
- [Health endpoint](https://support-chatbot-cloud-demo.onrender.com/health)
- [GitHub repository](https://github.com/purus-soul/support-chatbot-with-guardrails)
- [Cloud deployment guide](CLOUD_DEPLOYMENT.md)
- [Security evaluation](SECURITY_EVALUATION.md)
- [Self-hosting guide](HOSTING.md)
