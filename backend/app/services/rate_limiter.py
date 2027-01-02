import threading
import time
from collections import deque
from contextlib import contextmanager
from pathlib import Path

from app import config
from app.services import database

_MAX_TRACKED_CLIENTS = 10_000
_lock = threading.Lock()
_memory_buckets: dict[str, deque[float]] = {}
_postgres_cleanup_counter = 0
_active_db_path: Path | None = None


def _db_path() -> Path:
    return _active_db_path if _active_db_path is not None else config.RATE_LIMIT_DB_PATH


@contextmanager
def _connect_db():
    backend = config.RATE_LIMIT_BACKEND
    # The reset helper may inspect a prior SQLite file while runtime limiting is in-memory.
    connection_backend = "sqlite" if backend == "memory" else backend
    conn = database.connect(connection_backend, config.DATABASE_URL, _db_path())
    try:
        if connection_backend == "sqlite":
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS rate_limit_events (
                    client_key TEXT NOT NULL,
                    ts REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_rate_limit_key_ts
                ON rate_limit_events (client_key, ts)
                """
            )
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def reset_rate_limiter(db_path: Path | None = None) -> None:
    """Reset in-memory and optional SQLite rate-limiter state (for tests)."""
    global _active_db_path
    if config.RATE_LIMIT_BACKEND == "postgres":
        raise RuntimeError("reset_rate_limiter is a local-test helper and cannot clear the cloud database.")
    with _lock:
        _memory_buckets.clear()
        if db_path is not None:
            _active_db_path = Path(db_path)
        if _db_path().exists():
            with _connect_db() as conn:
                conn.execute("DELETE FROM rate_limit_events")
                conn.commit()


def _check_memory_limit(
    client_key: str,
    max_requests: int,
    window_seconds: int,
) -> tuple[bool, int]:
    now = time.monotonic()
    cutoff = now - window_seconds

    with _lock:
        if (
            client_key not in _memory_buckets
            and len(_memory_buckets) >= _MAX_TRACKED_CLIENTS
        ):
            stale_keys = [
                key
                for key, timestamps in _memory_buckets.items()
                if not timestamps or timestamps[-1] <= cutoff
            ]
            for key in stale_keys:
                _memory_buckets.pop(key, None)

            if len(_memory_buckets) >= _MAX_TRACKED_CLIENTS:
                oldest_key = next(iter(_memory_buckets))
                _memory_buckets.pop(oldest_key, None)

        bucket = _memory_buckets.setdefault(client_key, deque())
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= max_requests:
            retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
            return False, retry_after

        bucket.append(now)
        return True, 0


def _check_sqlite_limit(
    client_key: str,
    max_requests: int,
    window_seconds: int,
) -> tuple[bool, int]:
    now = time.time()
    cutoff = now - window_seconds

    with _lock, _connect_db() as conn:
        conn.execute("DELETE FROM rate_limit_events WHERE ts <= ?", (cutoff,))
        rows = conn.execute(
            "SELECT ts FROM rate_limit_events WHERE client_key = ? ORDER BY ts ASC",
            (client_key,),
        ).fetchall()

        if len(rows) >= max_requests:
            oldest_ts = rows[0][0]
            retry_after = max(1, int(window_seconds - (now - oldest_ts)) + 1)
            conn.commit()
            return False, retry_after

        conn.execute(
            "INSERT INTO rate_limit_events (client_key, ts) VALUES (?, ?)",
            (client_key, now),
        )
        conn.commit()
        return True, 0



def _check_postgres_limit(
    client_key: str,
    max_requests: int,
    window_seconds: int,
) -> tuple[bool, int]:
    """Enforce a sliding window atomically across cloud instances."""
    now = time.time()
    cutoff = now - window_seconds

    global _postgres_cleanup_counter
    with _lock, _connect_db() as conn:
        _postgres_cleanup_counter += 1
        if _postgres_cleanup_counter >= 100:
            # Bound storage growth from clients that never return.
            conn.execute("DELETE FROM rate_limit_events WHERE ts <= ?", (cutoff,))
            _postgres_cleanup_counter = 0
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(?, 1))",
            (client_key,),
        )
        conn.execute(
            "DELETE FROM rate_limit_events WHERE client_key = ? AND ts <= ?",
            (client_key, cutoff),
        )
        rows = conn.execute(
            "SELECT ts FROM rate_limit_events WHERE client_key = ? ORDER BY ts ASC",
            (client_key,),
        ).fetchall()

        if len(rows) >= max_requests:
            oldest_ts = rows[0][0]
            retry_after = max(1, int(window_seconds - (now - oldest_ts)) + 1)
            return False, retry_after

        conn.execute(
            "INSERT INTO rate_limit_events (client_key, ts) VALUES (?, ?)",
            (client_key, now),
        )
        return True, 0


def check_rate_limit(
    client_key: str,
    max_requests: int | None = None,
    window_seconds: int | None = None,
) -> tuple[bool, int]:
    """
    Check sliding-window rate limit for client_key.
    Supports memory, local SQLite, and shared PostgreSQL backends.
    """
    limit = config.RATE_LIMIT_REQUESTS if max_requests is None else max_requests
    window = (
        config.RATE_LIMIT_WINDOW_SECONDS
        if window_seconds is None
        else window_seconds
    )
    if limit <= 0 or window <= 0:
        return True, 0

    if config.RATE_LIMIT_BACKEND == "sqlite":
        return _check_sqlite_limit(client_key, limit, window)
    if config.RATE_LIMIT_BACKEND == "postgres":
        return _check_postgres_limit(client_key, limit, window)

    return _check_memory_limit(client_key, limit, window)
