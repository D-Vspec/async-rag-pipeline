#!/usr/bin/env python
"""
SQL-generation benchmark for LiveSQLBench-Base-Lite-SQLite.

This benchmark is intentionally SQL-only:
- resolves intent from vector DB
- generates SQL
- does NOT execute SQL

It reads queries directly from local data by default:
    data/livesqlbench-base-lite-sqlite/livesqlbench_data_sqlite2_filled.jsonl

You can still pass a Hugging Face dataset with --dataset explicitly.

Usage examples:
        python scripts/benchmark_livesqlbench.py
        python scripts/benchmark_livesqlbench.py --category Query
        python scripts/benchmark_livesqlbench.py --database alien --limit 20
        python scripts/benchmark_livesqlbench.py --no-refresh-vector-db
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# Allow running from repo root without package installation.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from scripts.livesqlbench_benchmark.dataset import (
    default_dataset_path,
    load_dataset_records,
)
from scripts.livesqlbench_benchmark.generation import run_sql_generation
from scripts.livesqlbench_benchmark.metrics import build_breakdown, build_summary
from scripts.livesqlbench_benchmark.output import (
    build_filters_payload,
    build_output_payload,
    default_results_dir,
    write_json_atomic,
)
from scripts.livesqlbench_benchmark.semantics import evaluate_semantics
from scripts.livesqlbench_benchmark.sql_eval import (
    as_sql_list,
    compute_ex_and_ves,
    sqlite_db_path,
    validate_sql_against_sqlite,
)


def _load_livesqlbench_schema_context(dataset_root: Path, selected_database: str) -> str:
    schema_path = dataset_root / selected_database / f"{selected_database}_schema.txt"
    if not schema_path.exists():
        raise FileNotFoundError(f"Schema file not found: {schema_path}")
    schema_text = schema_path.read_text(encoding="utf-8")
    max_chars = 22000
    if len(schema_text) > max_chars:
        return schema_text[:max_chars] + "\n...\n"
    return schema_text


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark SQL generation using SQL benchmark datasets.")

    parser.add_argument(
        "--dataset",
        default=str(default_dataset_path(Path(__file__))),
        help="Path to local livesqlbench_data_sqlite2_filled.jsonl (or Hugging Face dataset name)",
    )
    parser.add_argument("--split", default="train", help="Dataset split to load when using Hugging Face datasets")
    parser.add_argument(
        "--results-dir",
        default=str(default_results_dir(Path(__file__))),
        help="Directory where per-run CSV/JSON outputs are written (default: bird_results)",
    )
    parser.add_argument(
        "--category",
        choices=["Query", "Management"],
        default="Query",
        help="Filter by task category (default: Query)",
    )
    parser.add_argument("--database", default=None, help="Filter by selected_database (e.g. alien)")
    parser.add_argument(
        "--difficulty",
        choices=["Simple", "Moderate", "Challenging"],
        default=None,
        help="Filter by difficulty_tier",
    )
    parser.add_argument(
        "--high-level",
        choices=["true", "false"],
        default=None,
        help="Filter by high_level field",
    )

    parser.add_argument("--limit", type=int, default=None, help="Limit number of records")
    parser.add_argument("--shuffle", action="store_true", help="Shuffle records before running")
    parser.add_argument("--seed", type=int, default=42, help="Random seed used with --shuffle")
    parser.add_argument(
        "--no-refresh-vector-db",
        action="store_true",
        help="Skip vector DB refresh before benchmark",
    )
    args = parser.parse_args()

    high_level: Optional[bool] = None
    if args.high_level == "true":
        high_level = True
    elif args.high_level == "false":
        high_level = False

    dataset_ref = args.dataset
    dataset_root = default_dataset_path(Path(__file__)).parent
    results_dir = Path(args.results_dir).resolve()
    results_dir.mkdir(parents=True, exist_ok=True)

    if not args.no_refresh_vector_db:
        print("Refreshing vector DB...")
        try:
            from scripts.seed_vector_db_livesqlbench import main as refresh_vector_db_main  # type: ignore

            original_argv = sys.argv[:]
            try:
                # Reuse the same dataset and filters so retrieval context is benchmark-aligned.
                seed_argv = [
                    "seed_vector_db_livesqlbench.py",
                    "--dataset",
                    str(dataset_ref),
                ]
                if args.category:
                    seed_argv += ["--category", args.category]
                if args.database:
                    seed_argv += ["--database", args.database]
                if args.difficulty:
                    seed_argv += ["--difficulty", args.difficulty]
                if args.high_level:
                    seed_argv += ["--high-level", args.high_level]

                sys.argv = seed_argv
                refresh_vector_db_main()
            finally:
                sys.argv = original_argv
        except Exception as exc:
            print(f"Vector DB refresh failed: {exc}")
            sys.exit(1)
        print("Vector DB refresh complete.\n")

    try:
        records = load_dataset_records(
            dataset_ref,
            split=args.split,
            category=args.category,
            database=args.database,
            difficulty=args.difficulty,
            high_level=high_level,
        )
    except Exception as exc:
        print(f"Cannot load dataset: {exc}")
        sys.exit(1)

    if not records:
        print("No records matched the selected filters.")
        sys.exit(1)

    if args.shuffle:
        rng = random.Random(args.seed)
        rng.shuffle(records)

    if args.limit is not None:
        records = records[: max(args.limit, 0)]

    if not records:
        print("No records left to run after applying --limit.")
        sys.exit(1)

    total = len(records)

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    run_base = f"livesqlbench_sqlgen_{run_id}"
    json_path = results_dir / f"{run_base}.json"
    csv_path = results_dir / f"{run_base}.csv"
    filters_payload = build_filters_payload(args, high_level)

    csv_fields = [
        "instance_id",
        "selected_database",
        "category",
        "difficulty_tier",
        "high_level",
        "query",
        "status",
        "sql_valid",
        "sql_validation_error",
        "semantic_correct",
        "semantic_note",
        "gold_sql_available",
        "pred_exec_ok",
        "gold_exec_ok",
        "pred_exec_ms",
        "gold_exec_ms",
        "execution_accuracy",
        "ves_score",
        "generated_sql_result",
        "expected_sql_result",
        "ex_error",
        "domain",
        "intent_hints",
        "generated_sql",
        "intent_resolve_ms",
        "sql_gen_ms",
        "total_ms",
        "error",
    ]

    with csv_path.open("w", encoding="utf-8", newline="") as csv_f:
        writer = csv.DictWriter(csv_f, fieldnames=csv_fields)
        writer.writeheader()
        csv_f.flush()

    initial_output = build_output_payload(
        run_id=run_id,
        dataset_path=Path(dataset_ref),
        filters=filters_payload,
        summary={
            "total_planned": total,
            "total_completed": 0,
            "successful": 0,
            "failed": 0,
            "success_rate": 0.0,
            "total_bench_ms": 0.0,
        },
        breakdown={
            "by_database": {},
            "by_category": {},
            "by_difficulty": {},
        },
        results=[],
    )
    write_json_atomic(json_path, initial_output)

    print(
        f"Running {total} LiveSQLBench SQL-generation tasks "
        f"(category={args.category}, database={args.database or 'ALL'}, "
        f"difficulty={args.difficulty or 'ALL'}, high_level={args.high_level or 'ALL'}) ...\n"
    )
    print(f"Streaming results to: {json_path} and {csv_path}\n")

    try:
        from src.blocks.intent_resolver.resolver import IntentResolver
        from src.blocks.openai_dispatch import OpenAISQLGenerator
    except Exception as exc:
        print(f"Cannot import benchmark runtime dependencies: {exc}")
        print("Install required packages (e.g., python-dotenv, qdrant-client, sentence-transformers, openai).")
        sys.exit(1)

    resolver = IntentResolver()
    sql_generator = OpenAISQLGenerator()
    schema_cache: Dict[str, str] = {}

    results: List[Dict[str, Any]] = []
    bench_start = time.perf_counter()

    interrupted = False
    try:
        with csv_path.open("a", encoding="utf-8", newline="") as csv_f:
            writer = csv.DictWriter(csv_f, fieldnames=csv_fields)

            for i, row in enumerate(records, 1):
                selected_database = row.get("selected_database") or ""
                if selected_database not in schema_cache:
                    schema_cache[selected_database] = _load_livesqlbench_schema_context(
                        dataset_root,
                        selected_database,
                    )

                result = run_sql_generation(
                    resolver=resolver,
                    sql_generator=sql_generator,
                    query=row["query"],
                    schema_context=schema_cache[selected_database],
                    sql_dialect="sqlite",
                    response_shape="task_answer",
                    enforce_vector_constraints=False,
                    task_category=row.get("category") or args.category,
                    selected_database=selected_database,
                    allow_non_select=(row.get("category") or args.category) == "Management",
                )

                generated_sql_dict: Dict[str, str] = result.get("generated_sql") or {}
                sql_texts = list(generated_sql_dict.values())
                has_sqlite_template = bool(selected_database) and sqlite_db_path(dataset_root, selected_database).exists()

                sql_valid = True
                validation_errors: List[str] = []
                if has_sqlite_template:
                    for sql_text in sql_texts:
                        is_valid, err = validate_sql_against_sqlite(
                            sql_text,
                            selected_database,
                            dataset_root,
                        )
                        if not is_valid:
                            sql_valid = False
                            if err:
                                validation_errors.append(err)
                else:
                    sql_valid = True

                semantic_correct, semantic_note = evaluate_semantics(
                    row.get("query") or "",
                    row.get("category") or "",
                    sql_texts,
                    sql_valid,
                )

                predicted_sql = sql_texts
                gold_sql = as_sql_list(row.get("sol_sql", []))
                preprocess_sql = as_sql_list(row.get("preprocess_sql", []))
                ex_ves = compute_ex_and_ves(
                    selected_database=row.get("selected_database") or "",
                    dataset_root=dataset_root,
                    preprocess_sql=preprocess_sql,
                    predicted_sql=predicted_sql,
                    gold_sql=gold_sql,
                )

                result["sql_valid"] = sql_valid if result["status"] == 200 else False
                result["sql_validation_error"] = "; ".join(validation_errors) if validation_errors else None
                result["semantic_correct"] = semantic_correct if result["status"] == 200 else False
                result["semantic_note"] = semantic_note
                result.update(ex_ves)

                merged = {**row, **result}
                results.append(merged)

                csv_row = dict(merged)
                csv_row["intent_hints"] = json.dumps(csv_row.get("intent_hints", []), ensure_ascii=False)
                csv_row["generated_sql"] = json.dumps(csv_row.get("generated_sql", {}), ensure_ascii=False)
                csv_row["generated_sql_result"] = json.dumps(csv_row.get("generated_sql_result"), ensure_ascii=False)
                csv_row["expected_sql_result"] = json.dumps(csv_row.get("expected_sql_result"), ensure_ascii=False)
                writer.writerow({k: csv_row.get(k) for k in csv_fields})
                csv_f.flush()

                bench_elapsed = (time.perf_counter() - bench_start) * 1000
                running_summary = build_summary(results, total, bench_elapsed)
                running_breakdown = build_breakdown(results)
                running_output = build_output_payload(
                    run_id=run_id,
                    dataset_path=Path(dataset_ref),
                    filters=filters_payload,
                    summary=running_summary,
                    breakdown=running_breakdown,
                    results=results,
                )
                write_json_atomic(json_path, running_output)

                status = "OK" if merged["status"] == 200 else f"ERR {merged['status']}"
                print(
                    f"  [{i:3d}/{total}] {status}  {merged['total_ms']:8.1f}ms  "
                    f"{merged['instance_id']}  {merged['selected_database']}"
                )
    except KeyboardInterrupt:
        interrupted = True
        print("\nBenchmark interrupted by user. Partial results were saved.")
    bench_elapsed = (time.perf_counter() - bench_start) * 1000
    summary = build_summary(results, total, bench_elapsed)
    breakdown = build_breakdown(results)

    output = build_output_payload(
        run_id=run_id,
        dataset_path=Path(dataset_ref),
        filters=filters_payload,
        summary=summary,
        breakdown=breakdown,
        results=results,
    )
    write_json_atomic(json_path, output)

    print(f"\n{'=' * 60}")
    print("  LiveSQLBench SQL Generation Benchmark")
    print(
        f"  Queries:     {summary['successful']}/{summary['total_completed']} succeeded, "
        f"{summary['failed']} failed"
    )
    print(f"  Success %:   {summary['success_rate']}%")
    print(f"  SQL valid %: {summary['sql_valid_rate']}%")
    print(f"  Semantic %:  {summary['semantic_correct_rate']}%")
    ex_rate = summary.get("execution_accuracy_rate")
    ves_mean = summary.get("ves_mean")
    print(f"  EX %:        {ex_rate if ex_rate is not None else 'N/A'}")
    print(f"  VES mean:    {ves_mean if ves_mean is not None else 'N/A'}")
    if ex_rate is None:
        gold_avail = int(summary.get("gold_sql_available_count") or 0)
        gold_missing = int(summary.get("gold_sql_missing_count") or 0)
        print(f"  EX rows:     {summary.get('ex_scored_count', 0)} scored / {gold_avail} with gold SQL")
        if gold_missing > 0:
            print(f"  EX note:     {gold_missing} rows missing gold SQL in dataset (sol_sql empty)")
    print(f"  Total time:  {summary['total_bench_ms']:.0f}ms")
    if "total_ms" in summary:
        t = summary["total_ms"]
        print(f"  Total (ms):  min={t['min']} mean={t['mean']} median={t['median']} p95={t['p95']} max={t['max']}")
    if "intent_resolve_ms" in summary:
        r = summary["intent_resolve_ms"]
        print(f"  Resolve(ms): min={r['min']} mean={r['mean']} median={r['median']} p95={r['p95']} max={r['max']}")
    if "sql_gen_ms" in summary:
        s = summary["sql_gen_ms"]
        print(f"  SQL Gen(ms): min={s['min']} mean={s['mean']} median={s['median']} p95={s['p95']} max={s['max']}")
    print(f"  CSV file:    {csv_path}")
    print(f"  JSON file:   {json_path}")
    if interrupted:
        print("  Run status:  interrupted")
    elif summary["total_completed"] < summary["total_planned"]:
        print("  Run status:  incomplete")
    else:
        print("  Run status:  complete")
    print(f"{'=' * 60}")

    if interrupted:
        sys.exit(130)


if __name__ == "__main__":
    main()
