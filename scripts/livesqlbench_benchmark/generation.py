from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any, Dict

from src.config.settings import settings


def run_sql_generation(
    *,
    resolver: Any,
    sql_generator: Any,
    query: str,
    schema_context: str | None = None,
    sql_dialect: str = "postgres",
    response_shape: str = "single_value",
    enforce_vector_constraints: bool = True,
    task_category: str | None = None,
    selected_database: str | None = None,
    allow_non_select: bool = False,
) -> Dict[str, Any]:
    t0 = time.perf_counter()

    try:
        from src.contracts.dispatch import DispatchContext, SQLDispatchRequest

        t_resolve_0 = time.perf_counter()
        intent = resolver.resolve(query)
        intent_ms = (time.perf_counter() - t_resolve_0) * 1000

        sql_uuid = str(uuid.uuid4())
        context = DispatchContext(
            request_id=intent.request_id,
            trace_id=intent.trace_id,
            deadline_ms=intent.deadline_ms,
            sql_query_uuid=sql_uuid,
            sql_query_uuids=[sql_uuid],
        )
        sql_request = SQLDispatchRequest(
            context=context,
            query=intent.query,
            domain=intent.domain,
            intent_hints=intent.intent_hints,
            schema_context=schema_context,
            sql_dialect=sql_dialect,
            response_shape=response_shape,
            enforce_vector_constraints=enforce_vector_constraints,
            task_category=task_category,
            selected_database=selected_database,
            allow_non_select=allow_non_select,
        )

        t_sql_0 = time.perf_counter()
        # Local Ollama models (especially first request / cold start) can exceed 30s.
        # Keep a larger floor when SQL generation uses the local backend.
        sql_backend = str(getattr(settings, "llm_backend_sql", "")).strip().lower()
        min_timeout_s = 120.0 if sql_backend == "local" else 30.0
        timeout_s = max(float(intent.deadline_ms or 0) / 1000.0, min_timeout_s)
        sql_queries = asyncio.run(
            asyncio.wait_for(sql_generator.generate_queries(sql_request), timeout=timeout_s)
        )
        sql_gen_ms = (time.perf_counter() - t_sql_0) * 1000
        total_ms = (time.perf_counter() - t0) * 1000

        return {
            "status": 200,
            "error": None,
            "domain": intent.domain,
            "intent_hints": intent.intent_hints,
            "generated_sql": sql_queries,
            "intent_resolve_ms": round(intent_ms, 2),
            "sql_gen_ms": round(sql_gen_ms, 2),
            "total_ms": round(total_ms, 2),
        }
    except asyncio.TimeoutError:
        total_ms = (time.perf_counter() - t0) * 1000
        return {
            "status": 500,
            "error": (
                "SQL generation timed out. "
                "Increase DEFAULT_DEADLINE_MS (and keep local model warm) for local backends."
            ),
            "domain": None,
            "intent_hints": [],
            "generated_sql": {},
            "intent_resolve_ms": None,
            "sql_gen_ms": None,
            "total_ms": round(total_ms, 2),
        }
    except Exception as exc:
        total_ms = (time.perf_counter() - t0) * 1000
        return {
            "status": 500,
            "error": str(exc),
            "domain": None,
            "intent_hints": [],
            "generated_sql": {},
            "intent_resolve_ms": None,
            "sql_gen_ms": None,
            "total_ms": round(total_ms, 2),
        }
