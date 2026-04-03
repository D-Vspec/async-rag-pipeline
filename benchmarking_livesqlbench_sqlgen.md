# LiveSQLBench SQL-Generation Benchmark Guide

This document explains how [scripts/benchmark_livesqlbench.py](scripts/benchmark_livesqlbench.py) works and how its results are evaluated.

## Purpose

The script benchmarks **SQL generation only** for LiveSQLBench prompts.

It does **not**:
- call the HTTP pipeline endpoints,
- execute SQL against a database,
- score against hidden ground-truth SQL.

It does:
- resolve intent from the vector database,
- generate SQL using the SQL generator,
- validate generated SQL against the corresponding SQLite template DB,
- compute a semantic-correctness heuristic for the generated SQL,
- compute Execution Accuracy (EX) when gold SQL is available,
- compute Valid Efficiency Score (VES) when EX is available,
- record timing and failures,
- stream results to CSV and JSON continuously.

## Inputs and data source

By default, prompts are read from:
- [data/livesqlbench-base-lite-sqlite/livesqlbench_data_sqlite.jsonl](data/livesqlbench-base-lite-sqlite/livesqlbench_data_sqlite.jsonl)

Each benchmark row includes metadata such as:
- `instance_id`
- `selected_database`
- `category` (`Query` / `Management`)
- `difficulty_tier`
- `high_level`
- `query`

## End-to-end flow per run

1. **(Optional) refresh vector DB**
   - Unless `--no-refresh-vector-db` is set, the script calls [scripts/seed_vector_db.py](scripts/seed_vector_db.py) at startup.
   - This rebuilds and reseeds the Qdrant collection used by intent resolution.

2. **Load + filter dataset rows**
   - Filters are applied from CLI options (`--category`, `--database`, `--difficulty`, `--high-level`, etc.).

3. **Create run artifacts**
   - A new unique run id is generated from timestamp+microseconds.
   - Two files are created in [bird_results](bird_results):
     - `livesqlbench_sqlgen_<run_id>.json`
     - `livesqlbench_sqlgen_<run_id>.csv`

4. **For each query row**
   - Resolve intent via [src/blocks/intent_resolver/resolver.py](src/blocks/intent_resolver/resolver.py)
   - Build SQL dispatch request and generate SQL via [src/blocks/openai_dispatch/generators.py](src/blocks/openai_dispatch/generators.py)
   - Record:
     - generated SQL
       - SQL validity (`sql_valid`) + error (`sql_validation_error`)
       - semantic heuristic result (`semantic_correct`) + reason (`semantic_note`)
     - domain + intent hints
     - timings (`intent_resolve_ms`, `sql_gen_ms`, `total_ms`)
     - success/failure status and error text

5. **SQL validity check**
    - For each generated SQL statement, the script runs:
       - `EXPLAIN QUERY PLAN <sql>`
    - against:
       - `data/livesqlbench-base-lite-sqlite/<selected_database>/<selected_database>_template.sqlite`
    - If parsing/planning fails (syntax error, missing tables/columns, etc.), `sql_valid=false`.

6. **Semantic correctness heuristic**
    - The script infers expected operation signals from natural language:
       - `count`, `avg`, `sum`, `min_like`, `max_like`, `management`
    - It detects operation signals from generated SQL (regex + SQL shape).
    - `semantic_correct=true` when expected signals are present and SQL is valid (for Query tasks).
    - For Management tasks, semantic correctness requires management-style SQL (non-SELECT ops).

7. **Execution Accuracy (EX)**
    - If `sol_sql` is present in the dataset row, the script:
       - executes predicted SQL on a temporary copy of the DB,
       - executes gold SQL on another temporary copy of the DB,
       - compares resulting outputs statement-by-statement.
    - `execution_accuracy=true` when outputs match exactly.
    - If `sol_sql` is missing, EX is recorded as `null` (not scored).

8. **Valid Efficiency Score (VES)**
    - Computed only when EX is available.
    - Uses relative speed weighting with 1ms smoothing:
       - $\mathrm{VES}=\min\left(1,\frac{t_{gold}+1\text{ms}}{t_{pred}+1\text{ms}}\right)\times \mathbf{1}[\mathrm{EX}=1]$
    - Faster-than-gold but correct queries cap at `1.0`.

