from __future__ import annotations

import re
from typing import Any

import psycopg

from ..config import get_settings


class SQLValidationError(Exception):
    pass


FORBIDDEN_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "TRUNCATE",
    "CREATE",
    "GRANT",
    "REVOKE",
    "MERGE",
}


def validate_sql(sql: str) -> str:
    """Very conservative SQL validation.

    - Only allow a single SELECT statement.
    - Forbid obvious destructive keywords.
    - Forbid multiple statements separated by ';'.
    """

    cleaned = sql.strip().rstrip(";")

    if not cleaned:
        raise SQLValidationError("Empty SQL from LLM")

    # Only SELECT at the beginning
    if not cleaned.upper().startswith("SELECT"):
        raise SQLValidationError("Only SELECT queries are allowed")

    # Forbid additional statements
    if ";" in cleaned:
        raise SQLValidationError("Multiple SQL statements are not allowed")

    upper = cleaned.upper()
    for kw in FORBIDDEN_KEYWORDS:
        # Ищем именно целое слово, чтобы не срабатывать на CREATED_AT и т.п.
        pattern = rf"\b{kw}\b"
        if re.search(pattern, upper):
            raise SQLValidationError(f"Forbidden keyword in SQL: {kw}")

    # Simple protection from comments which can hide additional statements
    if "--" in cleaned or "/*" in cleaned or "*/" in cleaned:
        raise SQLValidationError("SQL comments are not allowed")

    return cleaned


async def execute_scalar(sql: str) -> Any:
    """Execute SELECT that should return one scalar numeric value."""

    settings = get_settings()

    conn = await psycopg.AsyncConnection.connect(settings.postgres_dsn)
    try:
        async with conn.cursor() as cur:
            await cur.execute(sql)
            row = await cur.fetchone()
    finally:
        await conn.close()

    if row is None:
        return None

    return row[0]
