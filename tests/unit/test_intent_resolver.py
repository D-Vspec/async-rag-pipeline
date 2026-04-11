"""
Unit tests for the Intent Resolver block.

Uses a mock Qdrant client so no running Docker container is needed.
"""

import uuid
from typing import List
from unittest.mock import MagicMock, patch

import pytest

from src.contracts.intent import IntentContract
from src.blocks.intent_resolver.resolver import IntentResolver


def _make_hit(domain: str, hints: List[str], score: float) -> MagicMock:
    hit = MagicMock()
    hit.score = score
    hit.payload = {"domain": domain, "intent_hints": hints}
    return hit


# ─── IntentContract ───────────────────────────────────────────────────────────

class TestIntentContract:
    def test_defaults_populated(self):
        contract = IntentContract(query="test query", domain="laptops", intent_hints=["gaming"])
        assert contract.request_id
        assert contract.trace_id
        assert contract.contract_version == "1.0"
        assert contract.deadline_ms == 2200

    def test_ids_are_uuids(self):
        c = IntentContract(query="q", domain="d", intent_hints=[])
        uuid.UUID(c.request_id)  # raises if not valid UUID
        uuid.UUID(c.trace_id)

    def test_ids_are_unique_per_instance(self):
        a = IntentContract(query="q", domain="d", intent_hints=[])
        b = IntentContract(query="q", domain="d", intent_hints=[])
        assert a.request_id != b.request_id
        assert a.trace_id != b.trace_id


# ─── IntentResolver._aggregate ───────────────────────────────────────────────

class TestAggregate:
    def _resolver(self) -> IntentResolver:
        with patch("src.blocks.intent_resolver.resolver.QdrantClient"):
            return IntentResolver()

    def test_empty_hits_returns_general(self):
        r = self._resolver()
        domain, hints = r._aggregate([])
        assert domain == "general"
        assert hints == []

    def test_single_hit(self):
        r = self._resolver()
        hits = [_make_hit("laptops", ["brand:asus", "category:laptops"], 0.9)]
        domain, hints = r._aggregate(hits)
        assert domain == "laptops"
        assert "brand:asus" in hints
        assert "category:laptops" in hints

    def test_majority_domain_wins(self):
        r = self._resolver()
        hits = [
            _make_hit("laptops", ["gaming"], 0.85),
            _make_hit("laptops", ["affordable"], 0.80),
            _make_hit("phones", ["camera"], 0.60),
        ]
        domain, _ = r._aggregate(hits)
        assert domain == "laptops"

    def test_score_weighted_domain(self):
        # phones has 2 hits but laptops has a much higher cumulative score
        r = self._resolver()
        hits = [
            _make_hit("laptops", [], 0.95),
            _make_hit("phones", [], 0.50),
            _make_hit("phones", [], 0.50),
        ]
        domain, _ = r._aggregate(hits)
        # laptops: 0.95; phones: 1.00 — phones wins by weighted sum
        assert domain == "phones"

    def test_low_frequency_hints_filtered(self):
        # Low-score structured hint should be excluded.
        r = self._resolver()
        hits = [
            _make_hit("laptops", ["brand:asus", "category:laptops"], 0.90),
            _make_hit("laptops", ["brand:asus", "category:laptops"], 0.88),
            _make_hit("laptops", ["brand:acer"], 0.10),
        ]
        _, hints = r._aggregate(hits)
        assert "brand:asus" in hints
        assert "category:laptops" in hints
        assert "brand:acer" not in hints

    def test_hints_sorted(self):
        r = self._resolver()
        hits = [_make_hit("audio", ["brand:asus", "category:laptops", "item_name:nitro_16"], 0.9)]
        _, hints = r._aggregate(hits)
        assert hints == sorted(hints)

    def test_non_structured_hints_are_ignored(self):
        r = self._resolver()
        hits = [_make_hit("laptops", ["creative", "portable"], 0.9)]
        _, hints = r._aggregate(hits)
        assert hints == []

    def test_spider_structured_hints_are_kept(self):
        r = self._resolver()
        hits = [
            _make_hit(
                "concert_singer",
                ["db:concert_singer", "table:singer", "column:singer_name", "value:taylor_swift"],
                0.91,
            )
        ]
        domain, hints = r._aggregate(hits)

        assert domain == "concert_singer"
        assert "db:concert_singer" in hints
        assert "table:singer" in hints
        assert "column:singer_name" in hints
        assert "value:taylor_swift" in hints

    def test_metadata_fields_become_hints(self):
        r = self._resolver()
        hit = _make_hit("shopping", ["shopping"], 0.95)
        hit.payload.update(
            {
                "item_id": "SKU-APL-IP15",
                "item_name": "iPhone 15",
                "brand_name": "Apple",
                "product_id": 42,
                "product_name": "Nitro 16",
                "product_model": "AN16-41-R7GJ",
                "category": "laptops",
            }
        )

        _, hints = r._aggregate([hit])

        assert "brand:apple" in hints
        assert "item_id:sku_apl_ip15" in hints
        assert "item_name:iphone_15" in hints
        assert "product_id:42" in hints
        assert "product_name:nitro_16" in hints
        assert "product_model:an16_41_r7gj" in hints
        assert "category:laptops" in hints