9. **Incremental persistence (crash-safe behavior)**
   - After each query:
     - append one row to CSV and flush,
     - rewrite JSON atomically (`.tmp` then replace).
   - If the run is interrupted, partial results are preserved.

## CLI options

Common options:
- `--dataset`
- `--results-dir`
- `--category {Query,Management}`
- `--database`
- `--difficulty {Simple,Moderate,Challenging}`
- `--high-level {true,false}`
- `--limit`
- `--shuffle`
- `--seed`
- `--no-refresh-vector-db`

Example:

```bash
python scripts/benchmark_livesqlbench.py --category Query --limit 50
```

## How results are evaluated

### What counts as success

A row is marked `status = 200` when SQL generation completes without exception.

A row is marked `status = 500` when any exception occurs during intent resolution or SQL generation (for example, provider/API failure or SQL validation failure inside the generator).

### SQL validity

`sql_valid` indicates whether generated SQL is valid for the selected SQLite database template.

This catches:
- SQL syntax errors,
- invalid identifiers,
- schema mismatches.

Validation errors are stored in `sql_validation_error`.

### Semantic correctness

`semantic_correct` is a pragmatic heuristic, not a gold-label score.

It checks whether SQL shape aligns with query intent (examples):
- "how many" → expects `COUNT(...)`
- "average" → expects `AVG(...)`
- "total"/"combined" → expects `SUM(...)`
- "cheapest"/"lowest" → expects MIN-like logic (`MIN(...)` or `ORDER BY ... ASC LIMIT 1`)
- "highest"/"most expensive"/"best" → expects MAX-like logic (`MAX(...)` or `ORDER BY ... DESC LIMIT 1`)

Reason text is stored in `semantic_note`.

### Validation basis

SQL quality is evaluated operationally by whether generation passes internal generator checks in [src/blocks/openai_dispatch/generators.py](src/blocks/openai_dispatch/generators.py), including constraints like:
- safe SELECT-only output,
- expected response structure,
- required vector-derived constraint usage.

Since this benchmark does not execute SQL and does not compare to hidden gold SQL, it measures **generation reliability and latency**, not semantic execution correctness.

### Summary metrics

The JSON `summary` includes:
- `total_planned`
- `total_completed`
- `successful`
- `failed`
- `success_rate`
- `sql_valid_count`
- `sql_valid_rate`
- `semantic_correct_count`
- `semantic_correct_rate`
- `ex_scored_count`
- `execution_accuracy_rate`
- `ves_mean`
- `total_bench_ms`

Latency distributions are computed over successful rows:
- `total_ms`
- `intent_resolve_ms`
- `sql_gen_ms`

Each includes: `min`, `max`, `mean`, `median`, `stdev`, `p95`, `p99`.

### Breakdown metrics

The JSON `breakdown` groups counts by:
- database
- category
- difficulty

Each bucket includes:
- `total`
- `ok`
- `failed`

## Output file formats

### JSON

Per-run JSON contains:
- run metadata (`run_id`, `benchmark_type`, filters)
- `summary`
- `breakdown`
- full per-row `results`

### CSV

Per-run CSV stores flat per-row records, including serialized JSON fields for:
- `intent_hints`
- `generated_sql`

It also includes:
- `sql_valid`
- `sql_validation_error`
- `semantic_correct`
- `semantic_note`
- `gold_sql_available`
- `execution_accuracy`
- `ves_score`
- `pred_exec_ms`
- `gold_exec_ms`
- `ex_error`
- `generated_sql_result` (predicted SQL execution output)
- `expected_sql_result` (gold SQL execution output)

## Interpreting results in practice

Use this benchmark to track:
- SQL generation stability (`success_rate`)
- generation speed (`sql_gen_ms`)
- intent-resolution overhead (`intent_resolve_ms`)
- regressions by domain via `breakdown.by_database`

Do not use this benchmark alone for final SQL accuracy claims, because it does not execute SQL or compare against hidden ground truth.

For official accuracy, you still need test-case-based execution scoring with ground-truth artifacts.

## Related files

- [scripts/benchmark_livesqlbench.py](scripts/benchmark_livesqlbench.py)
- [scripts/seed_vector_db.py](scripts/seed_vector_db.py)
- [src/blocks/intent_resolver/resolver.py](src/blocks/intent_resolver/resolver.py)
- [src/blocks/openai_dispatch/generators.py](src/blocks/openai_dispatch/generators.py)
- [bird_results](bird_results)
