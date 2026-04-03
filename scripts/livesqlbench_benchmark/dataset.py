from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Dict, List, Optional


def default_dataset_source() -> str:
    return "birdsql/bird23-train-filtered"


def default_dataset_path(script_path: Path) -> Path:
    repo_root = script_path.resolve().parents[1]
    return repo_root / "data" / "livesqlbench-base-lite-sqlite" / "livesqlbench_data_sqlite2_filled.jsonl"


def load_dataset_records(
    dataset_source: str,
    *,
    split: str,
    category: Optional[str],
    database: Optional[str],
    difficulty: Optional[str],
    high_level: Optional[bool],
) -> List[Dict[str, Any]]:
    # Keep backward compatibility with local JSONL while defaulting to HF datasets.
    dataset_path = Path(dataset_source).expanduser()
    if dataset_path.exists():
        return _load_jsonl_records(
            dataset_path,
            category=category,
            database=database,
            difficulty=difficulty,
            high_level=high_level,
        )

    try:
        from datasets import load_dataset as hf_load_dataset
    except Exception as exc:  # pragma: no cover - import error path
        raise RuntimeError("datasets package is required for Hugging Face dataset loading") from exc

    hf_ds = hf_load_dataset(dataset_source, split=split)
    records: List[Dict[str, Any]] = []
    for idx, raw_row in enumerate(hf_ds):
        if not isinstance(raw_row, Mapping):
            continue
        row = raw_row
        selected_database = row.get("db_id")
        if category and category != "Query":
            continue
        if database and selected_database != database:
            continue
        if difficulty:
            continue
        if high_level is not None:
            continue

        records.append(
            {
                "instance_id": row.get("instance_id") or f"{selected_database}_{idx + 1}",
                "selected_database": selected_database,
                "query": row.get("question", ""),
                "evidence": row.get("evidence", ""),
                "category": "Query",
                "difficulty_tier": None,
                "high_level": False,
                "sol_sql": [row.get("SQL", "")],
                "preprocess_sql": [],
            }
        )

    return records


def _load_jsonl_records(
    dataset_path: Path,
    *,
    category: Optional[str],
    database: Optional[str],
    difficulty: Optional[str],
    high_level: Optional[bool],
) -> List[Dict[str, Any]]:
    def _infer_db_id(row: Dict[str, Any]) -> Optional[str]:
        selected_database = row.get("selected_database")
        if selected_database:
            return str(selected_database)
        instance_id = str(row.get("instance_id") or "")
        if "_" in instance_id:
            return instance_id.split("_", 1)[0]
        return None

    records: List[Dict[str, Any]] = []
    with dataset_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)

            selected_database = _infer_db_id(row)
            row_category = row.get("category")
            row_difficulty = row.get("difficulty_tier")
            row_high_level = row.get("high_level")

            # If a field is missing in the local dataset, do not filter it out.
            if category and row_category is not None and row_category != category:
                continue
            if database and selected_database != database:
                continue
            if difficulty and row_difficulty is not None and row_difficulty != difficulty:
                continue
            if high_level is not None and row_high_level is not None and bool(row_high_level) is not high_level:
                continue

            query_text = row.get("query") or row.get("question") or row.get("nl_query") or ""
            sol_sql = row.get("sol_sql")
            if sol_sql is None and row.get("SQL"):
                sol_sql = [row.get("SQL")]

            records.append(
                {
                    "instance_id": row.get("instance_id"),
                    "selected_database": selected_database,
                    "query": query_text,
                    "category": row_category if row_category is not None else "Query",
                    "difficulty_tier": row_difficulty,
                    "high_level": bool(row_high_level) if row_high_level is not None else False,
                    "sol_sql": sol_sql or [],
                    "preprocess_sql": row.get("preprocess_sql", []),
                }
            )

    return records
