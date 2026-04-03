from types import SimpleNamespace

from src.blocks.openai_dispatch.generators import OpenAISkeletonGenerator
from src.contracts.dispatch import DispatchContext, LLMDispatchRequest


class _FakeResponses:
    def __init__(self, output_text: str):
        self._output_text = output_text
        self.last_kwargs = None

    def create(self, **kwargs):
        self.last_kwargs = kwargs
        return SimpleNamespace(output_text=self._output_text)


class _FakeClient:
    def __init__(self, output_text: str):
        self.responses = _FakeResponses(output_text)


def _request(
    sql_query_uuid: str = "123e4567-e89b-12d3-a456-426614174000",
    sql_query_uuids: list[str] | None = None,
) -> LLMDispatchRequest:
    if sql_query_uuids is None:
        sql_query_uuids = [sql_query_uuid, "123e4567-e89b-12d3-a456-426614174001"]

    return LLMDispatchRequest(
        context=DispatchContext(
            request_id="req-1",
            trace_id="trace-1",
            deadline_ms=2200,
            sql_query_uuid=sql_query_uuid,
            sql_query_uuids=sql_query_uuids,
        ),
        query="what is the average price of jeans",
        domain="general",
        intent_hints=[],
    )


def test_skeleton_prompt_includes_sql_query_uuid_and_placeholder_instruction():
    fake_client = _FakeClient(
        "The average price is represented by {{123e4567-e89b-12d3-a456-426614174000}}."
    )

    generator = OpenAISkeletonGenerator(api_key="test-key")
    generator._get_client = lambda: fake_client

    request = _request()
    result = generator._generate_skeleton_sync(request)

    assert "{{123e4567-e89b-12d3-a456-426614174000}}" in result

    payload = fake_client.responses.last_kwargs["input"]
    user_content = payload[1]["content"]
    assert "SQL query UUIDs:" in user_content
    assert "Use one or more exact placeholders" in user_content


def test_skeleton_prompt_uses_singular_uuid_instruction_when_only_one_uuid():
    fake_client = _FakeClient(
        "The average price is represented by {{123e4567-e89b-12d3-a456-426614174000}}."
    )

    generator = OpenAISkeletonGenerator(api_key="test-key")
    generator._get_client = lambda: fake_client

    request = _request(
        sql_query_uuids=["123e4567-e89b-12d3-a456-426614174000"],
    )
    generator._generate_skeleton_sync(request)

    payload = fake_client.responses.last_kwargs["input"]
    user_content = payload[1]["content"]
    assert "SQL query UUID:" in user_content
    assert "SQL query UUIDs:" not in user_content
    assert "There is only one SQL value" in user_content
    assert "Use exactly this placeholder" in user_content


def test_skeleton_wraps_plain_uuid_as_placeholder():
    fake_client = _FakeClient("The average price placeholder is 123e4567-e89b-12d3-a456-426614174000.")

    generator = OpenAISkeletonGenerator(api_key="test-key")
    generator._get_client = lambda: fake_client

    request = _request()
    result = generator._generate_skeleton_sync(request)

    assert "{{123e4567-e89b-12d3-a456-426614174000}}" in result


def test_skeleton_appends_placeholder_when_missing():
    fake_client = _FakeClient("The average price is available from live SQL.")

    generator = OpenAISkeletonGenerator(api_key="test-key")
    generator._get_client = lambda: fake_client

    request = _request()
    result = generator._generate_skeleton_sync(request)

    assert result.endswith("{{123e4567-e89b-12d3-a456-426614174000}}")


def test_skeleton_removes_unknown_uuid_placeholders_from_llm_output():
    fake_client = _FakeClient(
        "We have Acer laptops including {{dae5b8d4-54c8-433d-872b-fd62d1ba664e}} available."
    )

    generator = OpenAISkeletonGenerator(api_key="test-key")
    generator._get_client = lambda: fake_client

    request = _request()
    result = generator._generate_skeleton_sync(request)

    assert "{{dae5b8d4-54c8-433d-872b-fd62d1ba664e}}" not in result
    assert "{{123e4567-e89b-12d3-a456-426614174000}}" in result


def test_skeleton_does_not_inject_placeholder_when_no_uuid_input():
    fake_client = _FakeClient("We have Acer laptops available.")

    generator = OpenAISkeletonGenerator(api_key="test-key")
    generator._get_client = lambda: fake_client

    request = LLMDispatchRequest(
        context=DispatchContext(
            request_id="req-1",
            trace_id="trace-1",
            deadline_ms=2200,
            sql_query_uuid="",
            sql_query_uuids=[],
        ),
        query="which acer laptop do you have",
        domain="laptops",
        intent_hints=["brand:acer", "category:laptops"],
    )
    result = generator._generate_skeleton_sync(request)

    assert "{{" not in result
