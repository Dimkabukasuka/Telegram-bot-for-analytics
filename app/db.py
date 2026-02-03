from typing import Optional

import psycopg

from .config import get_settings


_conn: Optional[psycopg.AsyncConnection] = None


async def get_connection() -> psycopg.AsyncConnection:
    """Get a shared async connection.

    Для этого тестового проекта достаточно одного общего соединения
    на процесс. При первом вызове создаём его и переиспользуем.
    """

    global _conn
    if _conn is None or _conn.closed:
        settings = get_settings()
        _conn = await psycopg.AsyncConnection.connect(settings.postgres_dsn)
    return _conn


async def close_connection() -> None:
    global _conn
    if _conn is not None and not _conn.closed:
        await _conn.close()
    _conn = None
