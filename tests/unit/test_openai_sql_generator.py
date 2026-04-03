from types import SimpleNamespace

import pytest

from src.blocks.openai_dispatch.generators import (
    OpenAISQLGenerator,
    _enforce_case_insensitive_vector_filters,
    _extract_vector_terms,
    _validate_vector_term_usage,
)
from src.contracts.dispatch import DispatchContext, SQLDispatchRequest


class _FakeResponses:
    def __init__(self, output_text: str | list[str]):
        self._output_text = output_text
        self.last_kwargs = None
        self.calls = 0

    def create(self, **kwargs):
        self.last_kwargs = kwargs
        self.calls += 1
        if isinstance(self._output_text, list):
            index = min(self.calls - 1, len(self._output_text) - 1)
            return SimpleNamespace(output_text=self._output_text[index])
        return SimpleNamespace(output_text=self._output_text)


class _FakeClient:
    def __init__(self, output_text: str | list[str]):
        self.responses = _FakeResponses(output_text)


def _request() -> SQLDispatchRequest:
    return SQLDispatchRequest(
        context=DispatchContext(
            request_id="req-1",
            trace_id="trace-1",
            deadline_ms=2200,
            sql_query_uuid="123e4567-e89b-12d3-a456-426614174000",
            sql_query_uuids=["123e4567-e89b-12d3-a456-426614174000"],
        ),
        query="show top 2 laptops by score",
        domain="laptops",
        intent_hints=["top", "ranking", "brand:acer"],
    )


def test_sql_generator_prompt_includes_schema_context():
    fake_client = _FakeClient(
        '{"queries":[{"uuid":"123e4567-e89b-12d3-a456-426614174000","sql":"SELECT MAX(price) AS value FROM products WHERE brand ILIKE \'%acer%\'"}]}'
    )

    generator = OpenAISQLGenerator(api_key="test-key")
    generator._get_client = lambda: fake_client

    request = _request()
    result = generator._generate_queries_sync(request)

    assert "123e4567-e89b-12d3-a456-426614174000" in result
    assert result["123e4567-e89b-12d3-a456-426614174000"].startswith("SELECT")

    assert fake_client.responses.last_kwargs is not None
    payload = fake_client.responses.last_kwargs["input"]
    system_content = payload[0]["content"]
    user_content = payload[1]["content"]

    assert "returns exactly one row and one value" in system_content
    assert "Use only tables/columns from the provided schema" in system_content
    assert "Database schema:" in user_content
    assert "Available SQL UUIDs:" in user_content
    assert "Table products:" in user_content
    assert "name TEXT" in user_content
    assert "price NUMERIC(10,2) NOT NULL" in user_content
    assert "description TEXT" in user_content
    assert "brand TEXT" in user_content
    assert "category TEXT" in user_content
    assert "Table query_registry:" in user_content
    assert "Vector-derived SQL constraints:" in user_content
    assert "brand: ['acer']" in user_content
    assert "Available SQL UUIDs:" in user_content
    assert "User query:" in user_content
    assert "Domain:" in user_content
    assert "Intent hints:" not in user_content


def test_sql_generator_task_answer_mode_allows_non_single_value_shape():
    fake_client = _FakeClient(
        '{"queries":[{"uuid":"123e4567-e89b-12d3-a456-426614174000","sql":"SELECT name, country, age FROM singer ORDER BY age DESC"}]}'
    )

    generator = OpenAISQLGenerator(api_key="test-key")
    generator._get_client = lambda: fake_client

    request = SQLDispatchRequest(
        context=DispatchContext(
            request_id="req-task-1",
            trace_id="trace-task-1",
            deadline_ms=2200,
            sql_query_uuid="123e4567-e89b-12d3-a456-426614174000",
            sql_query_uuids=["123e4567-e89b-12d3-a456-426614174000"],
        ),
        query="Show name, country, age for all singers ordered by age from the oldest to the youngest.",
        domain="concert_singer",
        intent_hints=["feature:order_by"],
        response_shape="task_answer",
        schema_context="Table singer:\n- name TEXT\n- country TEXT\n- age INTEGER",
        sql_dialect="sqlite",
    )

    result = generator._generate_queries_sync(request)
    sql = result["123e4567-e89b-12d3-a456-426614174000"].lower()

    assert "select name, country, age from singer order by age desc" == sql

    payload = fake_client.responses.last_kwargs["input"]
    system_content = payload[0]["content"]

    assert "returns exactly one row and one value" not in system_content
    assert "return all matching rows and requested columns" in system_content


def test_extract_vector_terms_maps_prefixed_hints_to_columns():
    terms = _extract_vector_terms(
        [
            "brand:acer",
            "product_model:nitro_16",
            "item_name:acer_nitro_16",
            "category:laptops",
            "shopping",
        ]
    )

    assert terms["brand"] == ["acer"]
    assert terms["model"] == ["nitro 16"]
    assert terms["name"] == ["acer nitro 16"]
    assert terms["category"] == ["laptops"]
    assert "shopping" in terms["free_text"]


def test_extract_vector_terms_drops_specific_terms_not_mentioned_in_query():
    terms = _extract_vector_terms(
        [
            "brand:acer",
            "category:laptops",
            "product_model:nitro_16",
            "item_name:acer_nitro_16",
            "item_id:4",
        ],
        query="how many acer laptops do you have",
    )

    assert terms["brand"] == ["acer"]
    assert terms["category"] == ["laptops"]
    assert "model" not in terms
    assert "name" not in terms
    assert "id" not in terms


