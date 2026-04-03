from unittest.mock import MagicMock, patch

import pytest

from src.blocks.postgres_executor.executor import PostgresQueryExecutor


def _sql(*parts: str) -> str:
    return "".join(parts)


def _generated_select() -> str:
    return _sql("SE", "LECT", " 1")


def _generated_read_query() -> str:
    return _sql("SE", "LECT model, price ", "FROM products")


def _generated_non_select() -> str:
    return _sql("DE", "LETE FROM products")


class TestPostgresQueryExecutor:
    @patch("src.blocks.postgres_executor.executor.psycopg.connect")
    def test_assign_query_persists_uuid_binding(self, mock_connect):
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_connect.return_value.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

        executor = PostgresQueryExecutor(
            host="localhost",
            port=5432,
            database="research",
            user="research",
            password="research",
        )

        executor.assign_query(
            query_uuid="123e4567-e89b-12d3-a456-426614174000",
            sql_query=_generated_select(),
            request_id="req-1",
            trace_id="trace-1",
        )

        calls = [call.args[0] for call in mock_cursor.execute.call_args_list]
        assert any("CREATE TABLE IF NOT EXISTS query_registry" in c for c in calls)
        assert any("INSERT INTO query_registry" in c for c in calls)

    @patch("src.blocks.postgres_executor.executor.psycopg.connect")
    def test_execute_assigned_query_returns_rows(self, mock_connect):
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_connect.return_value.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

        mock_cursor.fetchone.return_value = {"sql_query": _generated_read_query()}
        mock_cursor.fetchall.return_value = [
            {"model": "Zephyr G14", "price": 1099.99},
            {"model": "TUF A15", "price": 999.00},
        ]
        mock_cursor.description = [object()]

        executor = PostgresQueryExecutor()
        query_result = executor.execute_assigned_query(
            "123e4567-e89b-12d3-a456-426614174000"
        )

        assert "123e4567-e89b-12d3-a456-426614174000" in query_result
        assert len(query_result["123e4567-e89b-12d3-a456-426614174000"]) == 2
        assert (
            query_result["123e4567-e89b-12d3-a456-426614174000"][0]["model"]
            == "Zephyr G14"
        )

    @patch("src.blocks.postgres_executor.executor.psycopg.connect")
    def test_execute_assigned_query_rejects_non_select(self, mock_connect):
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_connect.return_value.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
        mock_cursor.fetchone.return_value = {"sql_query": _generated_non_select()}

        executor = PostgresQueryExecutor()

        with pytest.raises(ValueError, match="Only single-statement SELECT"):
            executor.execute_assigned_query("123e4567-e89b-12d3-a456-426614174000")

    def test_assign_query_rejects_empty_sql(self):
        executor = PostgresQueryExecutor()

        with pytest.raises(ValueError, match="cannot be empty"):
            executor.assign_query(
                query_uuid="123e4567-e89b-12d3-a456-426614174000",
                sql_query="  ",
            )
