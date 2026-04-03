from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional


def default_results_dir(script_path: Path) -> Path:
    repo_root = script_path.resolve().parents[1]
    return repo_root / "bird_results"


def write_json_atomic(output_path: Path, payload: Dict[str, Any]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = output_path.with_suffix(output_path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    tmp_path.replace(output_path)


def build_filters_payload(args: argparse.Namespace, high_level: Optional[bool]) -> Dict[str, Any]:
    return {
        "category": args.category,
        "database": args.database,
        "difficulty": args.difficulty,
        "high_level": high_level,
        "limit": args.limit,
        "shuffle": args.shuffle,
        "seed": args.seed,
        "refresh_vector_db": not args.no_refresh_vector_db,
    }


def build_output_payload(
    *,
    run_id: str,
    dataset_path: Path,
    filters: Dict[str, Any],
    summary: Dict[str, Any],
    breakdown: Dict[str, Any],
    results: List[Dict[str, Any]],
) -> Dict[str, Any]:
    return {
        "run_id": run_id,
        "benchmark_type": "sql_generation_only",
        "dataset": str(dataset_path),
        "filters": filters,
        "summary": summary,
        "breakdown": breakdown,
        "results": results,
    }
