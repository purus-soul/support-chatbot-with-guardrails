# Cloud provider configuration

Cloud-only providers are opt-in. The local Docker setup continues to use Ollama, SMTP, SQLite, and the existing defaults.

## Cloud environment variables

Set the following in the cloud host's private environment settings. Never commit these values or put them in frontend code.

```env
LLM_PROVIDER=cloudflare
CLOUDFLARE_ACCOUNT_ID=[Cloudflare account ID]
CLOUDFLARE_API_TOKEN=[Workers AI API token]
CLOUDFLARE_MODEL_NAME=@cf/meta/llama-3.1-8b-instruct
EMAIL_PROVIDER=brevo
BREVO_API_KEY=[Brevo API key]
BREVO_FROM_EMAIL=[verified sender email]
BREVO_FROM_NAME=TechStore Support
AUTH_DB_BACKEND=postgres
RATE_LIMIT_BACKEND=postgres
DATABASE_URL=[Supabase session-pooler URI]
```

Keep the existing authentication settings too:

```env
AUTH_REQUIRED=true
AUTH_SECRET=[strong random secret, at least 32 characters]
AUTH_COOKIE_SECURE=true
```

## Cloudflare Workers AI

The application uses the Cloudflare Workers AI REST API and preserves the existing two-call flow: answer generation followed by independent response verification. The verifier request uses JSON mode. The default model, `@cf/meta/llama-3.1-8b-instruct`, is listed by Cloudflare as supporting JSON mode.

Create an API token with Workers AI read and edit permissions. Keep the token server-side. Cloudflare's Free plan currently includes 10,000 Neurons per day; usage beyond the daily free allocation is not free and requests can fail after the quota is exhausted. Check the current account usage and model pricing before public sharing.

## Brevo transactional email

The cloud app sends OTP messages through Brevo's HTTPS transactional email endpoint, not SMTP. Create a Brevo API key and verify the sender email/domain in Brevo before enabling the cloud service. Keep the API key server-side.

Brevo's free plan has a daily sending limit; confirm the current allowance in your account before sharing the demo publicly.

## Local development remains unchanged

Do not add cloud-only variables to the local `.env`. With no cloud provider variables set, the application defaults remain:

- `LLM_PROVIDER=ollama`
- `EMAIL_PROVIDER=smtp`
- `AUTH_DB_BACKEND=sqlite`
- `RATE_LIMIT_BACKEND=memory`

See `docs/SUPABASE_POSTGRES.md` for the private database schema and connection details.
