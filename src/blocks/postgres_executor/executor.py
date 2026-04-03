from __future__ import annotations

import re
from typing import cast
from typing import Any, Dict, List, Optional

import psycopg  # type: ignore[import-not-found]
from psycopg.rows import dict_row  # type: ignore[import-not-found]

from src.config.settings import settings


class PostgresQueryExecutor:
    """
    Stores SQL by UUID and executes the SQL assigned to that UUID.

    This block is intentionally strict: only single-statement SELECT queries
    are allowed for execution.
    """

    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        database: Optional[str] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
    ) -> None:
        self._host = host or settings.postgres_host
        self._port = port or settings.postgres_port
        self._database = database or settings.postgres_db
        self._user = user or settings.postgres_user
        self._password = password or settings.postgres_password

    @property
    def _dsn(self) -> str:
        return (
            f"host={self._host} "
            f"port={self._port} "
            f"dbname={self._database} "
            f"user={self._user} "
            f"password={self._password}"
        )

    def ensure_schema(self) -> None:
        with psycopg.connect(self._dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS products (
                        id SERIAL PRIMARY KEY,
                        name TEXT,
                        model TEXT UNIQUE NOT NULL,
                        description TEXT,
                        brand TEXT,
                        category TEXT,
                        price NUMERIC(10,2) NOT NULL,
                        score NUMERIC(6,4) NOT NULL
                    )
                    """
                )
                cur.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS name TEXT")
                cur.execute(
                    "ALTER TABLE products ADD COLUMN IF NOT EXISTS description TEXT"
                )
                cur.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS brand TEXT")
                cur.execute(
                    "ALTER TABLE products ADD COLUMN IF NOT EXISTS category TEXT"
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS query_registry (
                        query_uuid UUID PRIMARY KEY,
                        sql_query TEXT NOT NULL,
                        request_id TEXT,
                        trace_id TEXT,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
            conn.commit()

    def assign_query(
        self,
        query_uuid: str,
        sql_query: str,
        request_id: Optional[str] = None,
        trace_id: Optional[str] = None,
    ) -> None:
        if not sql_query.strip():
            raise ValueError("SQL query cannot be empty.")

        self.ensure_schema()

        with psycopg.connect(self._dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO query_registry (query_uuid, sql_query, request_id, trace_id)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (query_uuid)
                    DO UPDATE SET
                        sql_query = EXCLUDED.sql_query,
                        request_id = EXCLUDED.request_id,
                        trace_id = EXCLUDED.trace_id
                    """,
                    (query_uuid, sql_query, request_id, trace_id),
                )
            conn.commit()

    def execute_assigned_query(self, query_uuid: str) -> Dict[str, List[Dict[str, Any]]]:
        with psycopg.connect(self._dsn) as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT sql_query FROM query_registry WHERE query_uuid = %s",
                    (query_uuid,),
                )
                row = cur.fetchone()
                if row is None:
                    raise KeyError(f"No SQL query assigned to UUID: {query_uuid}")

                row_dict = cast(Dict[str, Any], row)
                sql_query = str(row_dict["sql_query"])
                if not self._is_safe_select(sql_query):
                    raise ValueError("Only single-statement SELECT queries are allowed.")

                cur.execute(cast(Any, sql_query))
                if cur.description is None:
                    return {query_uuid: []}
                rows = [cast(Dict[str, Any], fetched_row) for fetched_row in cur.fetchall()]
                return {query_uuid: rows}

    def assign_and_execute(
        self,
        query_uuid: str,
        sql_query: str,
        request_id: Optional[str] = None,
        trace_id: Optional[str] = None,
    ) -> Dict[str, List[Dict[str, Any]]]:
        self.assign_query(
            query_uuid=query_uuid,
            sql_query=sql_query,
            request_id=request_id,
            trace_id=trace_id,
        )
        return self.execute_assigned_query(query_uuid)

    def _is_safe_select(self, sql_query: str) -> bool:
        without_comments = re.sub(r"/\*.*?\*/", "", sql_query, flags=re.DOTALL)
        without_comments = re.sub(r"--.*?$", "", without_comments, flags=re.MULTILINE)
        normalized = without_comments.strip()

        if not normalized.lower().startswith("select"):
            return False

        if ";" in normalized[:-1]:
            return False

        forbidden = {"insert", "update", "delete", "drop", "alter", "truncate", "create"}
        lower_sql = normalized.lower()
        return not any(re.search(rf"\b{kw}\b", lower_sql) for kw in forbidden)
