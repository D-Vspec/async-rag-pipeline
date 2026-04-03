# Modular RAG Pipeline Design (Sync + Async Comparable)

## 1) Purpose

This document defines a **modular block architecture** for the High-Concurrency Decoupled RAG system so the same repository can run:

- a **Synchronous pipeline** (baseline)
- an **Asynchronous pipeline** (optimized)

Both versions reuse identical components and contracts, enabling clean A/B benchmarking for latency, freshness, and quality.

---

## 2) Design Principles

1. **Block Modularity**: every stage is an independent module with a stable interface.
2. **Execution Decoupling**: business logic is separate from orchestration strategy.
3. **Contract First**: all inter-block payloads are typed and versioned.
4. **Strategy Swappability**: sync vs async selected by configuration.
5. **Observability Parity**: both modes emit identical metrics/traces for fair comparison.
6. **Minimal Inference Policy**: do only necessary inference; constraint derivation is owned by SQL generation.

---

## 3) Canonical Blocks (Shared by Both Modes)

1. **Intent Resolver**
   - Input: raw user query
  - Output: normalized `IntentContract` (lightweight intent hints only)

2. **SQL Generator (Constraint Compiler)**
  - Converts intent hints into executable SQL predicates and ranking
  - Owns all constraint logic (`affordable` → `WHERE price <= 1200`)

3. **Template Generator (LLM)**
  - Produces narrative skeleton with typed placeholders (no fact inference)

4. **Live Retriever**
   - Fetches ground-truth values from DBs

5. **JIT Binder**
   - Merges placeholders with fetched values

6. **Validator**
   - Enforces completeness, freshness, and policy checks

7. **Renderer**
   - Produces final user-facing answer + metadata

8. **Telemetry Adapter**
   - Metrics, traces, and structured logs

All blocks are pure modules and do **not** know whether execution is sync or async.

---

## 4) Execution Modes

## 4.1 Synchronous Mode (Baseline)

Execution order:
1. Intent Resolver
2. SQL Generator
3. Live Retriever
4. Template Generator
5. JIT Binder
6. Validator
7. Renderer

Latency model:

$$
T_{sync} = \sum_{i=1}^{n} T_i
$$

Use case:
- Baseline benchmarking
- Simpler debugging
- Lower engineering complexity

## 4.2 Asynchronous Mode (Optimized)

Execution order:
1. Intent Resolver + SQL Generator
2. Parallel fan-out:
   - Track A: Template Generator
   - Track B: Live Retriever
3. JIT Binder
4. Validator
5. Renderer

Latency model:

$$
T_{async} = T_{intent} + \max(T_{gen}, T_{retr}) + T_{bind} + T_{validate} + T_{render}
$$

Use case:
- High concurrency
- Tail-latency reduction
- Freshness-sensitive domains

---

## 5) Required Interfaces (Stable Contracts)

## 5.1 IntentContract

```json
{
  "request_id": "uuid",
  "query": "string",
  "domain": "string",
  "intent_hints": ["affordable", "gaming"],
  "trace_id": "string",
  "deadline_ms": 2200,
  "contract_version": "1.0"
}
```

## 5.2 SQLPlanContract

```json
{
  "sql": "SELECT model, price FROM products WHERE price <= 1200 AND gpu_family = 'RTX40' ORDER BY score DESC LIMIT 5",
  "params": {},
  "constraint_manifest": {
    "price_max": 1200,
    "gpu_family": "RTX40"
  },
  "contract_version": "1.0"
}
```

## 5.3 TemplateContract

```json
{
  "template_text": "The best options under {{price_max}} are {{model_1}} at {{price_1}}...",
  "placeholders": [
    {"name": "model_1", "type": "string", "required": true},
    {"name": "price_1", "type": "currency", "required": true}
  ],
  "contract_version": "1.0"
}
```

## 5.4 RetrievalContract

