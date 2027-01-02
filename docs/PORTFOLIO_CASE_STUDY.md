# Portfolio Case Study: Support Chatbot with Guardrails

**Project type:** Security-focused AI / RAG application  
**Role:** End-to-end individual project  
**Validation snapshot:** 2 January 2027  
**Repository:** https://github.com/purus-soul/support-chatbot-with-guardrails  
**Live demo:** https://support-chatbot-cloud-demo.onrender.com/  
**Deployment branch:** `cloud-demo`

## 1. The problem

A customer-support chatbot can sound convincing while still being wrong. In a policy-driven setting, inventing a shipping fee, promising an unsupported delivery date, or claiming access to a customer's live order can mislead users and damage trust.

The project goal was to build a small customer-support assistant that answers from an approved knowledge base, checks the integrity of retrieved evidence, handles known policy gaps explicitly and refuses when it cannot support an answer.

The sample business, TechStore, and all policy documents are fictional.

## 2. Product goals

1. Ground answers in a curated, inspectable set of support documents.
2. Detect modified or untrusted source content before it reaches the answer-generation stage.
3. Prefer deterministic handling for exact policy rules and known missing information.
4. Fail safely when retrieval, generation or verification is unavailable.
5. Protect the hosted chat API with authentication and layered request controls.
6. Keep local development possible while providing a separate cloud demonstration.

## 3. Solution overview

The application combines a FastAPI backend, a lightweight browser frontend and a ChromaDB vector store. The RAG path retrieves relevant chunks, verifies source provenance and content integrity, applies deterministic policy handlers where appropriate, and uses model-backed generation and evidence verification for other supported questions.

The cloud demo adds managed services: Render hosts the application, Supabase PostgreSQL stores authentication and rate-limit state, Cloudflare Workers AI provides inference, and Brevo sends OTP email through HTTPS.

## 4. Architecture and request lifecycle

```mermaid
flowchart TD
    Q[User question] --> API[FastAPI request and auth controls]
    API --> RET[ChromaDB retrieval]
    RET --> HASH[Verify trusted source and chunk integrity]
    HASH -->|Invalid or missing evidence| SAFE[Safe fallback]
    HASH -->|Verified evidence| DET[Deterministic policy handler]
    DET -->|Known rule or documented gap| RESP[Policy-grounded response]
    DET -->|LLM answer needed| LLM[Cloudflare Workers AI / local Ollama]
    LLM --> CHECK[Output safety and evidence verification]
    CHECK -->|Supported and safe| RESP
    CHECK -->|Unsupported, invalid or error| SAFE
    RESP --> OUT[Response to browser]
    SAFE --> OUT
```

### Hosted service boundaries

| Service | Responsibility |
|---|---|
| Render | Runs the Dockerized FastAPI app and serves the frontend |
| Supabase PostgreSQL | Stores OTP challenges, revoked session IDs and shared rate-limit events |
| Cloudflare Workers AI | Provides cloud model inference |
| Brevo | Sends transactional OTP email using its HTTPS API |
| GitHub Actions | Runs automated checks and Docker build validation |

The local setup is a distinct deployment mode using Docker Compose, Ollama (`llama3.2:3b`) and local SQLite-backed state. The cloud branch uses managed cloud adapters. The cloud service does not rely on Render's ephemeral filesystem for durable authentication or rate-limit state.

## 5. Important engineering decisions

### Verify the evidence, not just the model answer

A vector database returning a chunk does not by itself prove that the chunk is trustworthy. The implementation validates approved source identity and SHA-256 hashes, checks the recorded chunk index, reconstructs expected chunk content from the original source and verifies the retrieved text and chunk hash.

This makes knowledge-base integrity an explicit part of the request path rather than an assumption.

### Use deterministic logic for policy facts

Exact policy rules and known information gaps are often better handled with deterministic code than a generative model. The application has targeted handlers for returns and order tracking, and explicitly handles unsupported details such as unspecified shipping fees and delivery estimates.

For example, the order-tracking response directs customers to My Orders after shipment but does not claim the chatbot can query a live order-management system.

### Fail closed when evidence is insufficient

Model output is subject to deterministic safety checks and an evidence-verification step. If retrieval, generation or verification fails, or verification output is invalid, the application returns a predefined safe fallback.

The verifier is another model call, not a cryptographic boundary. It can be influenced by malicious context, so the project treats it as one layer in a defense-in-depth design rather than proof of security.

### Persist cloud state outside the application container

A free hosted container can restart and its filesystem is ephemeral. OTP challenges, logout revocations and shared rate-limit events therefore live in Supabase PostgreSQL.

