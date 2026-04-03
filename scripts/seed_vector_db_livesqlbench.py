#!/usr/bin/env python
"""
Seed the Qdrant intent collection from LiveSQLBench SQL-generation data.

This replaces shopping/product-oriented seed payloads with benchmark-native
examples so the resolver no longer injects unrelated brand/category/model
constraints for LiveSQLBench prompts.

Usage:
    python scripts/seed_vector_db_livesqlbench.py
    python scripts/seed_vector_db_livesqlbench.py --database alien --limit 200
    python scripts/seed_vector_db_livesqlbench.py --category Query --high-level true
"""

from __future__ import annotations

import argparse
import os
import random
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, PointStruct, VectorParams

# Allow running from repo root without package installation.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from scripts.livesqlbench_benchmark.dataset import default_dataset_path, load_dataset_records
from src.blocks.intent_resolver.embedder import embed_batch, embedding_dim
from src.config.settings import settings


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed Qdrant from LiveSQLBench JSONL rows.")
    parser.add_argument(
        "--dataset",
        default=str(default_dataset_path(Path(__file__))),
        help="Path to livesqlbench JSONL dataset (default: data/livesqlbench-base-lite-sqlite/livesqlbench_data_sqlite2_filled.jsonl)",
    )
    parser.add_argument(
        "--split",
        default="train",
        help="Dataset split when using a Hugging Face dataset source",
    )
    parser.add_argument(
        "--category",
        choices=["Query", "Management"],
        default=None,
        help="Optional category filter",
    )
    parser.add_argument("--database", default=None, help="Optional selected_database filter (e.g. alien)")
    parser.add_argument(
        "--difficulty",
        choices=["Simple", "Moderate", "Challenging"],
        default=None,
        help="Optional difficulty_tier filter",
    )
    parser.add_argument(
        "--high-level",
        choices=["true", "false"],
        default=None,
        help="Optional high_level filter",
    )
    parser.add_argument("--limit", type=int, default=None, help="Max number of rows to seed")
    parser.add_argument("--shuffle", action="store_true", help="Shuffle rows before applying --limit")
    parser.add_argument("--seed", type=int, default=42, help="Random seed used with --shuffle")
    parser.add_argument(
        "--collection",
        default=settings.qdrant_collection,
        help=f"Qdrant collection name (default: {settings.qdrant_collection})",
    )
    parser.add_argument(
        "--append",
        action="store_true",
        help="Append to existing collection instead of recreating it",
    )
    return parser.parse_args()


def _to_high_level(value: Optional[str]) -> Optional[bool]:
    if value == "true":
        return True
    if value == "false":
        return False
    return None


def _embedding_text(row: Dict[str, Any]) -> str:
    query = str(row.get("query") or "").strip()
    db = str(row.get("selected_database") or "unknown_db").strip()
    category = str(row.get("category") or "Query").strip()
    difficulty = str(row.get("difficulty_tier") or "unknown").strip()
    high_level = bool(row.get("high_level"))
    return (
        f"database {db} category {category} difficulty {difficulty} "
        f"high_level {str(high_level).lower()} question {query}"
    )


def _sql_list(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        stripped = value.strip()
        return [stripped] if stripped else []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return []


def _derive_intent_hints(row: Dict[str, Any]) -> List[str]:
    sql_text = "\n".join(_sql_list(row.get("sol_sql"))).lower()
    if not sql_text:
        return []

    hints: set[str] = set()
    op_patterns = {
        "feature:count": r"\bcount\s*\(",
        "feature:sum": r"\bsum\s*\(",
        "feature:avg": r"\bavg\s*\(",
        "feature:min": r"\bmin\s*\(",
        "feature:max": r"\bmax\s*\(",
        "feature:distinct": r"\bdistinct\b",
        "feature:group_by": r"\bgroup\s+by\b",
        "feature:order_by": r"\border\s+by\b",
        "feature:limit": r"\blimit\b",
        "feature:join": r"\bjoin\b",
        "feature:where": r"\bwhere\b",
        "feature:between": r"\bbetween\b",
        "feature:in": r"\bin\s*\(",
        "feature:or": r"\bor\b",
    }

    for hint, pattern in op_patterns.items():
        if re.search(pattern, sql_text):
            hints.add(hint)

    return sorted(hints)


def _build_payload(row: Dict[str, Any]) -> Dict[str, Any]:
    db = str(row.get("selected_database") or "general").strip()
    category = str(row.get("category") or "Query").strip()
    difficulty = row.get("difficulty_tier")
    return {
        # Keep resolver output domain tied to benchmark DB instead of shopping domains.
        "domain": db,
        # Provide SQL-shape hints derived from benchmark gold SQL.
        "intent_hints": _derive_intent_hints(row),
        "embedding_text": _embedding_text(row),
        "query": str(row.get("query") or ""),
        "instance_id": str(row.get("instance_id") or ""),
        "selected_database": db,
        "task_category": category,
        "difficulty_tier": difficulty,
        "high_level": bool(row.get("high_level")),
    }


def main() -> None:
    args = _parse_args()
    high_level = _to_high_level(args.high_level)

    records = load_dataset_records(
        args.dataset,
        split=args.split,
        category=args.category,
        database=args.database,
        difficulty=args.difficulty,
        high_level=high_level,
    )

    if not records:
        print("No records matched filters. Nothing to seed.")
        sys.exit(1)

    if args.shuffle:
        rng = random.Random(args.seed)
        rng.shuffle(records)

    if args.limit is not None:
        records = records[: max(args.limit, 0)]

    if not records:
        print("No records left after applying --limit.")
        sys.exit(1)

    collection = args.collection
    client = QdrantClient(host=settings.qdrant_host, port=settings.qdrant_port)
    dim = embedding_dim(settings.embedding_model)

    existing = {c.name for c in client.get_collections().collections}
    if collection in existing and not args.append:
        client.delete_collection(collection)
        print(f"Dropped existing collection '{collection}'.")

    if collection not in existing or not args.append:
        client.create_collection(
            collection_name=collection,
            vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
        )
        print(f"Created collection '{collection}' (dim={dim}, metric=cosine).")

    payloads = [_build_payload(row) for row in records]
    vectors = embed_batch([p["embedding_text"] for p in payloads], settings.embedding_model)

    points: List[PointStruct] = []
    for i, payload in enumerate(payloads):
        points.append(PointStruct(id=i, vector=vectors[i], payload=payload))

    client.upsert(collection_name=collection, points=points)

    db_counts: Dict[str, int] = {}
    for payload in payloads:
        db = str(payload.get("selected_database") or "unknown")
        db_counts[db] = db_counts.get(db, 0) + 1

    print(f"Inserted {len(points)} LiveSQLBench examples into '{collection}'.")
    print("By database:")
    for db_name, count in sorted(db_counts.items()):
        print(f"  - {db_name}: {count}")


if __name__ == "__main__":
    main()
