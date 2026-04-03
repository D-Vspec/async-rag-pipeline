#!/usr/bin/env python
"""
Synchronous pipeline server.

Flow: query → intent resolution → SQL generation → SQL execution → narrator LLM → output

Every step runs sequentially. The narrator receives the actual query results
and produces a final natural-language answer (no placeholders, no JIT merge).

Usage:
    python scripts/run_sync.py                  # start server on :8000
    python scripts/run_sync.py --port 8001      # custom port
"""

from __future__ import annotations

import asyncio
import os
import sys
import time
import uuid
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from src.blocks.intent_resolver.resolver import IntentResolver
from src.blocks.openai_dispatch import OpenAIConfigError, OpenAISQLGenerator
from src.blocks.postgres_executor.executor import PostgresQueryExecutor
from src.config.settings import settings
from src.contracts.dispatch import DispatchContext, SQLDispatchRequest

app = FastAPI(title="Sync Pipeline", description="Sequential RAG pipeline server")

resolver = IntentResolver()
sql_gen = OpenAISQLGenerator()
executor = PostgresQueryExecutor()


# ── Request / Response models ────────────────────────────────────────────────

class QueryRequest(BaseModel):
    query: str


class QueryResponse(BaseModel):
    query: str
    answer: str
    domain: str
    intent_hints: List[str]
    sql_queries: Dict[str, str]
    query_results: Dict[str, Any]
    elapsed_ms: float


class ErrorResponse(BaseModel):
    error: str
    elapsed_ms: float


# ── Pipeline logic ───────────────────────────────────────────────────────────

def _narrate(query: str, domain: str, query_results: Dict[str, List[Dict[str, Any]]]) -> str:
    from openai import OpenAI  # type: ignore[import-not-found]

    backend = settings.llm_backend_skeleton
    if backend == "local":
        client = OpenAI(
            api_key="local",
            base_url=f"http://{settings.local_llm_host}:{settings.local_llm_skeleton_port}/v1",
        )
        model = settings.local_llm_skeleton_model
    else:
        if not settings.openai_api_key:
            raise OpenAIConfigError("OPENAI_API_KEY is missing. Add it to your .env file.")
        client = OpenAI(api_key=settings.openai_api_key)
        model = settings.openai_model

    results_text = ""
    for rows in query_results.values():
        if len(rows) == 1 and len(rows[0]) == 1:
            results_text += f"- {next(iter(rows[0].values()))}\n"
        else:
            results_text += f"- {rows}\n"

    messages = [
        {
            "role": "system",
            "content": (
                "You are a concise shopping assistant. Answer the user's question "
                "using only the provided database results. Do not invent facts. "
                "Keep the response to one or two sentences."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Question: {query}\n"
                f"Domain: {domain}\n"
                f"Database results:\n{results_text}\n"
                "Answer the question using the results above."
            ),
        },
    ]

    if backend == "local":
        response = client.chat.completions.create(
            model=model,
            messages=messages,
        )
        return (response.choices[0].message.content or "").strip()

    response = client.responses.create(
        model=model,
        input=messages,
    )
    return (response.output_text or "").strip()


def _extract_display(rows: List[Dict[str, Any]]) -> Any:
    if len(rows) == 1 and len(rows[0]) == 1:
        return next(iter(rows[0].values()))
    return rows


def _run_pipeline(query: str) -> dict:
    t0 = time.perf_counter()

    # 1. Intent resolution
    intent = resolver.resolve(query)

    # 2. SQL generation
    query_uuid = str(uuid.uuid4())
    context = DispatchContext(
        request_id=intent.request_id,
        trace_id=intent.trace_id,
        deadline_ms=intent.deadline_ms,
        sql_query_uuid=query_uuid,
        sql_query_uuids=[query_uuid],
    )
    sql_request = SQLDispatchRequest(
        context=context,
        query=intent.query,
        domain=intent.domain,
        intent_hints=intent.intent_hints,
    )
    sql_queries = asyncio.run(sql_gen.generate_queries(sql_request))

    # 3. SQL execution
    query_results: Dict[str, List[Dict[str, Any]]] = {}
    for qid, sql_text in sql_queries.items():
        result = executor.assign_and_execute(
            query_uuid=qid,
            sql_query=sql_text,
            request_id=intent.request_id,
            trace_id=intent.trace_id,
        )
        query_results.update(result)

    # 4. Narrator LLM
    answer = _narrate(query, intent.domain, query_results)

    elapsed_ms = (time.perf_counter() - t0) * 1000

    display_results = {qid: _extract_display(rows) for qid, rows in query_results.items()}

    return {
        "query": query,
        "answer": answer,
        "domain": intent.domain,
        "intent_hints": intent.intent_hints,
        "sql_queries": sql_queries,
        "query_results": display_results,
        "elapsed_ms": round(elapsed_ms, 2),
    }


# ── Endpoints ────────────────────────────────────────────────────────────────

@app.post("/query", response_model=QueryResponse)
async def handle_query(req: QueryRequest):
    t0 = time.perf_counter()
    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, _run_pipeline, req.query)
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
    return {"status": "ok", "pipeline": "sync"}


# ── Entrypoint ───────────────────────────────────────────────────────────────

def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Start the sync pipeline server.")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")
    args = parser.parse_args()

    print(f"Starting sync pipeline server on {args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
