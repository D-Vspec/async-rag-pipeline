#!/usr/bin/env python
"""Manual CLI test for Intent Resolver + OpenAI-backed Async Dispatcher."""

from __future__ import annotations

import asyncio
import os
import sys

# Allow running from repo root without package installation.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.blocks.intent_resolver.resolver import IntentResolver
from src.blocks.openai_dispatch import OpenAIConfigError, OpenAISQLGenerator, OpenAISkeletonGenerator
from src.blocks.postgres_executor.executor import PostgresQueryExecutor
from src.orchestrators.dispatcher import AsyncDispatcher


def _to_display_value(rows: list[dict]) -> object:
    if len(rows) == 1 and isinstance(rows[0], dict) and len(rows[0]) == 1:
        return next(iter(rows[0].values()))
    return rows


def main() -> None:
    user_query = input("Enter a query for intent analysis: ").strip()
    if not user_query:
        print("No query entered. Exiting.")
        return

    try:
        resolver = IntentResolver()
        resolved_intent = resolver.resolve(user_query)

        dispatcher = AsyncDispatcher(
            llm_generator=OpenAISkeletonGenerator(),
            query_generator=OpenAISQLGenerator(),
            query_executor=PostgresQueryExecutor(),
        )
        dispatch_result = asyncio.run(dispatcher.dispatch(resolved_intent))

        print("\n=== Intent ===")
        print(f"request_id: {resolved_intent.request_id}")
        print(f"trace_id: {resolved_intent.trace_id}")
        print(f"domain: {resolved_intent.domain}")
        print(f"intent_hints: {resolved_intent.intent_hints}")

        print("\n=== Dispatch (OpenAI) ===")
        print(f"sql_query_uuid: {dispatch_result.context.sql_query_uuid}")
        print(f"narrative_skeleton: {dispatch_result.narrative_skeleton}")
        print(f"sql_query: {dispatch_result.sql_query}")
        if dispatch_result.sql_queries:
            print("sql_queries:")
            for query_uuid, sql in dispatch_result.sql_queries.items():
                print(f"  {query_uuid}: {sql}")

        print("\n=== Query Result (uuid: query result) ===")
        if dispatch_result.query_rows is None:
            print(None)
        else:
            for query_uuid, rows in dispatch_result.query_rows.items():
                display_value = _to_display_value(rows)
                print(f"{query_uuid}: {display_value}")

    except OpenAIConfigError as exc:  # pragma: no cover - manual script
        print("OpenAI configuration error:")
        print(f"  {exc}")
        print("Hint: set OPENAI_API_KEY in .env")
    except Exception as exc:  # pragma: no cover - manual script
        print("Error while running manual test:")
        print(f"  {exc}")
        print(
            "Hint: make sure Qdrant and Postgres are running and seed data exists "
            "(python scripts/seed_vector_db.py)."
        )


if __name__ == "__main__":
    main()
