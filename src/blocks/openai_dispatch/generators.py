from __future__ import annotations

import asyncio
import json
import re
from collections import defaultdict
from typing import Any, Dict, Optional

from src.config.settings import settings
from src.contracts.dispatch import LLMDispatchRequest, SQLDispatchRequest


class OpenAIConfigError(RuntimeError):
    """Raised when OpenAI settings are missing or invalid."""


class _OpenAIBaseGenerator:
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        local_host: Optional[str] = None,
        local_port: Optional[int] = None,
        local_model: Optional[str] = None,
        local_backend: Optional[str] = None,
    ) -> None:
        self._api_key_overridden = api_key is not None
        self._api_key = api_key or settings.openai_api_key
        self._model = model or settings.openai_model
        self._local_host = local_host or settings.local_llm_host
        self._local_port = local_port
        self._local_model = local_model
        # Role-specific backend ("openai" or "local"); falls back to global setting.
        self._local_backend = (local_backend or settings.llm_backend).strip().lower()
        self._client: Any = None
        self._client_mode: Optional[str] = None

    def _is_local_backend(self) -> bool:
        if self._api_key_overridden:
            return False
        return self._local_backend == "local"

    def _effective_model(self) -> str:
        if self._is_local_backend():
            return self._local_model or self._model
        return self._model

    def _get_client(self) -> Any:
        from openai import OpenAI  # type: ignore[import-not-found]

        if self._is_local_backend():
            if self._local_port is None:
                raise OpenAIConfigError("Local LLM port is not configured.")

            if self._client is None or self._client_mode != "local":
                self._client = OpenAI(
                    api_key="local",
                    base_url=f"http://{self._local_host}:{self._local_port}/v1",
                )
                self._client_mode = "local"
            return self._client

        if not self._api_key:
            raise OpenAIConfigError(
                "OPENAI_API_KEY is missing. Add it to your .env file before dispatching."
            )

        if self._client is None or self._client_mode != "openai":
            self._client = OpenAI(api_key=self._api_key)
            self._client_mode = "openai"

        return self._client

    def _generate_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        client = self._get_client()
        model = self._effective_model()
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        if self._is_local_backend():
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


class OpenAISkeletonGenerator(_OpenAIBaseGenerator):
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
    ) -> None:
        super().__init__(
            api_key=api_key,
            model=model,
            local_port=settings.local_llm_skeleton_port,
            local_model=settings.local_llm_skeleton_model,
            local_backend=settings.llm_backend_skeleton,
        )

    async def generate_skeleton(self, request: LLMDispatchRequest) -> str:
        return await asyncio.to_thread(self._generate_skeleton_sync, request)

    def _generate_skeleton_sync(self, request: LLMDispatchRequest) -> str:
        sql_query_uuids = [
            query_uuid
            for query_uuid in (request.context.sql_query_uuids or [request.context.sql_query_uuid])
            if query_uuid
        ]
        placeholders = [_build_sql_value_placeholder(value) for value in sql_query_uuids]
        uuid_label = "SQL query UUID" if len(sql_query_uuids) == 1 else "SQL query UUIDs"
        placeholder_instruction = (
            "Use exactly this placeholder for the SQL-returned value. "
            if len(placeholders) == 1
            else "Use one or more exact placeholders for values returned by SQL. "
        )
        cardinality_instruction = (
            "There is only one SQL value. Write a singular sentence and do not present it as a list of multiple models. "
            if len(placeholders) == 1
            else ""
        )
        output = self._generate_text(
            system_prompt=(
                "You generate concise narrative skeletons for a shopping assistant. "
                "Do not invent concrete prices or product names. If unknown, just say so."
                "Always use the provided placeholders for SQL-returned values without modification. "
                "Infer the number of SQL-returned values from the presence of placeholders. "
            ),
            user_prompt=(
                f"Query: {request.query}\n"
                f"Domain: {request.domain}\n"
                f"Intent hints: {request.intent_hints}\n"
                f"{uuid_label}: {sql_query_uuids}\n"
                "Return one short narrative skeleton sentence.\n"
                f"{cardinality_instruction}"
                f"{placeholder_instruction}"
                f"Allowed placeholders: {placeholders}"
            ),
        )
        if not output:
            raise RuntimeError("OpenAI returned an empty narrative skeleton.")
        for query_uuid, placeholder in zip(sql_query_uuids, placeholders):
            if query_uuid in output and placeholder not in output:
                output = output.replace(query_uuid, placeholder)

        allowed_placeholders = set(placeholders)

        def _strip_unknown_placeholder(match: re.Match[str]) -> str:
            token = match.group(0)
            return token if token in allowed_placeholders else ""

        output = re.sub(r"\{\{[^{}]+\}\}", _strip_unknown_placeholder, output)
        output = re.sub(r"\s{2,}", " ", output).strip()

        if placeholders and not any(placeholder in output for placeholder in placeholders):
            output = f"{output} {placeholders[0]}".strip()
        return output


