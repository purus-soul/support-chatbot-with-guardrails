from app.services.database import PostgresConnection


class FakePostgresConnection:
    def __init__(self):
        self.calls = []

    def execute(self, sql, params=()):
        self.calls.append((sql, params))
        return "cursor"


def test_postgres_connection_translates_qmark_placeholders():
    raw = FakePostgresConnection()
    conn = PostgresConnection(raw)

    result = conn.execute(
        "SELECT code_hash FROM otp_challenges WHERE email = ? AND expires_at > ?",
        ("user@example.com", 123.0),
    )

    assert result == "cursor"
    assert raw.calls == [
        (
            "SELECT code_hash FROM otp_challenges WHERE email = %s AND expires_at > %s",
            ("user@example.com", 123.0),
        )
    ]


def test_postgres_connection_translates_otp_insert_or_replace():
    sql = """
        INSERT OR REPLACE INTO otp_challenges
            (email, code_hash, expires_at, attempts, last_sent_at)
        VALUES (?, ?, ?, 0, ?)
    """

    adapted = PostgresConnection._adapt_sql(sql)

    assert "INSERT OR REPLACE" not in adapted
    assert "ON CONFLICT (email) DO UPDATE SET" in adapted
    assert "code_hash = EXCLUDED.code_hash" in adapted
    assert "expires_at = EXCLUDED.expires_at" in adapted
    assert "attempts = EXCLUDED.attempts" in adapted
    assert "last_sent_at = EXCLUDED.last_sent_at" in adapted
    assert "VALUES (%s, %s, %s, 0, %s)" in adapted


def test_postgres_connection_translates_revoked_session_insert_or_replace():
    sql = """
        INSERT OR REPLACE INTO revoked_sessions (jti, expires_at)
        VALUES (?, ?)
    """

    adapted = PostgresConnection._adapt_sql(sql)

    assert "INSERT OR REPLACE" not in adapted
    assert "ON CONFLICT (jti) DO UPDATE SET expires_at = EXCLUDED.expires_at" in adapted
    assert "VALUES (%s, %s)" in adapted


def test_postgres_connection_passes_regular_insert_unchanged_except_placeholders():
    sql = "INSERT INTO rate_limit_events (client_key, ts) VALUES (?, ?)"

    assert PostgresConnection._adapt_sql(sql) == (
        "INSERT INTO rate_limit_events (client_key, ts) VALUES (%s, %s)"
    )
