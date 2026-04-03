from decimal import Decimal

from src.blocks.jit_merger import JITMerger


def test_merge_replaces_uuid_placeholder_with_scalar_value():
    merger = JITMerger()

    merged = merger.merge(
        narrative_skeleton="Average price is {{123e4567-e89b-12d3-a456-426614174000}}.",
        sql_queries={"123e4567-e89b-12d3-a456-426614174000": "SELECT AVG(price) AS value FROM products"},
        query_rows={"123e4567-e89b-12d3-a456-426614174000": [{"average_price": Decimal("1049.24")}]},
    )

    assert merged == "Average price is 1049.24."


def test_merge_keeps_text_when_rows_missing():
    merger = JITMerger()
    original = "Average price is {{123e4567-e89b-12d3-a456-426614174000}}."

    merged = merger.merge(
        narrative_skeleton=original,
        sql_queries={"123e4567-e89b-12d3-a456-426614174000": "SELECT AVG(price) AS value FROM products"},
        query_rows=None,
    )

    assert merged == original
