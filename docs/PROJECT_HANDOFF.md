# Project Handoff — Support Chatbot with Guardrails

## Project summary

A security-focused customer-support chatbot prototype for a fictional retailer, TechStore. It combines retrieval-augmented generation (RAG), integrity-checked knowledge sources, deterministic policy handling, email OTP authentication, shared rate limiting and layered response guardrails.

**Repository:** https://github.com/purus-soul/support-chatbot-with-guardrails  
**Cloud branch:** `cloud-demo`  
**Live demo:** https://support-chatbot-cloud-demo.onrender.com/

## What it demonstrates

- Building a FastAPI application with a lightweight browser frontend.
- Grounding answers in a curated knowledge base rather than allowing unrestricted model claims.
- Verifying approved source documents and retrieved chunks with SHA-256 integrity checks.
- Handling known policy rules and documented knowledge gaps deterministically.
- Applying output-safety checks and a separate evidence-verification step, with fail-closed behavior.
- Implementing passwordless email OTP, signed sessions, server-side logout revocation and CSRF protections.
- Applying request-size limits, security headers and sliding-window rate limits.
- Operating the same application in a local Docker/Ollama configuration and a cloud-demo configuration using hosted services.

## Technology stack

| Layer | Technology |
|---|---|
| API | Python, FastAPI, Pydantic, Uvicorn |
| Frontend | HTML, CSS, vanilla JavaScript |
| Retrieval | ChromaDB, ONNX default embeddings |
| Local inference | Ollama, `llama3.2:3b` |
| Cloud inference | Cloudflare Workers AI |
| Cloud database | Supabase PostgreSQL |
| OTP email (cloud) | Brevo transactional email API |
| Container | Docker |
| Hosting | Render |
| Quality | pytest, GitHub Actions |

## Security and reliability highlights

- SHA-256 allowlisting for trusted knowledge files and validation of retrieved chunk provenance/content.
- Prompt-injection-aware retrieval framing, deterministic checks, evidence verification and safe fallback responses.
- OTP expiry, one-use semantics, attempt limits and resend cooldown.
- HMAC-signed session cookies and server-side revocation on logout.
- CSRF origin checks, security headers and bounded request bodies.
- PostgreSQL-backed shared rate limiting for the cloud deployment.
- A restricted database runtime role with table-scoped grants and role-specific RLS policies.

Security controls are defense in depth; they are not proof that all attacks are prevented. The LLM verifier is not a cryptographic trust boundary.

## Validation record

As recorded on 2 January 2027:

- GitHub Actions backend tests and Docker build passed for the deployed cloud branch.
- 17/17 manual cloud acceptance checks passed.
- Payment-method knowledge-base check passed.
- OTP login, session persistence, logout revocation and a follow-up OTP cycle passed.
- Targeted Render logs for the follow-up test window contained no warning/error entries.

The README and deployment guide should be updated whenever test counts, deployment configuration or provider quotas change. Do not present historical results as a guarantee for later builds.

## Known limitations

- TechStore and its policy documents are fictional sample data.
- There is no integration with a real order-management system; the chatbot cannot see live orders.
- The public demo uses free-tier services and may sleep, have cold starts, or hit provider quotas.
- Supabase Free is not a substitute for a tested production backup/restore strategy.
- Prompt-injection defenses are layered mitigations, not a formal security proof.
- The current project is a portfolio/security prototype, not a production-ready service for real customer data.

## Portfolio description

**Short version**

Built a security-focused RAG customer-support chatbot using FastAPI, ChromaDB and LLM inference, with SHA-256 source integrity checks, deterministic policy guardrails, email OTP authentication, CSRF protection, shared rate limiting and a deployed cloud demo.

**Resume bullets**

- Engineered a FastAPI-based RAG chatbot with ChromaDB retrieval and local/cloud LLM provider configurations.
- Implemented SHA-256 verification for trusted knowledge documents and retrieved chunks, plus deterministic policy handlers and fail-closed response verification.
- Added passwordless email OTP authentication, signed sessions, logout revocation, CSRF checks, security headers and PostgreSQL-backed rate limiting.
- Containerized and deployed a cloud demo using Render, Supabase PostgreSQL, Cloudflare Workers AI and Brevo; validated core flows with automated CI and manual acceptance tests.

## Demo walkthrough

1. Open the live demo and show the sign-in screen.
2. Request an email OTP and complete sign-in. Do not record or share the OTP itself.
3. Ask a supported policy question, such as accepted payment methods.
4. Ask about shipping charges or guaranteed delivery to demonstrate that missing policy information is not invented.
5. Ask how to track an order and show that the answer directs customers to My Orders without claiming live order access.
6. Show the response metadata/source information where available.
7. Refresh the page to demonstrate session persistence, then log out and confirm the session is revoked.

## Screenshot checklist

Capture these screenshots directly from the live browser after confirming the current deployment:

- `01-login-screen.png` — sign-in screen, with no personal email address visible.
- `02-chat-interface.png` — empty or neutral chat interface.
- `03-verified-answer.png` — supported policy answer with source/response metadata visible.
- `04-safe-fallback.png` — unsupported shipping/guarantee question handled without invented details.
- `05-deployment-health.png` — Render deployment marked live and the public health endpoint, with account identifiers and settings hidden.

Before publishing screenshots, remove email addresses, OTPs, cookies, tokens, API keys, database URLs, dashboard account IDs and any other private information.