```json
{
  "values": {
    "model_1": {"value": "Zephyr G14", "as_of": "2026-03-25T12:00:00Z", "source": "product_db"},
    "price_1": {"value": 1099.99, "currency": "USD", "as_of": "2026-03-25T12:00:01Z", "source": "pricing_api"}
  },
  "sql_plan_hash": "string",
  "latency_ms": 146,
  "contract_version": "1.0"
}
```

## 5.5 FinalResponseContract

```json
{
  "answer": "The best budget options under $1200 are ...",
  "metadata": {
    "request_id": "uuid",
    "trace_id": "string",
    "degraded": false,
    "sources": ["product_db", "pricing_api"],
    "as_of": "2026-03-25T12:00:01Z"
  },
  "contract_version": "1.0"
}
```

---

## 6) Orchestrator Abstraction

Define a single interface:

- `PipelineOrchestrator.execute(IntentContract) -> FinalResponseContract`

Implementations:
- `SyncOrchestrator`
- `AsyncOrchestrator`

Selection:
- `PIPELINE_MODE=sync|async`

This preserves code reuse while isolating only the scheduling strategy.

---

## 7) Suggested Repository Layout

```text
repo/
  claude.md
  async.md
  src/
    blocks/
      intent_resolver/
      sql_generator/
      template_generator/
      live_retriever/
      jit_binder/
      validator/
      renderer/
      telemetry/
    contracts/
      intent.py
      template.py
      retrieval.py
      final_response.py
    orchestrators/
      base.py
      sync_orchestrator.py
      async_orchestrator.py
    config/
      settings.py
    runners/
      run_sync.py
      run_async.py
  tests/
    unit/
      test_blocks_*.py
    integration/
      test_sync_pipeline.py
      test_async_pipeline.py
    benchmark/
      test_latency_compare.py
      test_freshness_compare.py
```

---

## 8) Dependency Rules

1. `blocks/*` may depend on `contracts/*`, never on orchestrators.
2. `orchestrators/*` may depend on blocks and contracts.
3. No block may call another block directly unless through explicit interfaces.
4. Telemetry is injected (dependency injection), not hardcoded.
5. Constraint derivation is only allowed in `sql_generator`.
6. `template_generator` must not invent constraints or factual values.

---

## 9) Comparison Methodology (Sync vs Async)

Run same dataset, same prompts, same data sources, same hardware.

Compare:
- p50/p95/p99 latency
- freshness violation rate
- placeholder fill rate
- degraded response rate
- cost per request

Primary KPI:

$$
\text{Latency Gain} = \frac{p95_{sync} - p95_{async}}{p95_{sync}} \times 100\%
$$

---

## 10) Feature Flags

Recommended toggles:
- `PIPELINE_MODE=sync|async`
- `INFERENCE_MODE=minimal`
- `ENABLE_HEDGED_READS=true|false`
- `ENABLE_RETRIEVAL_CACHE=true|false`
- `STRICT_FRESHNESS=true|false`
- `ENABLE_DEGRADED_RESPONSES=true|false`
- `ENABLE_LLM_TEMPLATE=true|false`

This enables controlled experiments without code changes.

---

## 11) Rollout Plan

1. Build all blocks against shared contracts.
2. Implement `SyncOrchestrator` first (reference baseline).
3. Implement `AsyncOrchestrator` with identical block usage.
4. Add benchmark suite and CI checks.
5. Publish comparative dashboard.

---

## 12) Acceptance Criteria

1. Same input through sync and async modes returns schema-valid responses.
2. No mode-specific logic inside core blocks.
3. Async mode improves p95 latency by target threshold.
4. Freshness SLA is equal or better in async mode.
5. One-command switch between modes through config only.
6. All constraints are generated in `sql_generator`; no duplicated constraint inference elsewhere.

---

## 13) Summary

To support both synchronous and asynchronous pipelines in one repository, the system must be organized around **modular, contract-driven blocks** with a **pluggable orchestrator layer** and **minimal inference**. Constraint logic is centralized in the SQL generator, improving determinism, auditability, and fair sync-vs-async comparison.
