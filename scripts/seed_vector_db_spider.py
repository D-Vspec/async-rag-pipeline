#!/usr/bin/env python
"""
Seed the Qdrant intent collection from Spider examples.

Usage:
    python scripts/seed_vector_db_spider.py
    python scripts/seed_vector_db_spider.py --database concert_singer --limit 200
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List

from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, PointStruct, VectorParams

# Allow running from repo root without package installation.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from scripts.spider_benchmark.dataset import default_dataset_path, load_dataset_records
from src.blocks.intent_resolver.embedder import embed_batch, embedding_dim
from src.config.settings import settings


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed Qdrant from Spider rows.")
    parser.add_argument(
        "--dataset",
        default=str(default_dataset_path(Path(__file__))),
        help="Path to Spider dev.json (default: data/spider/dev.json)",
    )
    parser.add_argument(
        "--split",
        default="validation",
        help="Dataset split when using a Hugging Face dataset source",
    )
    parser.add_argument("--database", default=None, help="Optional db_id filter (e.g. concert_singer)")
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


def _embedding_text(row: Dict[str, Any]) -> str:
    query = str(row.get("query") or "").strip()
    db = str(row.get("selected_database") or "unknown_db").strip()
    return f"database {db} question {query}"


def _normalize_hint_value(value: str) -> str:
    lowered = value.strip().lower()
    normalized = re.sub(r"[^a-z0-9]+", "_", lowered)
    return normalized.strip("_")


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
    hints: set[str] = set()
    db = _normalize_hint_value(str(row.get("selected_database") or ""))
    if db:
        hints.add(f"db:{db}")

    if not sql_text:
        return sorted(hints)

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


def _dataset_root(dataset: str) -> Path:
    dataset_path = Path(dataset).expanduser()
    if dataset_path.exists():
        return dataset_path.resolve().parent
    return default_dataset_path(Path(__file__)).resolve().parent


def _load_tables_catalog(dataset_root: Path) -> Dict[str, Dict[str, List[str]]]:
    tables_json_path = dataset_root / "tables.json"
    if not tables_json_path.exists():
        return {}

    raw = json.loads(tables_json_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        return {}

    catalog: Dict[str, Dict[str, List[str]]] = {}
    for entry in raw:
        if not isinstance(entry, dict):
            continue

        db_id = str(entry.get("db_id") or "").strip()
        if not db_id:
            continue

        table_names = [
            str(t).strip()
            for t in entry.get("table_names_original", [])
            if str(t).strip()
        ]

        columns: List[str] = []
        for column in entry.get("column_names_original", []):
            if not isinstance(column, list) or len(column) != 2:
                continue
            table_idx, col_name = column
            col_name_text = str(col_name).strip()
            if not col_name_text or col_name_text == "*":
                continue

            if isinstance(table_idx, int) and 0 <= table_idx < len(table_names):
                columns.append(f"{table_names[table_idx]}.{col_name_text}")
            else:
                columns.append(col_name_text)

        catalog[db_id] = {
            "tables": table_names,
            "columns": columns,
        }

    return catalog


def _quote_ident(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def _read_db_description_texts(db_dir: Path) -> List[str]:
    if not db_dir.exists():
        return []

    patterns = [
        "README*",
        "schema.sql",
        "link.txt",
        "q.txt",
        "*.md",
        "*.txt",
    ]
    texts: List[str] = []
    seen: set[Path] = set()

    for pattern in patterns:
        for file_path in db_dir.rglob(pattern):
            if file_path in seen or not file_path.is_file():
                continue
            seen.add(file_path)

            if file_path.suffix.lower() in {".sqlite", ".db", ".json", ".csv"}:
                continue

            try:
                if file_path.stat().st_size > 64_000:
                    continue
                text = file_path.read_text(encoding="utf-8", errors="ignore").strip()
            except Exception:
                continue

            if text:
                texts.append(text[:4_000])

    return texts


def _sample_db_text_values(db_path: Path) -> List[str]:
    if not db_path.exists():
        return []

    values: List[str] = []
    seen: set[str] = set()

    try:
        with sqlite3.connect(str(db_path)) as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type='table' AND name NOT LIKE 'sqlite_%'
                ORDER BY name
                LIMIT 30
                """
            )
            tables = [str(row[0]) for row in cur.fetchall()]

            for table in tables:
                cur.execute(f"PRAGMA table_info({_quote_ident(table)})")
                cols = cur.fetchall()
                text_cols = []
                for col in cols:
                    col_name = str(col[1])
                    col_type = str(col[2] or "").upper()
                    if not col_name:
                        continue
                    if col_type == "" or any(t in col_type for t in ("CHAR", "TEXT", "CLOB")):
                        text_cols.append(col_name)

                for col_name in text_cols[:4]:
                    query = (
                        f"SELECT DISTINCT {_quote_ident(col_name)} "
                        f"FROM {_quote_ident(table)} "
                        f"WHERE {_quote_ident(col_name)} IS NOT NULL "
                        f"AND TRIM(CAST({_quote_ident(col_name)} AS TEXT)) <> '' "
                        "LIMIT 4"
                    )
                    try:
                        cur.execute(query)
                        for row in cur.fetchall():
                            raw = str(row[0]).strip()
                            if not raw:
                                continue
                            normalized = _normalize_hint_value(raw)
                            if len(normalized) < 2 or len(normalized) > 40:
                                continue
                            if normalized in seen:
                                continue
                            seen.add(normalized)
                            values.append(normalized)
                            if len(values) >= 48:
                                return values
                    except Exception:
                        continue
    except Exception:
        return values

    return values


