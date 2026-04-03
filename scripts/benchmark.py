#!/usr/bin/env python
"""
Benchmark script — fires 100 varied queries at a pipeline server and
collects latency data.

Usage:
    python scripts/benchmark.py 8000          # sync server
    python scripts/benchmark.py 8001          # async server
    python scripts/benchmark.py 8000 --out results_sync.json
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from typing import Any, Dict, List

import requests

QUERIES: List[str] = [
    # ── Price lookups (single product) ────────────────────────────────────
    "What is the price of the MacBook Air M3?",
    "How much does the Galaxy S24 Ultra cost?",
    "What's the price of the Sony WH-1000XM5?",
    "How much is the Kindle Paperwhite Signature Edition?",
    "What does the DeWalt drill kit cost?",
    "How much is the Fender Player Stratocaster?",
    "What's the price of the Instant Pot Duo Plus?",
    "How much does the Nikon Z8 cost?",
    "What is the price of the Herman Miller Aeron chair?",
    "How much is the Oura Ring Gen 3?",

    # ── Score / rating lookups (single product) ──────────────────────────
    "What is the score of the MacBook Air M3?",
    "What's the rating of the Google Pixel 8 Pro?",
    "What is the score of the Garmin Fenix 7X Solar?",
    "What's the rating of the Logitech MX Master 3S?",
    "What is the score of the Sony A7 IV?",
    "What's the rating of the Breville Barista Express?",
    "What is the score of the Apple Watch Ultra 2?",
    "What's the rating of the Canon EOS R6 Mark II?",

    # ── Brand of a product ────────────────────────────────────────────────
    "What brand makes the Barista Express Impress?",
    "Who manufactures the Fenix 7X Solar?",
    "What brand is the Roomba j7+?",
    "Who makes the Wave+ multi-tool?",

    # ── Category of a product ─────────────────────────────────────────────
    "What category is the Shure SM7B in?",
    "What category does the Peloton Bike+ belong to?",
    "What type of product is the reMarkable 2?",
    "What category is the Weber Spirit II in?",

    # ── COUNT queries ─────────────────────────────────────────────────────
    "How many laptops do you have?",
    "How many smartphones do you carry?",
    "How many products are in the cameras category?",
    "How many Samsung products are there?",
    "How many Apple products do you have?",
    "How many products cost under $100?",
    "How many products are over $1000?",
    "How many products are in the wearables category?",
    "How many Dyson products do you have?",
    "How many products are in the musical instruments category?",
    "How many products are in the headphones category?",
    "How many Sony products do you carry?",

    # ── MIN price (cheapest) ──────────────────────────────────────────────
    "What is the cheapest laptop?",
    "What's the lowest priced smartphone?",
    "What is the cheapest camera?",
    "What's the most affordable wearable?",
    "What is the cheapest kitchen appliance?",
    "What is the lowest priced product in outdoor gear?",
    "What's the cheapest musical instrument?",
    "What is the cheapest monitor?",

    # ── MAX price (most expensive) ────────────────────────────────────────
    "What is the most expensive laptop?",
    "What's the highest priced smartphone?",
    "What is the most expensive camera?",
    "What's the priciest headphone?",
    "What is the most expensive wearable?",
    "What is the most expensive monitor?",
    "What's the highest priced musical instrument?",
    "What is the most expensive product overall?",

    # ── AVG price ─────────────────────────────────────────────────────────
    "What is the average price of a laptop?",
    "What's the average cost of a smartphone?",
    "What is the average price of headphones?",
    "What's the average price across all cameras?",
    "What is the average price of products in the wearables category?",
    "What's the average price of kitchen appliances?",
    "What is the average price of monitors?",
    "What's the average price of musical instruments?",

    # ── MAX score (highest rated) ─────────────────────────────────────────
    "What is the highest rated laptop?",
    "Which smartphone has the best score?",
    "What is the top rated camera?",
    "Which headphone has the highest rating?",
    "What is the best rated wearable?",
    "Which kitchen appliance has the best score?",

    # ── MIN score (lowest rated) ──────────────────────────────────────────
    "What is the lowest rated laptop?",
    "Which smartphone has the worst score?",
    "What product has the lowest rating overall?",
    "Which camera has the lowest score?",

    # ── AVG score ─────────────────────────────────────────────────────────
    "What is the average score of laptops?",
    "What's the average rating across all smartphones?",
    "What is the average score of cameras?",
    "What's the average rating of products in the wearables category?",

    # ── Price range / threshold queries ───────────────────────────────────
    "How many laptops cost under $1100?",
    "How many smartphones are priced over $800?",
    "How many products are between $200 and $500?",
    "How many cameras cost more than $2000?",
    "How many products are under $50?",

    # ── Combined brand + category ─────────────────────────────────────────
    "How many ASUS laptops do you have?",
    "What is the cheapest Samsung smartphone?",
    "What's the highest rated Apple product?",
    "What is the average price of Sony products?",
    "How many Lenovo laptops are there?",

    # ── SUM queries ───────────────────────────────────────────────────────
    "What is the total value of all laptops?",
    "What's the combined price of all Apple products?",
    "What is the total price of all products under $100?",
]


def _run_query(base_url: str, query: str) -> Dict[str, Any]:
    t0 = time.perf_counter()
    try:
        resp = requests.post(
            f"{base_url}/query",
            json={"query": query},
            timeout=120,
        )
        elapsed_client_ms = (time.perf_counter() - t0) * 1000
        data: Dict[str, Any] = {}
        error: Any = None
        try:
            data = resp.json()
        except ValueError:
            body_snippet = (resp.text or "").strip().replace("\n", " ")[:180]
            error = f"Non-JSON response: HTTP {resp.status_code} — {body_snippet or '<empty body>'}"

        if resp.status_code != 200 and error is None:
            error = data.get("error") or f"HTTP {resp.status_code}"

        return {
            "query": query,
            "status": resp.status_code,
            "answer": data.get("answer", "") if resp.status_code == 200 else None,
            "server_ms": data.get("elapsed_ms", None),
            "client_ms": round(elapsed_client_ms, 2),
            "error": error,
        }
    except Exception as exc:
        elapsed_client_ms = (time.perf_counter() - t0) * 1000
        return {
            "query": query,
            "status": None,
            "answer": None,
            "server_ms": None,
            "client_ms": round(elapsed_client_ms, 2),
            "error": str(exc),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark a pipeline server.")
    parser.add_argument("port", type=int, help="Server port (e.g. 8000 or 8001)")
    parser.add_argument("--host", default="localhost", help="Server host (default: localhost)")
    parser.add_argument("--out", default=None, help="Output JSON file path (default: stdout)")
    args = parser.parse_args()

    base_url = f"http://{args.host}:{args.port}"

    # Health check
    try:
        health = requests.get(f"{base_url}/health", timeout=5)
        info = health.json()
        pipeline = info.get("pipeline", "unknown")
        print(f"Connected to {base_url} — pipeline: {pipeline}")
    except Exception as exc:
        print(f"Cannot reach {base_url}/health: {exc}")
        sys.exit(1)

    results: List[Dict[str, Any]] = []
    total = len(QUERIES)

    print(f"Running {total} queries …\n")
    bench_start = time.perf_counter()

    for i, query in enumerate(QUERIES, 1):
        result = _run_query(base_url, query)
        results.append(result)
        status = "OK" if result["status"] == 200 else f"ERR {result['status']}"
        print(f"  [{i:3d}/{total}] {status}  {result['client_ms']:8.1f}ms  {query[:60]}")

    bench_elapsed = (time.perf_counter() - bench_start) * 1000

    # ── Summary statistics ────────────────────────────────────────────────
    ok_results = [r for r in results if r["status"] == 200]
    failed = [r for r in results if r["status"] != 200]

    server_times = [r["server_ms"] for r in ok_results if r["server_ms"] is not None]
    client_times = [r["client_ms"] for r in ok_results]

    summary = {
        "total_queries": total,
        "successful": len(ok_results),
        "failed": len(failed),
        "total_bench_ms": round(bench_elapsed, 2),
    }

    if server_times:
        summary["server_ms"] = {
            "min": round(min(server_times), 2),
            "max": round(max(server_times), 2),
            "mean": round(statistics.mean(server_times), 2),
            "median": round(statistics.median(server_times), 2),
            "stdev": round(statistics.stdev(server_times), 2) if len(server_times) > 1 else 0,
            "p95": round(sorted(server_times)[int(len(server_times) * 0.95)], 2),
            "p99": round(sorted(server_times)[int(len(server_times) * 0.99)], 2),
        }

    if client_times:
        summary["client_ms"] = {
            "min": round(min(client_times), 2),
            "max": round(max(client_times), 2),
            "mean": round(statistics.mean(client_times), 2),
            "median": round(statistics.median(client_times), 2),
            "stdev": round(statistics.stdev(client_times), 2) if len(client_times) > 1 else 0,
            "p95": round(sorted(client_times)[int(len(client_times) * 0.95)], 2),
            "p99": round(sorted(client_times)[int(len(client_times) * 0.99)], 2),
        }

    output = {
        "pipeline": pipeline,
        "server": base_url,
        "summary": summary,
        "results": results,
    }

    # ── Print summary ─────────────────────────────────────────────────────
    print(f"\n{'=' * 60}")
    print(f"  Pipeline:    {pipeline}")
    print(f"  Queries:     {summary['successful']}/{total} succeeded, {summary['failed']} failed")
    print(f"  Total time:  {summary['total_bench_ms']:.0f}ms")
    if "server_ms" in summary:
        s = summary["server_ms"]
        print(f"  Server (ms): min={s['min']}  mean={s['mean']}  median={s['median']}  p95={s['p95']}  max={s['max']}")
    if "client_ms" in summary:
        c = summary["client_ms"]
        print(f"  Client (ms): min={c['min']}  mean={c['mean']}  median={c['median']}  p95={c['p95']}  max={c['max']}")
    print(f"{'=' * 60}")

    # ── Write output ──────────────────────────────────────────────────────
    json_str = json.dumps(output, indent=2, default=str)

    if args.out:
        with open(args.out, "w") as f:
            f.write(json_str)
        print(f"\nResults written to {args.out}")
    else:
        print(f"\n{json_str}")


if __name__ == "__main__":
    main()
