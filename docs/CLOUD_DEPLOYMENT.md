# Cloud Demo Deployment Guide

This guide documents the deployed **cloud-demo** branch. It is separate from the local Docker Compose setup described in [HOSTING.md](HOSTING.md).

## Live demo

- **Application:** https://support-chatbot-cloud-demo.onrender.com/
- **Health endpoint:** https://support-chatbot-cloud-demo.onrender.com/health
- **Hosting:** Render Free web service (Docker)
- **Database:** Supabase PostgreSQL (Mumbai region)
- **LLM inference:** Cloudflare Workers AI
- **Transactional email:** Brevo HTTPS API
- **Source branch:** `cloud-demo`

The free-tier service may sleep after inactivity and take time to wake. This is a demonstration deployment, not a production availability commitment.

## Architecture

```text
Browser
  |
  | HTTPS
  v
Render web service (FastAPI + static HTML/CSS/JS)
  |                 |                    |
  |                 |                    +--> Brevo HTTPS API
  |                 |                         OTP email delivery
  |                 |
  |                 +--> Cloudflare Workers AI
  |                       answer generation / verification
  |
  +--> Supabase PostgreSQL
        app_private schema
        - otp_challenges
        - revoked_sessions
        - rate_limit_events

Knowledge documents and ChromaDB index are packaged into the Docker image.
The cloud runtime does not depend on a local Ollama server or a persistent
Render filesystem for authentication/rate-limit state.
```

### Request flow

1. The browser loads the static frontend from the FastAPI root route.
2. The user requests a one-time email code. FastAPI stores the OTP challenge in Supabase and asks Brevo to send the message.
3. The user submits the code. FastAPI validates it, creates a signed session cookie, and checks revocation state in Supabase on authenticated requests.
4. The user submits a chat message. Middleware enforces origin checks, request-size limits and shared PostgreSQL rate limits.
5. The RAG pipeline retrieves verified ChromaDB chunks from the image-bundled knowledge base, applies deterministic policy handlers and safety checks, and uses Cloudflare Workers AI for model-backed generation and evidence verification when needed.
6. The API returns the answer and response metadata to the browser.

## Render configuration

Create a **Web Service** from the GitHub repository with:

| Setting | Value |
|---|---|
| Branch | `cloud-demo` |
| Runtime | Docker |
| Dockerfile path | `./Dockerfile` |
| Docker context | `.` |
| Health check path | `/health` |
| Region | Singapore (current service) |
| Plan | Free (current service) |

The container listens on Render's `PORT` environment variable and binds to `0.0.0.0`. The Docker image builds the trusted knowledge-base index during image build.

### Required environment variables

Set values in Render's Environment page. **Never commit these values or paste them into issues, screenshots, or chat.**

| Variable | Purpose |
|---|---|
| `AUTH_REQUIRED=true` | Require email OTP authentication |
| `AUTH_SECRET` | Random secret of at least 32 characters |
| `AUTH_COOKIE_SECURE=true` | Secure session cookie over HTTPS |
| `AUTH_DB_BACKEND=postgres` | Store OTP challenges and revoked sessions in PostgreSQL |
| `RATE_LIMIT_BACKEND=postgres` | Use shared PostgreSQL rate limiting |
| `DATABASE_URL` | PostgreSQL connection URI for the restricted runtime role |
| `LLM_PROVIDER=cloudflare` | Select Cloudflare Workers AI |
| `CLOUDFLARE_ACCOUNT_ID` | Cloudflare account identifier |
| `CLOUDFLARE_API_TOKEN` | Token authorized for Workers AI inference |
| `CLOUDFLARE_MODEL_NAME=@cf/meta/llama-3.1-8b-instruct` | Inference model |
| `EMAIL_PROVIDER=brevo` | Select Brevo email delivery |
| `BREVO_API_KEY` | Brevo transactional email API key |
| `BREVO_FROM_EMAIL` | Verified sender address in Brevo |
| `BREVO_FROM_NAME=TechStore Support` | Sender display name |
| `ALLOWED_ORIGINS=https://support-chatbot-cloud-demo.onrender.com` | Allowed browser origin for CSRF validation |
| `TRUST_PROXY_HEADERS=true` | Trust the hosting proxy's forwarded client address |
| `ENABLE_API_DOCS=false` | Keep interactive API documentation disabled |