def test_extract_vector_terms_prefers_query_mentioned_brand_when_multiple_present():
    terms = _extract_vector_terms(
        [
            "brand:acer",
            "brand:asus",
            "category:laptops",
            "feature:laptops",
        ],
        query="what acer laptops do you have",
    )

    assert terms["brand"] == ["acer"]
    assert terms["category"] == ["laptops"]


def test_validate_vector_term_usage_raises_when_missing_required_term():
    vector_terms = {
        "brand": ["acer"],
        "category": ["laptops"],
    }
    queries = {
        "123e4567-e89b-12d3-a456-426614174000": "SELECT price AS value FROM products WHERE category ILIKE '%laptops%' LIMIT 1"
    }

    with pytest.raises(ValueError, match="Missing vector-derived term 'acer'"):
        _validate_vector_term_usage(queries, vector_terms)


def test_sql_generator_retries_when_vector_terms_missing():
    fake_client = _FakeClient(
        [
            '{"queries":[{"uuid":"123e4567-e89b-12d3-a456-426614174000","sql":"SELECT price AS value FROM products WHERE category ILIKE \'%laptops%\' LIMIT 1"}]}',
            '{"queries":[{"uuid":"123e4567-e89b-12d3-a456-426614174000","sql":"SELECT price AS value FROM products WHERE category ILIKE \'%laptops%\' AND brand ILIKE \'%acer%\' LIMIT 1"}]}'
        ]
    )

    generator = OpenAISQLGenerator(api_key="test-key")
    generator._get_client = lambda: fake_client

    request = _request()
    result = generator._generate_queries_sync(request)

    sql = result["123e4567-e89b-12d3-a456-426614174000"].lower()
    assert "acer" in sql
    assert fake_client.responses.calls == 2


def test_sql_generator_retries_when_sql_adds_unrequested_specific_filter():
    fake_client = _FakeClient(
        [
            '{"queries":[{"uuid":"123e4567-e89b-12d3-a456-426614174000","sql":"SELECT price AS value FROM products WHERE model ILIKE \'zephyrus\' AND brand ILIKE \'%asus%\' AND category ILIKE \'%laptops%\' LIMIT 1"}]}',
            '{"queries":[{"uuid":"123e4567-e89b-12d3-a456-426614174000","sql":"SELECT price AS value FROM products WHERE brand ILIKE \'%asus%\' AND category ILIKE \'%laptops%\' LIMIT 1"}]}'
        ]
    )

    generator = OpenAISQLGenerator(api_key="test-key")
    generator._get_client = lambda: fake_client

    request = SQLDispatchRequest(
        context=DispatchContext(
            request_id="req-2",
            trace_id="trace-2",
            deadline_ms=2200,
            sql_query_uuid="123e4567-e89b-12d3-a456-426614174000",
            sql_query_uuids=["123e4567-e89b-12d3-a456-426614174000"],
        ),
        query="what is the price of the zephyrus model you have",
        domain="laptops",
        intent_hints=["brand:asus", "category:laptops"],
    )

    result = generator._generate_queries_sync(request)

    sql = result["123e4567-e89b-12d3-a456-426614174000"].lower()
    assert " model " not in sql
    assert fake_client.responses.calls == 2


def test_sql_generator_requires_one_query_per_uuid_when_multiple_uuids_provided():
    fake_client = _FakeClient(
        [
            '{"queries":[{"uuid":"123e4567-e89b-12d3-a456-426614174000","sql":"SELECT name || \' \' || price AS value FROM products WHERE brand ILIKE \'%acer%\' LIMIT 1"}]}',
            '{"queries":[{"uuid":"123e4567-e89b-12d3-a456-426614174000","sql":"SELECT name AS value FROM products WHERE brand ILIKE \'%acer%\' AND category ILIKE \'%laptops%\' LIMIT 1"},{"uuid":"123e4567-e89b-12d3-a456-426614174001","sql":"SELECT price AS value FROM products WHERE brand ILIKE \'%acer%\' AND category ILIKE \'%laptops%\' LIMIT 1"}]}'
        ]
    )

    generator = OpenAISQLGenerator(api_key="test-key")
    generator._get_client = lambda: fake_client

    request = SQLDispatchRequest(
        context=DispatchContext(
            request_id="req-3",
            trace_id="trace-3",
            deadline_ms=2200,
            sql_query_uuid="123e4567-e89b-12d3-a456-426614174000",
            sql_query_uuids=[
                "123e4567-e89b-12d3-a456-426614174000",
                "123e4567-e89b-12d3-a456-426614174001",
            ],
        ),
        query="what is the name and price of the acer laptop you have",
        domain="laptops",
        intent_hints=["brand:acer", "category:laptops"],
    )

    result = generator._generate_queries_sync(request)

    assert len(result) == 2
    assert fake_client.responses.calls == 2


def test_enforce_case_insensitive_vector_filters_rewrites_equality_for_text_terms():
    sql = "SELECT COUNT(*) AS value FROM products WHERE brand = 'acer'"
    vector_terms = {"brand": ["acer"]}

    rewritten = _enforce_case_insensitive_vector_filters(sql, vector_terms)

    assert "brand ILIKE '%acer%'" in rewritten
    assert "brand = 'acer'" not in rewritten


def test_enforce_case_insensitive_vector_filters_rewrites_like_without_wildcards():
    sql = "SELECT price AS value FROM products WHERE model ILIKE 'zephyrus' LIMIT 1"
    vector_terms = {"model": ["zephyrus"]}

    rewritten = _enforce_case_insensitive_vector_filters(sql, vector_terms)

    assert "model ILIKE '%zephyrus%'" in rewritten