The application connects using a dedicated restricted runtime role. RLS remains enabled, with policies scoped to that role rather than public client roles.

### Choose a practical local/cloud split

Local development uses Ollama and SQLite-oriented adapters. The hosted demo uses Cloudflare Workers AI, Supabase PostgreSQL and Brevo. This lets the project demonstrate both local inference and a cloud deployment without pretending that the free hosted environment has production-grade availability.

## 6. Security controls

| Area | Implemented controls |
|---|---|
| Source trust | SHA-256 allowlisting and retrieved-chunk provenance/content checks |
| RAG safety | Retrieval thresholding, deterministic handlers, output checks and evidence verification |
| Authentication | Email OTP with expiry, one-use semantics, attempt limits and resend cooldown |
| Session security | Signed session cookie and server-side logout revocation |
| Browser/API boundary | CSRF origin validation, request-size bounds and security headers |
| Abuse protection | Sliding-window limits for chat and OTP routes |
| Cloud data | Dedicated restricted PostgreSQL role, private schema and role-scoped RLS policies |
| Error handling | Safe client-facing errors and fail-closed behavior |

This is an engineering project with layered mitigations, not a formal security certification. It has not been represented as immune to every prompt injection or attack.

## 7. Validation and evidence

Recorded on **2 January 2027**:

- Cloud branch GitHub Actions and Docker build passed for the recorded deployment.
- Manual cloud acceptance checklist: **17/17 passed**.
- Additional payment-method RAG check passed.
- OTP request and verification passed in follow-up checks.
- Session persistence after refresh passed.
- Logout revocation and rejection after refresh passed.
- Follow-up OTP request, OTP verification and logout returned HTTP 200.
- A targeted warning/error log query for the follow-up test window returned no entries.

The manual checks covered policy grounding and refusal behavior, prompt-injection resistance, secret non-disclosure, OTP handling, session behavior, security headers, rate limiting and restart behavior.

These results describe the recorded build and test window. They are not an independent penetration test, and the targeted log query does not establish that all historical logs are error-free. Re-run checks after changes.

## 8. Trade-offs and limitations

- **Small sample corpus:** Seven fictional documents make the project auditable, but retrieval behavior must be re-benchmarked for a larger or changing knowledge base.
- **Model-based verification:** It adds a second model judgment but is not an independent cryptographic trust boundary.
- **No live commerce integration:** The chatbot cannot see live orders or perform refunds, cancellations or account changes.
- **Free-tier hosting:** Render can sleep and cold-start; provider quotas and availability can affect the demo.
- **Backup maturity:** Supabase Free is not a substitute for a production backup and tested restore strategy.
- **No production claim:** The application is a portfolio/security prototype, not a high-availability or compliance-certified service for real customer data.

## 9. What I learned

- RAG quality depends on data provenance and integrity, not only embedding similarity.
- Deterministic code is valuable when a policy rule or knowledge gap is known in advance.
- A safe fallback is a product behavior that should be designed and tested, not an afterthought.
- Authentication, CSRF, rate limiting and persistent state are part of deploying an AI product, not separate from the AI feature.
- Free-tier cloud constraints affect architecture: ephemeral filesystems require external state, and cold starts and quotas need to be communicated honestly.
- Test claims should be tied to a specific build and test window, with the limits of the evidence stated clearly.

## 10. Next engineering steps

1. Add a scheduled, independently stored database export and test a full restore.
2. Add structured monitoring and alerts for database, email and inference-provider failures.
3. Add explicit handling and user messaging for model-provider quota exhaustion.
4. Expand retrieval evaluation with a larger, versioned corpus and adversarial test set.
5. Run load tests and an independent security review before considering real users or production data.
6. Define privacy, retention and deletion behavior before collecting real customer information.

## 11. Short portfolio summary

Built a security-focused RAG customer-support chatbot using FastAPI and ChromaDB. Added SHA-256 source/chunk integrity verification, deterministic policy handling, fail-closed response checks, email OTP authentication, signed sessions, CSRF protection and shared PostgreSQL rate limiting. Deployed a cloud demo using Render, Supabase, Cloudflare Workers AI and Brevo, with 17/17 recorded manual cloud acceptance checks passing.

## 12. Links

- [Live application](https://support-chatbot-cloud-demo.onrender.com/)
- [Health endpoint](https://support-chatbot-cloud-demo.onrender.com/health)
- [Source repository](https://github.com/purus-soul/support-chatbot-with-guardrails)
- [Project handoff and demo script](PROJECT_HANDOFF.md)
- [Cloud deployment guide](CLOUD_DEPLOYMENT.md)
- [Security evaluation](SECURITY_EVALUATION.md)
- [Self-hosting guide](HOSTING.md)
