"""Database adapter for local SQLite and hosted Supabase PostgreSQL."""
import re
import sqlite3
from pathlib import Path


class PostgresConnection:
    """Minimal psycopg connection wrapper retaining the sqlite-style execute API."""

    def __init__(self, connection):
        self._connection = connection

    @staticmethod
    def _adapt_sql(sql: str) -> str:
        sql = sql.replace("?", "%s")
        pattern = re.compile(
            r"INSERT OR REPLACE INTO\s+(\w+)\s*\(([^)]+)\)\s*VALUES\s*\(([^)]+)\)",
            re.IGNORECASE | re.DOTALL,
        )
        match = pattern.search(sql)
        if match:
            table, columns, values = match.groups()
            names = [item.strip() for item in columns.split(",")]
            primary_key = names[0]
            updates = ", ".join(
                f"{name} = EXCLUDED.{name}" for name in names[1:]
            )
            conflict = (
                f" ON CONFLICT ({primary_key}) DO UPDATE SET {updates}"
                if updates
                else f" ON CONFLICT ({primary_key}) DO NOTHING"
            )
            sql = pattern.sub(
                f"INSERT INTO {table} ({columns}) VALUES ({values}){conflict}",
                sql,
                count=1,
            )
        return sql

    def execute(self, sql, params=()):
        return self._connection.execute(self._adapt_sql(sql), params)

    def commit(self):
        return self._connection.commit()

    def rollback(self):
        return self._connection.rollback()

    def close(self):
        return self._connection.close()


def connect(backend: str, database_url: str, sqlite_path: Path):
    if backend == "postgres":
        if not database_url:
            raise RuntimeError("DATABASE_URL is required for the PostgreSQL backend.")
        try:
            import psycopg
        except ImportError as exc:
            raise RuntimeError(
                "PostgreSQL support requires psycopg. Install project requirements."
            ) from exc
        raw = psycopg.connect(database_url, connect_timeout=10, sslmode="require")
        try:
            raw.execute("SET search_path TO app_private")
        except Exception:
            raw.close()
            raise
        return PostgresConnection(raw)

    if backend != "sqlite":
        raise ValueError(f"Unsupported database backend: {backend}")

    sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(sqlite_path), timeout=10)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn
