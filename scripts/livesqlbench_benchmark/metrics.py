from __future__ import annotations

import statistics
from typing import Any, Dict, List


def latency_stats(values: List[float]) -> Dict[str, float]:
    sorted_vals = sorted(values)
    n = len(sorted_vals)
    return {
        "min": round(min(sorted_vals), 2),
        "max": round(max(sorted_vals), 2),
        "mean": round(statistics.mean(sorted_vals), 2),
        "median": round(statistics.median(sorted_vals), 2),
        "stdev": round(statistics.stdev(sorted_vals), 2) if n > 1 else 0.0,
        "p95": round(sorted_vals[min(n - 1, int(n * 0.95))], 2),
        "p99": round(sorted_vals[min(n - 1, int(n * 0.99))], 2),
    }


def build_summary(results: List[Dict[str, Any]], total_planned: int, bench_elapsed_ms: float) -> Dict[str, Any]:
    ok_results = [r for r in results if r["status"] == 200]
    failed_results = [r for r in results if r["status"] != 200]
    valid_sql_results = [r for r in results if r.get("sql_valid") is True]
    semantic_ok_results = [r for r in results if r.get("semantic_correct") is True]
    ex_scored_results = [r for r in results if r.get("execution_accuracy") is not None]
    ex_ok_results = [r for r in ex_scored_results if r.get("execution_accuracy") is True]
    gold_sql_available_results = [r for r in results if r.get("gold_sql_available") is True]
    gold_sql_missing_results = [r for r in results if r.get("ex_error") == "gold_sql_missing"]
    ves_values: List[float] = []
    for row in ex_scored_results:
        ves_raw = row.get("ves_score")
        if ves_raw is not None:
            ves_values.append(float(ves_raw))

    summary: Dict[str, Any] = {
        "total_planned": total_planned,
        "total_completed": len(results),
        "successful": len(ok_results),
        "failed": len(failed_results),
        "success_rate": round((len(ok_results) / len(results)) * 100, 2) if results else 0.0,
        "sql_valid_count": len(valid_sql_results),
        "sql_valid_rate": round((len(valid_sql_results) / len(results)) * 100, 2) if results else 0.0,
        "semantic_correct_count": len(semantic_ok_results),
        "semantic_correct_rate": round((len(semantic_ok_results) / len(results)) * 100, 2) if results else 0.0,
        "gold_sql_available_count": len(gold_sql_available_results),
        "gold_sql_missing_count": len(gold_sql_missing_results),
        "ex_scored_count": len(ex_scored_results),
        "execution_accuracy_rate": round((len(ex_ok_results) / len(ex_scored_results)) * 100, 2)
        if ex_scored_results
        else None,
        "ves_mean": round(statistics.mean(ves_values), 4) if ves_values else None,
        "total_bench_ms": round(bench_elapsed_ms, 2),
    }

    total_times = [float(r["total_ms"]) for r in ok_results]
    resolve_times = [float(r["intent_resolve_ms"]) for r in ok_results if r["intent_resolve_ms"] is not None]
    sql_times = [float(r["sql_gen_ms"]) for r in ok_results if r["sql_gen_ms"] is not None]

    if total_times:
        summary["total_ms"] = latency_stats(total_times)
    if resolve_times:
        summary["intent_resolve_ms"] = latency_stats(resolve_times)
    if sql_times:
        summary["sql_gen_ms"] = latency_stats(sql_times)

    return summary


def build_breakdown(results: List[Dict[str, Any]]) -> Dict[str, Dict[str, Dict[str, int]]]:
    by_database: Dict[str, Dict[str, int]] = {}
    by_category: Dict[str, Dict[str, int]] = {}
    by_difficulty: Dict[str, Dict[str, int]] = {}

    for r in results:
        status_ok = r["status"] == 200

        db = str(r.get("selected_database") or "unknown")
        by_database.setdefault(db, {"total": 0, "ok": 0, "failed": 0})
        by_database[db]["total"] += 1
        by_database[db]["ok" if status_ok else "failed"] += 1

        cat = str(r.get("category") or "unknown")
        by_category.setdefault(cat, {"total": 0, "ok": 0, "failed": 0})
        by_category[cat]["total"] += 1
        by_category[cat]["ok" if status_ok else "failed"] += 1

        diff = str(r.get("difficulty_tier") or "unknown")
        by_difficulty.setdefault(diff, {"total": 0, "ok": 0, "failed": 0})
        by_difficulty[diff]["total"] += 1
        by_difficulty[diff]["ok" if status_ok else "failed"] += 1

    return {
        "by_database": by_database,
        "by_category": by_category,
        "by_difficulty": by_difficulty,
    }
