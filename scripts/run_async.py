#!/usr/bin/env python
"""
Asynchronous pipeline server.

Flow: query → intent resolution → fan-out [skeleton LLM ‖ SQL gen → SQL exec] → JIT merge → output

The skeleton LLM and SQL generation run in parallel. The JIT merger binds
actual database values into the skeleton's {{uuid}} placeholders.

Latency: T_intent + max(T_skeleton, T_sql_gen + T_sql_exec) + T_merge

Usage:
    python scripts/run_async.py                 # start server on :8001
    python scripts/run_async.py --port 8002     # custom port
"""

from __future__ import annotations

import asyncio
import os
import sys
import time
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from src.blocks.intent_resolver.resolver import IntentResolver
from src.blocks.openai_dispatch import OpenAIConfigError, OpenAISkeletonGenerator, OpenAISQLGenerator
from src.blocks.postgres_executor.executor import PostgresQueryExecutor
from src.orchestrators.dispatcher import AsyncDispatcher

app = FastAPI(title="Async Pipeline", description="Parallel fan-out RAG pipeline server")

resolver = IntentResolver()
dispatcher = AsyncDispatcher(
    llm_generator=OpenAISkeletonGenerator(),
    query_generator=OpenAISQLGenerator(),
    query_executor=PostgresQueryExecutor(),
)


# ── Request / Response models ────────────────────────────────────────────────

class QueryRequest(BaseModel):
    query: str


class QueryResponse(BaseModel):
    query: str
    answer: str
    domain: str
    intent_hints: List[str]
    sql_queries: Dict[str, str]
    query_results: Optional[Dict[str, Any]]
    elapsed_ms: float


class ErrorResponse(BaseModel):
    error: str
    elapsed_ms: float


# ── Pipeline logic ───────────────────────────────────────────────────────────

def _extract_display(rows: List[Dict[str, Any]]) -> Any:
    if len(rows) == 1 and len(rows[0]) == 1:
        return next(iter(rows[0].values()))
    return rows


async def _run_pipeline(query: str) -> dict:
    t0 = time.perf_counter()

    # 1. Intent resolution (sync, runs in thread to not block the event loop)
    loop = asyncio.get_event_loop()
    intent = await loop.run_in_executor(None, resolver.resolve, query)

    # 2+3. Fan-out: skeleton LLM ‖ SQL gen+exec, then JIT merge
    result = await dispatcher.dispatch(intent)

    elapsed_ms = (time.perf_counter() - t0) * 1000

    display_results = None
    if result.query_rows:
        display_results = {
            qid: _extract_display(rows) for qid, rows in result.query_rows.items()
        }

    return {
        "query": query,
        "answer": result.narrative_skeleton,
        "domain": intent.domain,
        "intent_hints": intent.intent_hints,
        "sql_queries": result.sql_queries,
        "query_results": display_results,
        "elapsed_ms": round(elapsed_ms, 2),
    }


# ── Endpoints ────────────────────────────────────────────────────────────────

@app.post("/query", response_model=QueryResponse)
async def handle_query(req: QueryRequest):
    t0 = time.perf_counter()
    try:
        result = await _run_pipeline(req.query)
        return result
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - t0) * 1000
        return JSONResponse(
            status_code=500,
            content={
                "error": str(exc),
                "elapsed_ms": round(elapsed_ms, 2),
            },
        )


@app.get("/health")
async def health():
    return {"status": "ok", "pipeline": "async"}


# ── Entrypoint ───────────────────────────────────────────────────────────────

def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Start the async pipeline server.")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8001, help="Bind port (default: 8001)")
    args = parser.parse_args()

    print(f"Starting async pipeline server on {args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
