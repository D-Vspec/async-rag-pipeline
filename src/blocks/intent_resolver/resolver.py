"""
Intent Resolver block.

Accepts a raw user query and returns a normalized IntentContract by:
  1. Embedding the query with a local sentence-transformer model.
  2. Querying Qdrant for the top-K nearest seed examples.
  3. Aggregating domain (majority vote) and intent_hints (score-weighted
     frequency) from the retrieved neighbours.
  4. Returning a fully populated IntentContract.

This block is stateless beyond the Qdrant client — it owns no constraint
logic; that is the responsibility of the SQL Generator.
"""

from __future__ import annotations

import json
import re
import uuid
from collections import Counter, defaultdict
from types import SimpleNamespace
from typing import List, Optional
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from qdrant_client import QdrantClient
from qdrant_client.http.models import ScoredPoint

from src.contracts.intent import IntentContract
from src.config.settings import settings
from src.blocks.intent_resolver.embedder import embed


class IntentResolver:
    """Resolves raw user queries into IntentContracts via vector similarity."""

    def __init__(
        self,
        qdrant_host: Optional[str] = None,
        qdrant_port: Optional[int] = None,
        collection: Optional[str] = None,
        embedding_model: Optional[str] = None,
        top_k: Optional[int] = None,
        score_threshold: Optional[float] = None,
    ) -> None:
        self._host = qdrant_host or settings.qdrant_host
        self._port = qdrant_port or settings.qdrant_port
        self._collection = collection or settings.qdrant_collection
        self._model = embedding_model or settings.embedding_model
        self._top_k = top_k if top_k is not None else settings.intent_top_k
        self._threshold = (
            score_threshold
            if score_threshold is not None
            else settings.intent_score_threshold
        )
        self._client = QdrantClient(host=self._host, port=self._port)

    # ─────────────────────────────────────────────────────────────────────────
    # Public interface
    # ─────────────────────────────────────────────────────────────────────────

    def resolve(
        self,
        query: str,
        request_id: Optional[str] = None,
        trace_id: Optional[str] = None,
        deadline_ms: Optional[int] = None,
    ) -> IntentContract:
        """
        Resolve a raw user query into an IntentContract.

        Args:
            query:       Raw user-facing query string.
            request_id:  Optional externally supplied request identifier.
            trace_id:    Optional externally supplied trace identifier.
            deadline_ms: Budget in milliseconds for the full pipeline.

        Returns:
            A populated IntentContract ready for the SQL Generator.
        """
        vector = embed(query, self._model)
        hits = self._search(vector)
        domain, intent_hints = self._aggregate(hits, query)

        return IntentContract(
            request_id=request_id or str(uuid.uuid4()),
            query=query,
            domain=domain,
            intent_hints=intent_hints,
            trace_id=trace_id or str(uuid.uuid4()),
            deadline_ms=deadline_ms if deadline_ms is not None else settings.default_deadline_ms,
        )

    # ─────────────────────────────────────────────────────────────────────────
    # Internal helpers
    # ─────────────────────────────────────────────────────────────────────────

    def _search(self, vector: List[float]) -> List[ScoredPoint]:
        """Return top-K scored points from Qdrant above the score threshold."""
        try:
            hits = self._client.search(
                collection_name=self._collection,
                query_vector=vector,
                limit=self._top_k,
                score_threshold=self._threshold,
                with_payload=True,
            )
            if hits:
                return hits
            return self._client.search(
                collection_name=self._collection,
                query_vector=vector,
                limit=self._top_k,
                with_payload=True,
            )
        except AttributeError:
            # qdrant-client >= 1.11 replaced `search()` with `query_points()`.
            pass

        try:
            response = self._client.query_points(
                collection_name=self._collection,
                query=vector,
                limit=self._top_k,
                score_threshold=self._threshold,
                with_payload=True,
            )
            hits = list(getattr(response, "points", response))
            if hits:
                return hits

            fallback = self._client.query_points(
                collection_name=self._collection,
                query=vector,
                limit=self._top_k,
                with_payload=True,
            )
            return list(getattr(fallback, "points", fallback))
        except Exception as exc:
            # Old Qdrant servers (e.g. 1.9.x) do not implement `/points/query`.
            # When that happens, call the legacy `/points/search` endpoint directly.
            if "404" not in str(exc):
                raise
            return self._legacy_rest_search(vector)

    def _legacy_rest_search(self, vector: List[float]) -> List[ScoredPoint]:
        """Use pre-1.10 Qdrant REST API (`/points/search`) for compatibility."""
        collection = quote(self._collection, safe="")
        url = f"http://{self._host}:{self._port}/collections/{collection}/points/search"
        def _post_search(score_threshold: Optional[float]) -> List[ScoredPoint]:
            body = {
                "vector": vector,
                "limit": self._top_k,
                "with_payload": True,
            }
            if score_threshold is not None:
                body["score_threshold"] = score_threshold

            request = Request(
                url=url,
                data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )

            try:
                with urlopen(request, timeout=30) as response:
                    payload = json.loads(response.read().decode("utf-8"))
            except HTTPError:
                raise

            result = payload.get("result", []) or []
            return [
                SimpleNamespace(score=point.get("score", 0.0), payload=point.get("payload") or {})
                for point in result
            ]

        hits = _post_search(self._threshold)
        if hits:
            return hits
        return _post_search(None)

    def _aggregate(self, hits: List[ScoredPoint], query: str = "") -> tuple[str, List[str]]:
        """
        Derive domain and intent_hints from scored neighbours.

        Domain:       majority vote, weighted by similarity score.
        Intent hints: hints whose score-weighted frequency exceeds a
                      fraction of the best-scoring neighbour's score,
                      ensuring only well-supported hints are included.
        """
        if not hits:
            return "general", []

        # Weighted vote for domain
        domain_scores: Counter = Counter()
        hint_scores: defaultdict[str, float] = defaultdict(float)
        metadata_hint_scores: defaultdict[str, float] = defaultdict(float)
        brand_scores: defaultdict[str, float] = defaultdict(float)
        category_scores: defaultdict[str, float] = defaultdict(float)
        model_scores: defaultdict[str, float] = defaultdict(float)
        feature_scores: defaultdict[str, float] = defaultdict(float)

        query_normalized = self._normalize_entity_token(query)
        query_tokens = {
            token
            for token in re.split(r"[^a-z0-9]+", query.lower())
            if token
        }

        for hit in hits:
            payload = hit.payload or {}
            score = hit.score
            d = payload.get("domain", "general")
            domain_scores[d] += score
            for hint in payload.get("intent_hints", []):
                normalized_hint = str(hint).strip().lower()
                if self._is_structured_hint(normalized_hint):
                    hint_scores[normalized_hint] += score
                elif self._looks_like_feature_hint(normalized_hint):
                    token = self._normalize_entity_token(normalized_hint)
                    if token and self._query_mentions(token, query_normalized, query_tokens):
                        feature_scores[token] += score

            for field, prefix in (
                ("item_id", "item_id"),
                ("item_name", "item_name"),
                ("brand_name", "brand"),
                ("product_id", "product_id"),
                ("product_name", "product_name"),
                ("product_model", "product_model"),
                ("category", "category"),
            ):
                raw_value = payload.get(field)
                if raw_value:
                    token = self._normalize_entity_token(str(raw_value))
                    if token:
                        metadata_hint_scores[f"{prefix}:{token}"] += score
                        if prefix == "brand" and self._query_mentions(token, query_normalized, query_tokens):
                            brand_scores[token] += score
                        elif prefix == "category" and self._query_mentions(token, query_normalized, query_tokens):
                            category_scores[token] += score
                        elif prefix == "product_model" and self._query_mentions(token, query_normalized, query_tokens):
                            model_scores[token] += score

        domain = domain_scores.most_common(1)[0][0]

        # Include hints whose total weighted score is ≥ 50 % of the top score
        # across any single hint — prevents very rare hints from leaking in.
        if hint_scores:
            max_hint_score = max(hint_scores.values())
            intent_hints = sorted(
                h for h, s in hint_scores.items() if s >= 0.50 * max_hint_score
            )
        else:
            intent_hints = []

        if metadata_hint_scores:
            max_metadata_score = max(metadata_hint_scores.values())
            metadata_hints = sorted(
                h
                for h, s in metadata_hint_scores.items()
                if s >= 0.50 * max_metadata_score
            )
            intent_hints = sorted(set(intent_hints + metadata_hints))

        intent_hints = sorted(
            set(
                intent_hints
                + self._top_query_matched_hints("brand", brand_scores)
                + self._top_query_matched_hints("category", category_scores)
                + self._top_query_matched_hints("product_model", model_scores)
                + self._top_query_matched_hints("feature", feature_scores)
            )
        )

        return domain, intent_hints

    @staticmethod
    def _normalize_entity_token(value: str) -> str:
        """Normalize entity text so metadata hints are SQL-generator friendly."""
        lowered = value.strip().lower()
        normalized = re.sub(r"[^a-z0-9]+", "_", lowered)
        return normalized.strip("_")

    @staticmethod
    def _is_structured_hint(hint: str) -> bool:
        """Allow only column-scoped hint tokens, e.g. `brand:acer`."""
        if ":" not in hint:
            return False

        prefix, value = hint.split(":", 1)
        allowed_prefixes = {
            "brand",
            "category",
            "product_model",
            "product_name",
            "item_name",
            "product_id",
            "item_id",
            "feature",
            "db",
            "table",
            "column",
            "value",
        }
        return prefix in allowed_prefixes and bool(value.strip())

    @staticmethod
    def _query_mentions(token: str, query_normalized: str, query_tokens: set[str]) -> bool:
        if not token:
            return False
        if token in query_normalized:
            return True
        parts = [part for part in token.split("_") if part]
        if not parts:
            return False
        return all(part in query_tokens for part in parts)

    @staticmethod
    def _looks_like_feature_hint(hint: str) -> bool:
        """Conservatively allow simple descriptor hints as `feature:*` candidates."""
        if ":" in hint:
            return False
        if not re.fullmatch(r"[a-z0-9][a-z0-9_\-]{2,30}", hint):
            return False
        stop_words = {
            "shopping",
            "products",
            "price",
            "price_lookup",
            "query",
            "item",
        }
        return hint not in stop_words

    @staticmethod
    def _top_query_matched_hints(prefix: str, scores: defaultdict[str, float]) -> List[str]:
        if not scores:
            return []
        max_score = max(scores.values())
        return sorted(
            f"{prefix}:{token}"
            for token, score in scores.items()
            if score >= 0.70 * max_score
        )