# ─── IntentResolver.resolve (end-to-end with mocks) ──────────────────────────

class TestResolve:
    def _make_resolver(self, hits):
        with patch("src.blocks.intent_resolver.resolver.QdrantClient") as MockClient:
            resolver = IntentResolver()
            resolver._client.search = MagicMock(return_value=hits)
            return resolver

    @patch("src.blocks.intent_resolver.resolver.embed", return_value=[0.1] * 384)
    def test_returns_intent_contract(self, mock_embed):
        hits = [_make_hit("laptops", ["brand:asus", "category:laptops"], 0.88)]
        resolver = self._make_resolver(hits)
        result = resolver.resolve("cheap gaming laptop")
        assert isinstance(result, IntentContract)
        assert result.domain == "laptops"
        assert "brand:asus" in result.intent_hints
        assert result.query == "cheap gaming laptop"

    @patch("src.blocks.intent_resolver.resolver.embed", return_value=[0.1] * 384)
    def test_passthrough_ids(self, mock_embed):
        hits = [_make_hit("phones", ["camera"], 0.75)]
        resolver = self._make_resolver(hits)
        result = resolver.resolve(
            "good camera phone",
            request_id="req-123",
            trace_id="trace-456",
        )
        assert result.request_id == "req-123"
        assert result.trace_id == "trace-456"

    @patch("src.blocks.intent_resolver.resolver.embed", return_value=[0.1] * 384)
    def test_custom_deadline(self, mock_embed):
        hits = [_make_hit("general", [], 0.50)]
        resolver = self._make_resolver(hits)
        result = resolver.resolve("anything", deadline_ms=5000)
        assert result.deadline_ms == 5000

    @patch("src.blocks.intent_resolver.resolver.embed", return_value=[0.1] * 384)
    def test_no_hits_falls_back_to_general(self, mock_embed):
        resolver = self._make_resolver([])
        result = resolver.resolve("completely unknown query")
        assert result.domain == "general"
        assert result.intent_hints == []

    @patch("src.blocks.intent_resolver.resolver.embed", return_value=[0.1] * 384)
    def test_search_falls_back_without_threshold_when_initial_search_empty(self, mock_embed):
        with patch("src.blocks.intent_resolver.resolver.QdrantClient"):
            resolver = IntentResolver()

        hit = _make_hit("shopping", ["shopping"], 0.39)
        hit.payload.update({"brand_name": "Acer", "category": "laptops"})

        resolver._client.search = MagicMock(side_effect=[[], [hit]])

        result = resolver.resolve("how many acer products do you have")

        assert result.domain == "shopping"
        assert "brand:acer" in result.intent_hints
        assert resolver._client.search.call_count == 2
