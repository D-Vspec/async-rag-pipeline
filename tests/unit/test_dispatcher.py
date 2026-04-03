import asyncio
import uuid
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

from src.contracts.intent import IntentContract
from src.orchestrators.dispatcher import AsyncDispatcher


def _generated_sql_token(tag: str) -> str:
    return f"AUTO_SQL::{tag}"


class TestAsyncDispatcher:
    def test_dispatch_fans_out_with_shared_uuid(self):
        llm = AsyncMock()
        query_generator = AsyncMock()
        generated_query_uuid = "11111111-1111-1111-1111-111111111111"

        llm.generate_skeleton.return_value = "Top options under {{price_max}} are {{model_1}} at {{price_1}}."
        query_generator.generate_queries.return_value = {
            generated_query_uuid: _generated_sql_token("fanout")
        }

        dispatcher = AsyncDispatcher(llm_generator=llm, query_generator=query_generator)
        resolved = IntentContract(
            request_id="req-1",
            trace_id="trace-1",
            query="affordable gaming laptop",
            domain="laptops",
            intent_hints=["affordable", "gaming"],
            deadline_ms=2200,
        )

        result = asyncio.run(dispatcher.dispatch(resolved))

        assert result.narrative_skeleton.startswith("Top options")
        assert result.sql_query.startswith("AUTO_SQL::")
        assert generated_query_uuid in result.sql_queries
        assert result.context.request_id == "req-1"
        assert result.context.trace_id == "trace-1"
        assert result.context.deadline_ms == 2200

        uuid.UUID(result.context.sql_query_uuid)
        assert len(result.context.sql_query_uuids) == 1

        llm_request = llm.generate_skeleton.await_args.args[0]
        sql_request = query_generator.generate_queries.await_args.args[0]

        assert llm_request.context.sql_query_uuid == result.context.sql_query_uuid
        assert sql_request.context.sql_query_uuid == result.context.sql_query_uuid
        assert llm_request.context.sql_query_uuids == result.context.sql_query_uuids
        assert sql_request.context.sql_query_uuids == result.context.sql_query_uuids
        assert llm_request.query == resolved.query
        assert sql_request.query == resolved.query

    def test_dispatch_assigns_unique_uuid_per_request(self):
        llm = AsyncMock()
        query_generator = AsyncMock()
        llm.generate_skeleton.return_value = "template"
        query_generator.generate_queries.return_value = {
            "11111111-1111-1111-1111-111111111111": _generated_sql_token("uuid")
        }

        dispatcher = AsyncDispatcher(llm_generator=llm, query_generator=query_generator)

        resolved = IntentContract(
            request_id="req-2",
            trace_id="trace-2",
            query="cheap laptop",
            domain="laptops",
            intent_hints=["affordable"],
        )

        first = asyncio.run(dispatcher.dispatch(resolved))
        second = asyncio.run(dispatcher.dispatch(resolved))

        assert first.context.sql_query_uuid != second.context.sql_query_uuid

    def test_dispatch_executes_query_assigned_to_uuid(self):
        llm = AsyncMock()
        query_generator = AsyncMock()
        query_executor = MagicMock()
        first_uuid = "11111111-1111-1111-1111-111111111111"
        second_uuid = "22222222-2222-2222-2222-222222222222"

        llm.generate_skeleton.return_value = "template"
        query_generator.generate_queries.return_value = {
            first_uuid: _generated_sql_token("execute-1"),
            second_uuid: _generated_sql_token("execute-2"),
        }

        def _assign_and_execute_side_effect(query_uuid, sql_query, request_id=None, trace_id=None):
            return {query_uuid: [{"model": "Zephyr G14", "price": 1099.99}]}

        query_executor.assign_and_execute.side_effect = _assign_and_execute_side_effect

        dispatcher = AsyncDispatcher(
            llm_generator=llm,
            query_generator=query_generator,
            query_executor=query_executor,
        )
        resolved = IntentContract(
            request_id="req-3",
            trace_id="trace-3",
            query="best laptop under 1200",
            domain="laptops",
            intent_hints=["affordable"],
        )

        result = asyncio.run(dispatcher.dispatch(resolved))

        assert query_executor.assign_and_execute.call_count == 2
        assert result.query_rows is not None
        assert first_uuid in result.query_rows
        assert second_uuid in result.query_rows
        assert result.query_rows[first_uuid][0]["model"] == "Zephyr G14"

    def test_dispatch_jit_merges_uuid_placeholder_before_return(self):
        llm = AsyncMock()
        query_generator = AsyncMock()
        query_executor = MagicMock()

        async def _skeleton_side_effect(request):
            return (
                "The cheapest product is priced at "
                f"{{{{{request.context.sql_query_uuid}}}}}."
            )

        llm.generate_skeleton.side_effect = _skeleton_side_effect
        query_generator.generate_queries.side_effect = (
            lambda request: {request.context.sql_query_uuid: _generated_sql_token("jit")}
        )

        def _assign_and_execute_side_effect(query_uuid, sql_query, request_id=None, trace_id=None):
            return {query_uuid: [{"price": Decimal("949.00")}]}

        query_executor.assign_and_execute.side_effect = _assign_and_execute_side_effect

        dispatcher = AsyncDispatcher(
            llm_generator=llm,
            query_generator=query_generator,
            query_executor=query_executor,
        )
        resolved = IntentContract(
            request_id="req-4",
            trace_id="trace-4",
            query="cheapest product",
            domain="general",
            intent_hints=[],
        )

        result = asyncio.run(dispatcher.dispatch(resolved))

        assert "{{" not in result.narrative_skeleton
        assert "949.00" in result.narrative_skeleton

    def test_dispatch_remaps_unknown_uuid_placeholder_to_generated_sql_uuid(self):
        llm = AsyncMock()
        query_generator = AsyncMock()
        query_executor = MagicMock()

        generated_uuid = "11111111-1111-1111-1111-111111111111"
        stray_uuid = "22222222-2222-2222-2222-222222222222"

        llm.generate_skeleton.return_value = (
            "We have Acer laptops including models like "
            "ASUS ROG Zephyrus G14 and "
            f"{{{{{stray_uuid}}}}} available."
        )
        query_generator.generate_queries.return_value = {
            generated_uuid: _generated_sql_token("placeholder-remap")
        }

        def _assign_and_execute_side_effect(query_uuid, sql_query, request_id=None, trace_id=None):
            return {query_uuid: [{"name": "ASUS ROG Zephyrus G14"}]}

        query_executor.assign_and_execute.side_effect = _assign_and_execute_side_effect

        dispatcher = AsyncDispatcher(
            llm_generator=llm,
            query_generator=query_generator,
            query_executor=query_executor,
        )
        resolved = IntentContract(
            request_id="req-5",
            trace_id="trace-5",
            query="which acer laptop do you have",
            domain="laptops",
            intent_hints=["brand:acer", "brand:asus", "category:laptops"],
        )

        result = asyncio.run(dispatcher.dispatch(resolved))

        assert "{{" not in result.narrative_skeleton
        assert generated_uuid not in result.narrative_skeleton
        assert stray_uuid not in result.narrative_skeleton
        assert "ASUS ROG Zephyrus G14" in result.narrative_skeleton

    def test_dispatch_allocates_multiple_uuids_for_multi_attribute_query(self):
        llm = AsyncMock()
        query_generator = AsyncMock()

        async def _skeleton_side_effect(request):
            first_uuid, second_uuid = request.context.sql_query_uuids[:2]
            return f"The product is {{{{{first_uuid}}}}} and costs {{{{{second_uuid}}}}}."

        async def _query_side_effect(request):
            first_uuid, second_uuid = request.context.sql_query_uuids[:2]
            return {
                first_uuid: _generated_sql_token("name"),
                second_uuid: _generated_sql_token("price"),
            }

        llm.generate_skeleton.side_effect = _skeleton_side_effect
        query_generator.generate_queries.side_effect = _query_side_effect

        dispatcher = AsyncDispatcher(llm_generator=llm, query_generator=query_generator)
        resolved = IntentContract(
            request_id="req-6",
            trace_id="trace-6",
            query="what is the name and price of the acer laptop you have",
            domain="laptops",
            intent_hints=["brand:acer", "category:laptops"],
        )

        result = asyncio.run(dispatcher.dispatch(resolved))

        assert len(result.context.sql_query_uuids) == 2

        llm_request = llm.generate_skeleton.await_args.args[0]
        sql_request = query_generator.generate_queries.await_args.args[0]
        assert len(llm_request.context.sql_query_uuids) == 2
        assert len(sql_request.context.sql_query_uuids) == 2