The application validates provider configuration during startup. Do not print environment values when diagnosing deployment problems.

## Supabase database setup

The deployed service uses the private schema `app_private` and these backend-only tables:

- `otp_challenges`: one-time verification challenges and expiry/attempt metadata.
- `revoked_sessions`: session identifiers revoked at logout, retained until expiry.
- `rate_limit_events`: timestamped events used for shared sliding-window limits.

Use a dedicated login role for the application rather than the project owner/database superuser. The runtime role needs:

- database CONNECT;
- USAGE on schema `app_private`;
- SELECT, INSERT, UPDATE and DELETE on the three tables;
- an RLS policy scoped only to that runtime role, with row access required by the application.

Keep RLS enabled. Do not grant schema/table access to `anon` or `authenticated` client roles. Use the Supabase **Session pooler** connection string when configuring the hosted runtime, and substitute the dedicated role credentials in the username/password fields. Keep the connection URI secret.

The currently deployed instance has been checked for the three runtime policies and the runtime role's restricted attributes. If recreating the database, verify schema, indexes, grants, RLS policies and a real application connection before deploying.

## Deployment and verification

1. Push reviewed changes to `cloud-demo`; do not use `main` for cloud-only work.
2. Confirm GitHub Actions passes for the exact commit.
3. Confirm the Render service is configured for `cloud-demo` and the Dockerfile.
4. Set or verify required environment-variable **names** and secret values in Render.
5. Deploy and wait for Render to report the deployment as live.
6. Open the root URL and confirm the frontend loads.
7. Request an OTP and verify that the email arrives.
8. Verify login, page refresh/session persistence, logout and post-logout rejection.
9. Verify `/health` returns healthy.
10. Run the full manual acceptance checklist without exposing OTPs, cookies or secrets.
11. Inspect recent Render logs for errors and confirm the tested operations return successful HTTP statuses.

### Current recorded validation (2 January 2027)

- Cloud branch CI and Docker build: passed in the recorded deployment run.
- Manual cloud acceptance checks: 17/17 passed.
- Additional payment-method RAG check: passed.
- Login/session persistence and logout revocation: passed.
- Follow-up OTP request, OTP verification and logout operations returned HTTP 200.
- A targeted warning/error log query for the follow-up test window returned no entries.

These are recorded test results, not a guarantee that every future deployment or every possible attack will succeed. Re-run the checks after changes.

## Free-tier constraints and operational risks

- Render Free services can spin down after inactivity; the first request may be slow.
- Render's filesystem is ephemeral. Do not rely on local files for durable auth or rate-limit state.
- Supabase Free has storage/usage limits and does not provide automatic backups equivalent to a production backup plan. Export and test restore procedures before storing important data.
- Cloudflare Workers AI has account-level usage quotas. Requests can fail when limits or provider availability intervene.
- Brevo Free has daily sending limits and sender-verification requirements.
- This architecture is appropriate for a portfolio/demo workload, not a high-availability or compliance-sensitive production service.
- The sample TechStore policy documents are fictional. The chatbot has no live order-management integration and must not be represented as able to retrieve customer order status.

## Troubleshooting

| Symptom | First checks |
|---|---|
| Root page does not load | Render deployment status, startup logs, root route and static frontend files |
| Health check fails | Startup logs, required environment-variable presence, container port binding |
| OTP email is not sent | Brevo sender verification, API key validity, sender address, provider response in Render logs |
| Database RLS error | Confirm `DATABASE_URL` uses the restricted runtime login role; check table grants and role-scoped RLS policies |
| Database connection error | Supabase project status, Session pooler URI, credentials, SSL requirement and network availability |
| Chat returns a service error | Recent Render logs, Cloudflare token permissions/quota, model identifier and provider availability |
| Rate limiting behaves unexpectedly | Confirm `RATE_LIMIT_BACKEND=postgres`, client identity handling and `rate_limit_events` access |

Never include secret values, OTP codes, session cookies, or full database connection strings in bug reports.
