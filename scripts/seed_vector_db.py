#!/usr/bin/env python
"""
Seed the Qdrant collection with intent examples.

Run once after `docker compose up -d` and before the first query:

    python scripts/seed_vector_db.py

The script is idempotent: it recreates the collection on each run so that
the seed data always reflects the current SEED_EXAMPLES list.
"""

import sys
import os
from decimal import Decimal
from typing import Any, Dict, List

# Allow running from the repo root without installing the package.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import psycopg
from qdrant_client import QdrantClient
from qdrant_client.http.models import (
    Distance,
    VectorParams,
    PointStruct,
)

from src.blocks.intent_resolver.seed_data import SEED_EXAMPLES, SeedExample
from src.blocks.intent_resolver.embedder import embed_batch, embedding_dim
from src.config.settings import settings


def _normalize_hint_value(value: Any) -> str:
    lowered = str(value).strip().lower()
    normalized = "".join(ch if ch.isalnum() else "_" for ch in lowered)
    while "__" in normalized:
        normalized = normalized.replace("__", "_")
    return normalized.strip("_")


def _fetch_products_from_postgres() -> List[Dict[str, Any]]:
    dsn = (
        f"host={settings.postgres_host} "
        f"port={settings.postgres_port} "
        f"dbname={settings.postgres_db} "
        f"user={settings.postgres_user} "
        f"password={settings.postgres_password}"
    )

    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    id,
                    COALESCE(name, model) AS name,
                    model,
                    COALESCE(description, '') AS description,
                    price,
                    score,
                    COALESCE(brand, '') AS brand,
                    COALESCE(category, '') AS category
                FROM products
                ORDER BY id ASC
                """
            )
            rows = cur.fetchall()

    return [
        {
            "id": row[0],
            "name": row[1],
            "model": row[2],
            "description": row[3],
            "price": row[4],
            "score": row[5],
            "brand": row[6],
            "category": row[7],
        }
        for row in rows
    ]


def _as_text_number(value: Any) -> str:
    if isinstance(value, Decimal):
        return format(value, "f")
    return str(value)


def _build_product_seed_examples(products: List[Dict[str, Any]]) -> List[SeedExample]:
    examples: List[SeedExample] = []

    for product in products:
        category = (product.get("category") or "").strip().lower()
        domain = category if category else "shopping"

        hint_bucket = ["shopping", "products", "price_lookup"]
        if category:
            hint_bucket.append(category)
        if product.get("brand"):
            hint_bucket.append("brand")

        brand_token = _normalize_hint_value(product.get("brand") or "")
        model_token = _normalize_hint_value(product.get("model") or "")
        item_name_token = _normalize_hint_value(product.get("name") or "")
        category_token = _normalize_hint_value(product.get("category") or "")

        if brand_token:
            hint_bucket.append(f"brand:{brand_token}")
        if model_token:
            hint_bucket.append(f"product_model:{model_token}")
        if item_name_token:
            hint_bucket.append(f"item_name:{item_name_token}")
            hint_bucket.append(f"product_name:{item_name_token}")
        if category_token:
            hint_bucket.append(f"category:{category_token}")

        price_text = _as_text_number(product["price"])
        score_text = _as_text_number(product["score"])
        description = (product.get("description") or "").strip()

        embedding_text = " ".join(
            part
            for part in [
                str(product["name"]),
                str(product["model"]),
                str(product.get("brand") or ""),
                str(product.get("category") or ""),
                description,
                f"price {price_text}",
                f"score {score_text}",
            ]
            if part
        )

        examples.append(
            {
                "domain": domain,
                "intent_hints": sorted(set(hint_bucket)),
                "embedding_text": embedding_text,
                "item_id": str(product["id"]),
                "item_name": str(product["name"]),
                "brand_name": str(product.get("brand") or ""),
                "product_id": product["id"],
                "product_name": str(product["name"]),
                "product_model": str(product["model"]),
                "product_description": description,
                "product_price": price_text,
                "product_score": score_text,
                "category": str(product.get("category") or ""),
            }
        )

    return examples


def _vector_seed_examples() -> List[SeedExample]:
    products = _fetch_products_from_postgres()
    product_examples = _build_product_seed_examples(products)
    if product_examples:
        return product_examples
    return SEED_EXAMPLES


def _build_embedding_text(example: SeedExample) -> str:
    """
    Build embedding text for a seed record.

    Priority:
      1) explicit `embedding_text` (web-scraped mode)
      2) legacy `query`
      3) synthesized text from product/domain metadata
    """
    explicit = example.get("embedding_text")
    if explicit:
        return explicit

    legacy_query = example.get("query")
    if legacy_query:
        return legacy_query

    parts = [
        example.get("item_name", ""),
        example.get("brand_name", ""),
        example.get("domain", ""),
        " ".join(example.get("intent_hints", [])),
    ]
    synthesized = " ".join(p for p in parts if p).strip()
    if synthesized:
        return synthesized

    raise ValueError(
        "Each seed example must include at least one of: "
        "embedding_text, query, or metadata fields (item_name/brand_name/domain/intent_hints)."
    )


def seed() -> None:
    client = QdrantClient(host=settings.qdrant_host, port=settings.qdrant_port)
    dim = embedding_dim(settings.embedding_model)
    collection = settings.qdrant_collection
    examples = _vector_seed_examples()

    # Recreate collection for idempotent seeding
    existing = [c.name for c in client.get_collections().collections]
    if collection in existing:
        client.delete_collection(collection)
        print(f"Dropped existing collection '{collection}'.")

    client.create_collection(
        collection_name=collection,
        vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
    )
    print(f"Created collection '{collection}' (dim={dim}, metric=cosine).")

    embedding_texts = [_build_embedding_text(ex) for ex in examples]
    vectors = embed_batch(embedding_texts, settings.embedding_model)

    points = []
    for i, example in enumerate(examples):
        payload = {
            "domain": example.get("domain", "general"),
            "intent_hints": example.get("intent_hints", []),
            "embedding_text": embedding_texts[i],
        }

        if example.get("query"):
            payload["query"] = example["query"]

        for field in ("item_id", "item_name", "brand_name"):
            value = example.get(field)
            if value:
                payload[field] = value

        for field in (
            "product_id",
            "product_name",
            "product_model",
            "product_description",
            "product_price",
            "product_score",
            "category",
        ):
            value = example.get(field)
            if value not in (None, ""):
                payload[field] = value

        points.append(
            PointStruct(
                id=i,
                vector=vectors[i],
                payload=payload,
            )
        )

    client.upsert(collection_name=collection, points=points)
    print(f"Inserted {len(points)} seed examples into '{collection}'.")


if __name__ == "__main__":
    seed()
