from app.services.database import PostgresConnection


def test_postgres_adapter_converts_qmark_placeholders():
    adapted = PostgresConnection._adapt_sql(
        "SELECT * FROM otp_challenges WHERE email = ? AND expires_at > ?"
    )
    assert adapted == (
        "SELECT * FROM otp_challenges WHERE email = %s AND expires_at > %s"
    )


def test_postgres_adapter_converts_sqlite_replace_for_otp_challenges():
    adapted = PostgresConnection._adapt_sql(
        """
        INSERT OR REPLACE INTO otp_challenges
            (email, code_hash, expires_at, attempts, last_sent_at)
        VALUES (?, ?, ?, 0, ?)
        """
    )
    assert "INSERT OR REPLACE" not in adapted
    assert "ON CONFLICT (email) DO UPDATE SET" in adapted
    assert "code_hash = EXCLUDED.code_hash" in adapted
    assert "attempts = EXCLUDED.attempts" in adapted
    assert "last_sent_at = EXCLUDED.last_sent_at" in adapted


def test_postgres_adapter_converts_sqlite_replace_for_revoked_sessions():
    adapted = PostgresConnection._adapt_sql(
        "INSERT OR REPLACE INTO revoked_sessions (jti, expires_at) VALUES (?, ?)"
    )
    assert adapted == (
        "INSERT INTO revoked_sessions (jti, expires_at) VALUES (%s, %s) "
        "ON CONFLICT (jti) DO UPDATE SET expires_at = EXCLUDED.expires_at"
    )
