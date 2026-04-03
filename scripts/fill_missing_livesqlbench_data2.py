#!/usr/bin/env python
"""Fill missing values in LiveSQLBench data2 using LiveSQLBench data.

By default this script uses:
  target (to fill):   data/livesqlbench-base-lite-sqlite/livesqlbench_data_sqlite2.jsonl
  source (fallback):  data/livesqlbench-base-lite-sqlite/livesqlbench_data_sqlite.jsonl

Rows are matched by `instance_id`. Only missing values in target are replaced.
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any


MISSING_SENTINELS = (None, "", [], {})


def _is_missing(value: Any) -> bool:
    return value in MISSING_SENTINELS


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for i, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON at {path}:{i}: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"Expected JSON object at {path}:{i}, got {type(obj).__name__}")
            rows.append(obj)
    return rows


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _fill_missing(target: Any, source: Any) -> tuple[Any, int]:
    """Return (merged_value, num_fields_filled)."""
    if _is_missing(target) and not _is_missing(source):
        return copy.deepcopy(source), 1

    if isinstance(target, dict) and isinstance(source, dict):
        merged = dict(target)
        fills = 0
        for key in source:
            if key in merged:
                merged[key], inc = _fill_missing(merged[key], source[key])
                fills += inc
            else:
                if not _is_missing(source[key]):
                    merged[key] = copy.deepcopy(source[key])
                    fills += 1
                else:
                    merged[key] = copy.deepcopy(source[key])
        return merged, fills

    return target, 0


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    default_data_dir = project_root / "data" / "livesqlbench-base-lite-sqlite"

    parser = argparse.ArgumentParser(
        description="Fill missing values in data2 JSONL from data JSONL, matched by instance_id."
    )
    parser.add_argument(
        "--target",
        type=Path,
        default=default_data_dir / "livesqlbench_data_sqlite2.jsonl",
        help="JSONL file to fill (default: data2)",
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=default_data_dir / "livesqlbench_data_sqlite.jsonl",
        help="Fallback JSONL file used to fill missing values (default: data)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=default_data_dir / "livesqlbench_data_sqlite2_filled.jsonl",
        help="Output file path",
    )
    parser.add_argument(
        "--in-place",
        action="store_true",
        help="Overwrite --target instead of writing to --output",
    )
    args = parser.parse_args()

    target_path = args.target.resolve()
    source_path = args.source.resolve()
    output_path = target_path if args.in_place else args.output.resolve()

    if not target_path.exists():
        raise FileNotFoundError(f"Target file not found: {target_path}")
    if not source_path.exists():
        raise FileNotFoundError(f"Source file not found: {source_path}")

    target_rows = _read_jsonl(target_path)
    source_rows = _read_jsonl(source_path)

    source_by_id: dict[str, dict[str, Any]] = {}
    for row in source_rows:
        instance_id = row.get("instance_id")
        if isinstance(instance_id, str) and instance_id:
            source_by_id[instance_id] = row

    filled_rows: list[dict[str, Any]] = []
    matched_rows = 0
    rows_changed = 0
    fields_filled = 0

    for row in target_rows:
        instance_id = row.get("instance_id")
        if isinstance(instance_id, str) and instance_id and instance_id in source_by_id:
            matched_rows += 1
            merged, inc = _fill_missing(row, source_by_id[instance_id])
            if inc > 0:
                rows_changed += 1
                fields_filled += inc
            filled_rows.append(merged)
        else:
            filled_rows.append(row)

    _write_jsonl(output_path, filled_rows)

    print(f"Target rows:       {len(target_rows)}")
    print(f"Source rows:       {len(source_rows)}")
    print(f"Matched rows:      {matched_rows}")
    print(f"Rows changed:      {rows_changed}")
    print(f"Fields filled:     {fields_filled}")
    print(f"Wrote:             {output_path}")


if __name__ == "__main__":
    main()
