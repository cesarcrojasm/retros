from contextlib import contextmanager
from threading import Lock
from typing import Iterator

from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool

from app.core.config import get_settings

_connection_pool: ThreadedConnectionPool | None = None
_pool_lock = Lock()


def _get_connection_pool() -> ThreadedConnectionPool:
    global _connection_pool
    if _connection_pool is None:
        with _pool_lock:
            if _connection_pool is None:
                database_url = get_settings().database_url
                if not database_url:
                    raise RuntimeError("DATABASE_URL is not configured")
                _connection_pool = ThreadedConnectionPool(
                    minconn=1,
                    maxconn=5,
                    dsn=database_url,
                    connect_timeout=10,
                    keepalives=1,
                    keepalives_idle=30,
                    keepalives_interval=10,
                    keepalives_count=3,
                )
    return _connection_pool


@contextmanager
def get_db() -> Iterator[RealDictCursor]:
    pool = _get_connection_pool()
    connection = pool.getconn()
    cursor = None
    try:
        cursor = connection.cursor(cursor_factory=RealDictCursor)
        yield cursor
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            pool.putconn(connection, close=bool(connection.closed))