class OpenAISQLGenerator(_OpenAIBaseGenerator):
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
    ) -> None:
        super().__init__(
            api_key=api_key,
            model=model,
            local_port=settings.local_llm_sql_port,
            local_model=settings.local_llm_sql_model,
            local_backend=settings.llm_backend_sql,
        )

    async def generate_queries(self, request: SQLDispatchRequest) -> Dict[str, str]:
        return await asyncio.to_thread(self._generate_queries_sync, request)

    def _generate_queries_sync(self, request: SQLDispatchRequest) -> Dict[str, str]:
        sql_dialect = _normalize_sql_dialect(request.sql_dialect)
        schema_context = request.schema_context or _build_sql_schema_context(sql_dialect)
        sql_query_uuids = request.context.sql_query_uuids or [request.context.sql_query_uuid]
        vector_terms = _extract_vector_terms(request.intent_hints, request.query)
        vector_terms_context = _build_vector_terms_context(vector_terms)
        response_shape = (request.response_shape or "single_value").strip().lower()
        expects_task_answer = response_shape == "task_answer"

        shape_guidelines = (
            "Each SQL must be a single SELECT statement that returns the task-appropriate shape. "
            "Preserve the user-requested projection and cardinality. "
            "If the question asks for a list/table/all/every items, return all matching rows and requested columns (do not collapse to one value). "
            "If the question asks for multiple metrics (for example average/minimum/maximum), return them together in one SELECT as separate columns. "
            "Use LIMIT only when explicitly requested or required by superlatives such as cheapest/most expensive/top/best/worst. "
            "Use ORDER BY when ranking or ordering is requested. "
            "When multiple SQL UUIDs are provided, emit one query per UUID. "
            if expects_task_answer
            else (
                "Each SQL must be a single SELECT statement that returns exactly one row and one value. "
                "If multiple values are needed, emit multiple entries (one query per UUID). "
                "For aggregations (AVG, MIN, MAX, COUNT), alias the output column as value. "
                "For row lookups, project a single scalar column and add LIMIT 1. "
            )
        )

        queries: Dict[str, str] = {}
        last_validation_error: Optional[ValueError] = None
        previous_candidate = ""

        for attempt in range(2):
            corrective_instruction = ""
            if attempt == 1 and last_validation_error is not None:
                corrective_instruction = (
                    "\n\nPrevious SQL candidate failed validation and must be corrected. "
                    f"Error: {last_validation_error}. "
                    f"Previous candidate: {previous_candidate}"
                )

            candidate = self._generate_text(
                system_prompt=(
                    f"You generate {sql_dialect.upper()} queries. "
                    "Return strict JSON only with format: {\"queries\": [{\"uuid\": \"...\", \"sql\": \"...\"}]}. "
                    f"{shape_guidelines}"
                    "Use only UUIDs provided by the user; do not invent UUIDs. "
                    "Use only tables/columns from the provided schema. "
                    "Never use INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE, CREATE. "
                    "Important: terms provided as vector-derived constraints must appear in SQL filters "
                    "(typically in WHERE predicates), unless there are no constraints. "
                    "Use case-insensitive text filters for string constraints. "
                    "For SQLite use LOWER(column) LIKE '%term%'; for PostgreSQL prefer ILIKE '%term%'. "
                    "Use the user query to determine the requested operation (e.g., COUNT, AVG, MIN, MAX, lookup), "
                    "but do not introduce additional filter constraints not present in vector-derived constraints. "
                    "Do not infer or introduce constraints that are not present in vector-derived constraints."
                ),
                user_prompt=(
                    f"Database schema:\n{schema_context}\n\n"
                    f"User query: {request.query}\n"
                    f"Domain: {request.domain}\n"
                    f"Available SQL UUIDs: {sql_query_uuids}\n"
                    f"Vector-derived SQL constraints:\n{vector_terms_context}\n"
                    "Generate SQL query objects using only the vector-derived constraints and SQL UUIDs above."
                    f"{corrective_instruction}"
                ),
            )
            previous_candidate = candidate
            queries = _extract_queries(candidate, sql_query_uuids)
            if not queries:
                raise ValueError("OpenAI did not return any SQL queries.")

            queries = {
                query_uuid: _enforce_case_insensitive_vector_filters(sql_text, vector_terms, sql_dialect)
                for query_uuid, sql_text in queries.items()
            }

            try:
                if len(sql_query_uuids) > 1 and len(queries) != len(sql_query_uuids):
                    raise ValueError(
                        "Generated SQL must include one query per provided UUID when multiple values are requested."
                    )
                if request.enforce_vector_constraints:
                    _validate_vector_term_usage(queries, vector_terms)
                break
            except ValueError as exc:
                last_validation_error = exc
                if attempt == 1:
                    raise

        for query_uuid, sql_text in queries.items():
            if not _is_safe_select(sql_text):
                raise ValueError(
                    f"OpenAI generated SQL for {query_uuid} that is not a safe single SELECT statement."
                )
            if not expects_task_answer and not _looks_single_value_query(sql_text):
                raise ValueError(
                    f"OpenAI generated SQL for {query_uuid} that may return multiple values."
                )
        return queries


