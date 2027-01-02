# Supabase PostgreSQL backend

The local application continues to use SQLite by default. The cloud deployment can use the Supabase PostgreSQL database created for this project.

## Database objects

The cloud database contains these backend-only tables in the non-public `app_private` schema:

- `otp_challenges`: hashed one-time codes, expiry, attempt count and resend cooldown.
- `revoked_sessions`: session token IDs that have been revoked.
- `rate_limit_events`: shared sliding-window rate-limit events.

Row Level Security is enabled on all three tables. No grants or policies are given to browser-facing roles. The FastAPI backend connects using its server-side PostgreSQL connection string and sets its connection search path to `app_private`.

## Cloud environment variables

Set these only in the cloud service's private environment settings. Do not add database credentials to frontend files or commit them.

```env
DATABASE_URL=[Supabase session-pooler connection string]
AUTH_DB_BACKEND=postgres
RATE_LIMIT_BACKEND=postgres
```

Keep the existing authentication settings in the cloud environment:

```env
AUTH_REQUIRED=true
AUTH_SECRET=[existing strong random secret, at least 32 characters]
AUTH_COOKIE_SECURE=true
```

Use the Supabase **Session pooler** connection details for the application runtime because Render's network is IPv4-only. Copy the URI from Supabase Dashboard → Connect → Session pooler (port 5432). The backend enforces TLS with `sslmode=require`. Ensure the password is URL-encoded if it contains reserved URI characters.

## Local development

Do not set `AUTH_DB_BACKEND=postgres` or `RATE_LIMIT_BACKEND=postgres` in the local `.env`. The defaults remain SQLite for auth and in-memory rate limiting, so the current local Docker workflow is unchanged.

## Safety notes

- Never expose `DATABASE_URL` to the browser.
- Do not use the Supabase `service_role` key as a database password.
- Do not run test reset helpers against the PostgreSQL backend; they deliberately raise an error rather than clearing cloud data.
- The application does not migrate or create cloud tables at startup. The Supabase schema is provisioned separately.
