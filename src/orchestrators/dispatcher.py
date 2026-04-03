from __future__ import annotations

import asyncio
import re
import uuid
from typing import Any, Dict, List, Optional, Protocol

from src.blocks.jit_merger import JITMerger
from src.contracts.dispatch import (
    DispatchContext,
    DispatchResult,
    LLMDispatchRequest,
    SQLDispatchRequest,
)
from src.contracts.intent import IntentContract


class SkeletonGenerator(Protocol):
    async def generate_skeleton(self, request: LLMDispatchRequest) -> str:
        ...


class QueryGenerator(Protocol):
    async def generate_queries(self, request: SQLDispatchRequest) -> Dict[str, str]:
        ...


class QueryExecutor(Protocol):
    def assign_and_execute(
        self,
        query_uuid: str,
        sql_query: str,
        request_id: Optional[str] = None,
        trace_id: Optional[str] = None,
    ) -> Dict[str, List[Dict[str, Any]]]:
        ...


class AsyncDispatcher:
    """
    Fan-out dispatcher for decoupled generation/retrieval pipelines.

    Steps:
      1. Accept a resolved `IntentContract`.
      2. Assign a UUID for the SQL query tokenization/binding path.
      3. Send the same UUID to:
         - LLM skeleton generator
         - SQL query generator
      4. Await both in parallel.
    """

    def __init__(
        self,
        llm_generator: SkeletonGenerator,
        query_generator: QueryGenerator,
        query_executor: Optional[QueryExecutor] = None,
        jit_merger: Optional[JITMerger] = None,
        max_sql_queries: int = 4,
    ) -> None:
        self._llm_generator = llm_generator
        self._query_generator = query_generator
        self._query_executor = query_executor
        self._jit_merger = jit_merger or JITMerger()
        self._max_sql_queries = max(1, max_sql_queries)

    async def dispatch(self, resolved_query: IntentContract) -> DispatchResult:
        requested_query_count = _estimate_required_sql_queries(resolved_query.query)
        sql_query_count = min(requested_query_count, self._max_sql_queries)
        sql_query_uuids = [str(uuid.uuid4()) for _ in range(sql_query_count)]
        context = DispatchContext(
            request_id=resolved_query.request_id,
            trace_id=resolved_query.trace_id,
            deadline_ms=resolved_query.deadline_ms,
            sql_query_uuid=sql_query_uuids[0],
            sql_query_uuids=sql_query_uuids,
        )

        llm_request = LLMDispatchRequest(
            context=context,
            query=resolved_query.query,
            domain=resolved_query.domain,
            intent_hints=resolved_query.intent_hints,
        )
        sql_request = SQLDispatchRequest(
            context=context,
            query=resolved_query.query,
            domain=resolved_query.domain,
            intent_hints=resolved_query.intent_hints,
        )

        skeleton_task = asyncio.create_task(
            self._llm_generator.generate_skeleton(llm_request)
        )
        sql_task = asyncio.create_task(self._query_generator.generate_queries(sql_request))

        narrative_skeleton, sql_queries = await asyncio.gather(skeleton_task, sql_task)
        if not sql_queries:
            raise ValueError("Query generator did not return any SQL queries.")

        narrative_skeleton = _normalize_skeleton_placeholders(
            narrative_skeleton=narrative_skeleton,
            allowed_sql_query_uuids=list(sql_queries.keys()),
        )

        sql_query = next(iter(sql_queries.values()))

        query_rows = None
        if self._query_executor is not None:
            execution_tasks = [
                asyncio.to_thread(
                    self._query_executor.assign_and_execute,
                    query_uuid,
                    query_text,
                    context.request_id,
                    context.trace_id,
                )
                for query_uuid, query_text in sql_queries.items()
            ]
            execution_results = await asyncio.gather(*execution_tasks)
            query_rows = {}
            for rows_for_uuid in execution_results:
                query_rows.update(rows_for_uuid)

            narrative_skeleton = self._jit_merger.merge(
                narrative_skeleton=narrative_skeleton,
                sql_queries=sql_queries,
                query_rows=query_rows,
            )

        return DispatchResult(
            context=context,
            narrative_skeleton=narrative_skeleton,
            sql_query=sql_query,
            sql_queries=sql_queries,
            query_rows=query_rows,
        )


def _normalize_skeleton_placeholders(
    narrative_skeleton: str,
    allowed_sql_query_uuids: List[str],
) -> str:
    if not narrative_skeleton:
        return narrative_skeleton

    allowed = set(allowed_sql_query_uuids)
    primary_uuid = allowed_sql_query_uuids[0] if allowed_sql_query_uuids else ""
    placeholder_pattern = re.compile(
        r"\{\{([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\}\}"
    )

    normalized = narrative_skeleton
    for query_uuid in allowed_sql_query_uuids:
        bare_uuid_pattern = re.compile(
            rf"(?<!\{{){re.escape(query_uuid)}(?!\}})",
            flags=re.IGNORECASE,
        )
        normalized = bare_uuid_pattern.sub(f"{{{{{query_uuid}}}}}", normalized)

    def _replace_placeholder(match: re.Match[str]) -> str:
        query_uuid = match.group(1)
        if query_uuid in allowed:
            return match.group(0)
        if primary_uuid:
            return f"{{{{{primary_uuid}}}}}"
        return ""

    normalized = placeholder_pattern.sub(_replace_placeholder, normalized)
    normalized = re.sub(r"\s{2,}", " ", normalized).strip()
    return normalized


def _estimate_required_sql_queries(user_query: str) -> int:
    normalized_query = user_query.lower()
    requested_fields = {
        "name": "name",
        "price": "price",
        "cost": "price",
        "model": "model",
        "brand": "brand",
        "category": "category",
        "description": "description",
        "score": "score",
        "rating": "score",
        "id": "id",
    }
    mentioned_fields = {
        canonical
        for token, canonical in requested_fields.items()
        if re.search(rf"\b{re.escape(token)}\b", normalized_query)
    }

    if len(mentioned_fields) <= 1:
        return 1
    return len(mentioned_fields)
