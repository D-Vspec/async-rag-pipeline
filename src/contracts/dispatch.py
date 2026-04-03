from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DispatchContext(BaseModel):
    request_id: str
    trace_id: str
    deadline_ms: int
    sql_query_uuid: str
    sql_query_uuids: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class LLMDispatchRequest(BaseModel):
    context: DispatchContext
    query: str
    domain: str
    intent_hints: List[str]


class SQLDispatchRequest(BaseModel):
    context: DispatchContext
    query: str
    domain: str
    intent_hints: List[str]
    schema_context: Optional[str] = None
    sql_dialect: str = "postgres"
    response_shape: str = "single_value"
    enforce_vector_constraints: bool = True
    task_category: Optional[str] = None
    selected_database: Optional[str] = None
    allow_non_select: bool = False


class DispatchResult(BaseModel):
    context: DispatchContext
    narrative_skeleton: str
    sql_query: str
    sql_queries: Dict[str, str] = Field(default_factory=dict)
    query_rows: Optional[Dict[str, List[Dict[str, Any]]]] = None
