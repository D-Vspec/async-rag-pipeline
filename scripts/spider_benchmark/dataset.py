from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Dict, List, Optional


def default_dataset_path(script_path: Path) -> Path:
    repo_root = script_path.resolve().parents[1]
    return repo_root / "data" / "spider" / "dev.json"


def load_dataset_records(
    dataset_source: str,
    *,
    split: str,
    database: Optional[str],
) -> List[Dict[str, Any]]:
    dataset_path = Path(dataset_source).expanduser()
    if dataset_path.exists():
        return _load_local_records(dataset_path, database=database)

    try:
        from datasets import load_dataset as hf_load_dataset
    except Exception as exc:  # pragma: no cover - import error path
        raise RuntimeError("datasets package is required for Hugging Face dataset loading") from exc

    hf_ds = hf_load_dataset(dataset_source, split=split)
    records: List[Dict[str, Any]] = []
    for idx, raw_row in enumerate(hf_ds):
        if not isinstance(raw_row, Mapping):
            continue

        db_id = str(raw_row.get("db_id") or "").strip()
        if database and db_id != database:
            continue

        question = str(raw_row.get("question") or "").strip()
        gold_sql = str(raw_row.get("query") or raw_row.get("SQL") or "").strip()
        records.append(
            {
                "instance_id": raw_row.get("instance_id") or f"{db_id}_{idx + 1}",
                "selected_database": db_id,
                "query": question,
                "category": "Query",
                "difficulty_tier": None,
                "high_level": False,
                "sol_sql": [gold_sql] if gold_sql else [],
                "preprocess_sql": [],
            }
        )

    return records


def _load_local_records(dataset_path: Path, *, database: Optional[str]) -> List[Dict[str, Any]]:
    payload = json.loads(dataset_path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError(f"Spider dataset must be a JSON array: {dataset_path}")

    records: List[Dict[str, Any]] = []
    for idx, row in enumerate(payload):
        if not isinstance(row, dict):
            continue

        db_id = str(row.get("db_id") or "").strip()
        if database and db_id != database:
            continue

        question = str(row.get("question") or "").strip()
        gold_sql = str(row.get("query") or "").strip()

        records.append(
            {
                "instance_id": f"{db_id}_{idx + 1}",
                "selected_database": db_id,
                "query": question,
                "category": "Query",
                "difficulty_tier": None,
                "high_level": False,
                "sol_sql": [gold_sql] if gold_sql else [],
                "preprocess_sql": [],
            }
        )

    return records