def _extract_vector_terms(intent_hints: list[str], query: str = "") -> Dict[str, list[str]]:
    field_aliases = {
        "brand": "brand",
        "category": "category",
        "product_model": "model",
        "product_name": "name",
        "item_name": "name",
        "product_id": "id",
        "item_id": "id",
        "feature": "free_text",
    }
    structured: dict[str, set[str]] = defaultdict(set)
    free_terms: set[str] = set()

    for hint in intent_hints:
        normalized_hint = str(hint).strip().lower()
        if not normalized_hint:
            continue

        if ":" in normalized_hint:
            prefix, value = normalized_hint.split(":", 1)
            column = field_aliases.get(prefix)
            if not column:
                continue
            normalized_value = value.replace("_", " ").strip()
            if normalized_value:
                structured[column].add(normalized_value)
            continue

        if re.fullmatch(r"[a-z0-9][a-z0-9_\-]{1,30}", normalized_hint):
            free_terms.add(normalized_hint.replace("_", " "))

    query_tokens = {
        token
        for token in re.split(r"[^a-z0-9]+", query.lower())
        if token
    }

    def _query_mentions_term(term: str) -> bool:
        if not query_tokens:
            return False
        parts = [part for part in re.split(r"[^a-z0-9]+", term.lower()) if part]
        return bool(parts) and all(part in query_tokens for part in parts)

    # Keep broad filters by default, but when multiple candidate values exist
    # for the same column (e.g., brand:acer + brand:asus), prefer values that
    # are explicitly mentioned in the user's query.
    if query_tokens:
        for column, terms in list(structured.items()):
            if len(terms) <= 1:
                continue

            matched_terms = {term for term in terms if _query_mentions_term(term)}
            if matched_terms:
                structured[column] = matched_terms

    # Keep highly specific filters only when explicitly mentioned in the query.
    if query_tokens:
        for specific_column in ("model", "name", "id"):
            terms = structured.get(specific_column)
            if not terms:
                continue
            matched_terms = {term for term in terms if _query_mentions_term(term)}
            if matched_terms:
                structured[specific_column] = matched_terms
            else:
                structured.pop(specific_column, None)

    result = {column: sorted(values) for column, values in structured.items() if values}
    if free_terms:
        result["free_text"] = sorted(free_terms)
    return result


def _build_vector_terms_context(vector_terms: Dict[str, list[str]]) -> str:
    if not vector_terms:
        return "- none"

    lines = []
    for column, terms in sorted(vector_terms.items()):
        lines.append(f"- {column}: {terms}")
    return "\n".join(lines)


def _validate_vector_term_usage(
    queries: Dict[str, str],
    vector_terms: Dict[str, list[str]],
) -> None:
    if not vector_terms:
        return

    all_sql = "\n".join(queries.values()).lower().replace("_", " ")

    # Field-specific terms should be present in SQL text.
    for column, terms in vector_terms.items():
        if column == "free_text":
            continue
        for term in terms:
            if term.lower() not in all_sql:
                raise ValueError(
                    f"Missing vector-derived term '{term}' for column '{column}' in generated SQL."
                )

    # Do not allow highly specific filters unless they were provided by vector terms.
    for sql_query in queries.values():
        _validate_no_unrequested_specific_filters(sql_query, vector_terms)


def _validate_no_unrequested_specific_filters(
    sql_query: str,
    vector_terms: Dict[str, list[str]],
) -> None:
    specific_columns = ("model", "name", "id")
    for column in specific_columns:
        if column in vector_terms:
            continue

        has_specific_filter = re.search(
            rf"\b{re.escape(column)}\b\s*(=|like|ilike)\b",
            sql_query,
            flags=re.IGNORECASE,
        )
        if has_specific_filter:
            raise ValueError(
                "Generated SQL introduced an unsupported specific filter for "
                f"'{column}'. Use only vector-derived constraints."
            )