def _build_db_catalog_payload(
    db_id: str,
    dataset_root: Path,
    tables_catalog: Dict[str, Dict[str, List[str]]],
) -> Dict[str, Any]:
    db_token = _normalize_hint_value(db_id) or db_id
    schema = tables_catalog.get(db_id, {})
    table_names = [str(v) for v in schema.get("tables", []) if str(v).strip()]
    column_names = [str(v) for v in schema.get("columns", []) if str(v).strip()]

    db_dir = dataset_root / "database" / db_id
    db_path = db_dir / f"{db_id}.sqlite"

    description_texts = _read_db_description_texts(db_dir)
    sampled_values = _sample_db_text_values(db_path)

    intent_hints: List[str] = [f"db:{db_token}"]
    intent_hints.extend(
        f"table:{_normalize_hint_value(name)}"
        for name in table_names[:8]
        if _normalize_hint_value(name)
    )
    intent_hints.extend(
        f"column:{_normalize_hint_value(name)}"
        for name in column_names[:12]
        if _normalize_hint_value(name)
    )
    intent_hints.extend(f"value:{value}" for value in sampled_values[:12])
    intent_hints = sorted(set(intent_hints))

    embedding_parts = [
        f"spider database {db_id}",
        "tables: " + ", ".join(table_names[:30]) if table_names else "",
        "columns: " + ", ".join(column_names[:40]) if column_names else "",
        "sample values: " + ", ".join(sampled_values[:40]) if sampled_values else "",
    ]
    if description_texts:
        embedding_parts.append("descriptions: " + "\n".join(description_texts[:4]))

    embedding_text = "\n".join(part for part in embedding_parts if part).strip()

    return {
        "domain": db_id,
        "intent_hints": intent_hints,
        "embedding_text": embedding_text,
        "query": f"database catalog for {db_id}",
        "instance_id": f"catalog::{db_id}",
        "selected_database": db_id,
        "task_category": "DatabaseCatalog",
    }


def _build_payload(row: Dict[str, Any]) -> Dict[str, Any]:
    db = str(row.get("selected_database") or "general").strip()
    return {
        "domain": db,
        "intent_hints": _derive_intent_hints(row),
        "embedding_text": _embedding_text(row),
        "query": str(row.get("query") or ""),
        "instance_id": str(row.get("instance_id") or ""),
        "selected_database": db,
        "task_category": "Query",
    }


def main() -> None:
    args = _parse_args()
    dataset_root = _dataset_root(args.dataset)
    tables_catalog = _load_tables_catalog(dataset_root)

    records = load_dataset_records(
        args.dataset,
        split=args.split,
        database=args.database,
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

    selected_databases = sorted({str(r.get("selected_database") or "").strip() for r in records if str(r.get("selected_database") or "").strip()})
    catalog_payloads = [
        _build_db_catalog_payload(db_id, dataset_root, tables_catalog)
        for db_id in selected_databases
    ]
    payloads.extend(catalog_payloads)

    vectors = embed_batch([p["embedding_text"] for p in payloads], settings.embedding_model)

    points: List[PointStruct] = []
    for i, payload in enumerate(payloads):
        points.append(PointStruct(id=i, vector=vectors[i], payload=payload))

    client.upsert(collection_name=collection, points=points)

    db_counts: Dict[str, int] = {}
    for payload in payloads:
        db = str(payload.get("selected_database") or "unknown")
        db_counts[db] = db_counts.get(db, 0) + 1

    print(
        f"Inserted {len(points)} Spider examples into '{collection}' "
        f"({len(records)} query rows + {len(catalog_payloads)} database-catalog rows)."
    )
    print("By database:")
    for db_name, count in sorted(db_counts.items()):
        print(f"  - {db_name}: {count}")


if __name__ == "__main__":
    main()
