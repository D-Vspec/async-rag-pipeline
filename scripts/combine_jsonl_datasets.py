#!/usr/bin/env python
"""Combine two JSONL files into one dataset file.

Usage:
    python scripts/combine_jsonl_datasets.py
    python scripts/combine_jsonl_datasets.py \
        --input-a data/livesqlbench-base-lite-sqlite/livesqlbench_data_sqlite.jsonl \
        --input-b data/livesqlbench-base-lite-sqlite/livesqlbench_data_sqlite2.jsonl \
        --output data/livesqlbench-base-lite-sqlite/livesqlbench_data_sqlite_combined.jsonl

Optional de-duplication by `instance_id`:
    python scripts/combine_jsonl_datasets.py --dedupe-by-instance-id
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def _read_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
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


def _dedupe_by_instance_id(rows: list[dict]) -> list[dict]:
    seen: set[str] = set()
    out: list[dict] = []
    for row in rows:
        instance_id = row.get("instance_id")
        if isinstance(instance_id, str) and instance_id:
            if instance_id in seen:
                continue
            seen.add(instance_id)
        out.append(row)
    return out


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    default_data_dir = project_root / "data" / "livesqlbench-base-lite-sqlite"

    parser = argparse.ArgumentParser(description="Combine two JSONL files into one dataset file.")
    parser.add_argument(
        "--input-a",
        type=Path,
        default=default_data_dir / "livesqlbench_data_sqlite.jsonl",
        help="First input JSONL file",
    )
    parser.add_argument(
        "--input-b",
        type=Path,
        default=default_data_dir / "livesqlbench_data_sqlite2.jsonl",
        help="Second input JSONL file",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=default_data_dir / "livesqlbench_data_sqlite_combined.jsonl",
        help="Output combined JSONL file",
    )
    parser.add_argument(
        "--dedupe-by-instance-id",
        action="store_true",
        help="Drop duplicate rows that share the same instance_id (first one kept)",
    )
    args = parser.parse_args()

    input_a = args.input_a.resolve()
    input_b = args.input_b.resolve()
    output = args.output.resolve()

    if not input_a.exists():
        raise FileNotFoundError(f"Input file not found: {input_a}")
    if not input_b.exists():
        raise FileNotFoundError(f"Input file not found: {input_b}")

    rows_a = _read_jsonl(input_a)
    rows_b = _read_jsonl(input_b)
    combined = rows_a + rows_b

    before = len(combined)
    if args.dedupe_by_instance_id:
        combined = _dedupe_by_instance_id(combined)

    _write_jsonl(output, combined)

    print(f"Input A rows: {len(rows_a)}")
    print(f"Input B rows: {len(rows_b)}")
    print(f"Combined rows: {before}")
    if args.dedupe_by_instance_id:
        print(f"After dedupe rows: {len(combined)}")
    print(f"Wrote: {output}")


if __name__ == "__main__":
    main()