def _enforce_case_insensitive_vector_filters(
    sql_query: str,
    vector_terms: Dict[str, list[str]],
    sql_dialect: str = "postgres",
) -> str:
    text_columns = {"brand", "category", "model", "name"}
    rewritten = sql_query
    is_sqlite = _normalize_sql_dialect(sql_dialect) == "sqlite"

    for column, terms in vector_terms.items():
        if column not in text_columns:
            continue
        for term in terms:
            if not term:
                continue
            escaped_term = re.escape(term)
            escaped_literal = term.replace("'", "''")
            if is_sqlite:
                replacement = f"LOWER({column}) LIKE '%{escaped_literal.lower()}%'"
            else:
                replacement = f"{column} ILIKE '%{escaped_literal}%'"
            pattern = re.compile(
                rf"\b{re.escape(column)}\b\s*=\s*'\s*{escaped_term}\s*'",
                flags=re.IGNORECASE,
            )
            rewritten = pattern.sub(replacement, rewritten)

            like_without_wildcards_pattern = re.compile(
                rf"\b{re.escape(column)}\b\s+(ILIKE|LIKE)\s*'\s*{escaped_term}\s*'",
                flags=re.IGNORECASE,
            )
            rewritten = like_without_wildcards_pattern.sub(replacement, rewritten)

    return rewritten


def _extract_sql(text: str) -> str:
    if not text:
        raise ValueError("OpenAI returned empty SQL output.")

    fenced = re.search(r"```(?:sql)?\s*(.*?)\s*```", text, re.IGNORECASE | re.DOTALL)
    sql = fenced.group(1).strip() if fenced else text.strip()

    if sql.endswith(";"):
        sql = sql[:-1].strip()

    return sql


def _extract_queries(text: str, allowed_uuids: list[str]) -> Dict[str, str]:
    if not text:
        raise ValueError("OpenAI returned empty SQL output.")

    fenced = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.IGNORECASE | re.DOTALL)
    payload = fenced.group(1).strip() if fenced else text.strip()

    try:
        data = json.loads(payload)
    except json.JSONDecodeError:
        return {allowed_uuids[0]: _extract_sql(payload)}

    items = data.get("queries", [])
    if not isinstance(items, list):
        raise ValueError("Invalid SQL query payload: 'queries' must be a list.")

    result: Dict[str, str] = {}
    allowed = set(allowed_uuids)
    for item in items:
        if not isinstance(item, dict):
            continue
        query_uuid = str(item.get("uuid", "")).strip()
        sql = str(item.get("sql", "")).strip()
        if not query_uuid or not sql:
            continue
        if query_uuid not in allowed:
            raise ValueError(f"OpenAI returned unknown SQL UUID: {query_uuid}")
        result[query_uuid] = _extract_sql(sql)

    return result


def _is_safe_select(sql_query: str) -> bool:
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


def _looks_single_value_query(sql_query: str) -> bool:
    normalized = re.sub(r"\s+", " ", sql_query.strip().lower())
    has_limit_one = bool(re.search(r"\blimit\s+1\b", normalized))
    has_aggregate = bool(re.search(r"\b(avg|min|max|count|sum)\s*\(", normalized))
    has_select_star = bool(re.search(r"\bselect\s+\*", normalized))
    if has_select_star:
        return False
    return has_aggregate or has_limit_one


def _build_sql_value_placeholder(sql_query_uuid: str) -> str:
    return f"{{{{{sql_query_uuid}}}}}"


def _normalize_sql_dialect(sql_dialect: Optional[str]) -> str:
    normalized = (sql_dialect or "postgres").strip().lower()
    if normalized in {"sqlite", "postgres", "postgresql"}:
        return "postgres" if normalized == "postgresql" else normalized
    return "postgres"


def _build_sql_schema_context(sql_dialect: str = "postgres") -> str:
    dialect = _normalize_sql_dialect(sql_dialect)
    if dialect == "sqlite":
        return (
            "Table products:\n"
            "- id INTEGER PRIMARY KEY\n"
            "- name TEXT\n"
            "- model TEXT\n"
            "- description TEXT\n"
            "- brand TEXT\n"
            "- category TEXT\n"
            "- price REAL\n"
            "- score REAL\n"
            "\n"
            "For user-facing analytics/recommendations, prefer querying products."
        )

    return (
        "Table products:\n"
        "- id SERIAL PRIMARY KEY\n"
        "- name TEXT\n"
        "- model TEXT UNIQUE NOT NULL\n"
        "- description TEXT\n"
        "- brand TEXT\n"
        "- category TEXT\n"
        "- price NUMERIC(10,2) NOT NULL\n"
        "- score NUMERIC(6,4) NOT NULL\n"
        "\n"
        "Table query_registry:\n"
        "- query_uuid UUID PRIMARY KEY\n"
        "- sql_query TEXT NOT NULL\n"
        "- request_id TEXT\n"
        "- trace_id TEXT\n"
        "- created_at TIMESTAMPTZ NOT NULL\n"
        "\n"
        "For user-facing analytics/recommendations, prefer querying products."
    )
