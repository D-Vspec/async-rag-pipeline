# High-Concurrency Decoupled RAG Framework (Late-Binding JIT)

## 1) Document Control

- **Author:** System Design Draft
- **Date:** 2026-03-25
- **Status:** Draft v1
- **Audience:** ML platform engineers, backend engineers, infra/SRE, product teams

---

## 2) Executive Summary

This document specifies a **High-Concurrency Decoupled Retrieval-Augmented Generation (RAG) framework** that splits response construction into two asynchronous tracks:

1. **Track A (Compute-bound):** LLM generates a language scaffold (narrative skeleton).
2. **Track B (I/O-bound):** Live systems fetch fresh values (pricing, inventory, metrics, etc.).

Both streams are merged in a **Just-in-Time (JIT) Value Insertion Layer** immediately before user delivery. This **Late-Binding** design avoids blocking generation on slow databases and minimizes stale data risk.

---

## 3) Problem Statement

Traditional synchronous RAG pipelines suffer from:

- High tail latency when retrieval stalls generation.
- Stale responses when retrieved values age before token emission finishes.
- Weak handling of subjective user language (e.g., “affordable”, “best value”) without normalization.

We need a system that provides:

- Low p95/p99 latency under high concurrency.
- Fresh, validated, explainable values at final dispatch.
- Deterministic interpretation of subjective intent.

---

## 4) Goals and Non-Goals

### Goals

- Map subjective intent to objective constraints before orchestration.
- Execute generation and retrieval in parallel.
- Enforce freshness and schema validation at merge time.
- Provide graceful degradation when live sources fail.
- Support multi-domain use cases (finance, e-commerce, ops telemetry).

### Non-Goals

- Full autonomous planning agent design (out of scope).
- End-to-end UI design.
- Training a foundation model from scratch.

---

## 5) Functional Requirements

1. Accept natural language query and optional context.
2. Resolve intent terms into typed constraints (e.g., `price_max`, `gpu_family`).
3. Run async dispatcher for parallel tasks.
4. Generate response template with placeholders.
5. Retrieve live data from one or more authoritative sources.
6. Merge validated values into placeholders at JIT stage.
7. Return final response with metadata (freshness timestamp, source confidence).

---

## 6) Non-Functional Requirements

- **Latency target:**
	- p50 ≤ 700 ms
	- p95 ≤ 1800 ms
	- p99 ≤ 3000 ms
- **Freshness SLA:** live value age at response time ≤ 2–5 seconds (configurable by domain).
- **Availability:** 99.9% monthly (with fallback paths).
- **Scalability:** horizontal scale to 10k+ concurrent sessions.
- **Observability:** full distributed tracing across all stages.

---

## 7) High-Level Architecture

```mermaid
graph TD
		User((User Query)) --> IntentVS[(Intent Vector Store)]

		subgraph Intent_Resolution [Intent Resolution Layer]
				IntentVS --> Analyzer{Intent Analyzer}
				Analyzer -- "Affordable" --> Rules["Price Threshold: < $1200"]
				Analyzer -- "Gaming" --> Specs["Spec Requirements: RTX 40-series"]
		end

		Rules & Specs --> Dispatcher{Async Dispatcher}

		subgraph Track_A [Track A: Language Generation]
				Dispatcher --> LLM[LLM Inference Engine]
				LLM --> Gen[Generate Narrative Skeleton]
				Gen --> Template["Draft template with typed placeholders"]
		end

		subgraph Track_B [Track B: Live Data Fetching]
				Dispatcher --> Fetcher[Concurrent API/DB Fetchers]
				Fetcher --> ProductDB[(Live Product DB)]
				ProductDB --> FreshData["Exact model + real-time price"]
		end

		Template --> Synthesis{{JIT Value Insertion Layer}}
		FreshData --> Synthesis

		Synthesis --> Validator[Output + Policy Validator]
		Validator --> FinalOut[Final Validated Output]
		FinalOut --> EndUser((User))

		style Intent_Resolution fill:#dfd,stroke:#333,stroke-width:2px
		style Track_A fill:#f9f,stroke:#333,stroke-width:2px
		style Track_B fill:#bbf,stroke:#333,stroke-width:2px
		style Synthesis fill:#f96,stroke:#333,stroke-width:4px
```

---

## 8) Component Design

### 8.1 Intent Resolution Layer

**Responsibilities**
- Parse query semantics.
- Normalize subjective terms into objective constraints.
- Emit a typed intent contract.

**Subcomponents**
- `Intent Vector Store`: semantic lookup of domain intent patterns.
- `Intent Analyzer`: rule + ML hybrid parser.
- `Constraint Builder`: converts extracted intent into strict JSON schema.

**Output Example**

```json
{
	"domain": "laptop_recommendation",
	"constraints": {
		"price_max": 1200,
		"gpu_family": "RTX40",
		"currency": "USD"
	},
	"confidence": 0.93
}
```

### 8.2 Async Dispatcher

**Responsibilities**
- Spawn Track A and Track B concurrently.
- Maintain cancellation and deadline propagation.
- Gather partial/final results via futures/promises.

**Key Behaviors**
- Shared request context with trace IDs.
- Independent time budgets per track.
- Retry policy for I/O track only (idempotent calls).

### 8.3 Track A: Language Generation

**Responsibilities**
- Generate a high-quality narrative structure without hard-coding dynamic facts.
- Emit placeholders with strict typing.

**Template Example**

```
The best budget options under {{price_max}} include {{top_model_1}} at {{price_1}} and {{top_model_2}} at {{price_2}}.
```

### 8.4 Track B: Live Retrieval

**Responsibilities**
- Query live databases/APIs for canonical facts.
- Return freshest values and provenance.

**Patterns**
- Fan-out/fan-in concurrent retrieval.
- Hedged requests for high-latency backends.
- Read-through cache with strict max-age policy.

### 8.5 JIT Value Insertion Layer (Core Innovation)

**Responsibilities**
- Match placeholders to fetched values.
- Validate schema/type/range before insertion.
- Apply freshness and policy checks at merge time.

**Guarantees**
- No unvalidated value reaches final output.
- No placeholder leaks to user.
- Per-field provenance attached in metadata.

### 8.6 Output Validator

Checks:
- Placeholder completeness.
- Domain policy compliance.
- Freshness threshold.
- Hallucination guard (reject unsupported factual claims).

---

## 9) Data Contracts

### 9.1 Intent Contract

```json
{
	"request_id": "uuid",
	"domain": "string",
	"constraints": { "key": "value" },
	"deadline_ms": 2200,
	"trace_id": "string"
}
```

### 9.2 Template Contract

```json
{
	"template_text": "string with placeholders",
	"placeholders": [
		{ "name": "price_1", "type": "currency", "required": true }
	]
}
```

### 9.3 Retrieval Result Contract

```json
{
	"values": {
		"price_1": { "value": 1099.99, "currency": "USD", "as_of": "2026-03-25T10:15:22Z" }
	},
	"source": "product_db_primary",
	"latency_ms": 142
}
```

---

## 10) End-to-End Flow

1. User query arrives.
2. Intent layer maps terms like “affordable” and “gaming” to hard constraints.
3. Dispatcher starts Track A and Track B in parallel.
4. Track A emits narrative template with typed placeholders.
5. Track B returns live values + provenance.
6. JIT insertion layer binds values into template.
7. Validator enforces policy/freshness/completeness.
8. Final response + metadata delivered.

---

## 11) Concurrency and Scheduling Model

- Use event-loop + async tasks (or structured concurrency primitives).
- Per-request **global deadline** and **track-local budgets**.
- Cancellation on deadline breach.
- Bulkhead isolation:
	- Generation pool
	- Retrieval pool
	- Merge/validation pool
- Backpressure via queue limits and adaptive admission control.

---

## 12) Failure Handling and Degradation

### Failure Modes
- Retrieval timeout
- Partial source outage
- Template/placeholder mismatch
- Value fails policy validation

### Strategies
- Retry with jitter for transient I/O errors.
- Fallback source ranking.
- Safe degraded response (explicitly marks unavailable fields).
- Circuit breakers for unstable dependencies.

---

## 13) Consistency and Freshness Model

- **Strong per-field freshness at insertion time** (not at generation time).
- Tag each field with `as_of` and source.
- Reject values older than domain threshold.
- Optional monotonic freshness per session for multi-turn consistency.

---

## 14) Security and Compliance

- PII minimization in request context.
- Secrets isolated in vault-managed service identities.
- Signed source metadata for high-trust domains.
- Audit logs for value provenance and policy decisions.

---

## 15) Observability and SLOs

### Metrics
- `intent_resolution_latency_ms`
- `generation_latency_ms`
- `retrieval_latency_ms`
- `jit_merge_latency_ms`
- `placeholder_fill_rate`
- `freshness_violation_rate`
- `fallback_activation_rate`

### Tracing
- End-to-end `trace_id` propagated across all subcalls.
- Span boundaries per stage: intent, generation, retrieval, merge, validation.

---

## 16) API Sketch

### Request

```json
POST /v1/respond
{
	"query": "What are the best affordable gaming laptops right now?",
	"context": { "currency": "USD" },
	"max_latency_ms": 2200
}
```

### Response

```json
{
	"answer": "The best budget options under $1200 are ...",
	"metadata": {
		"request_id": "uuid",
		"as_of": "2026-03-25T10:15:22Z",
		"sources": ["product_db_primary"],
		"degraded": false
	}
}
```

---

## 17) Deployment Topology

- Stateless orchestrator pods behind API gateway.
- Dedicated inference workers for Track A.
- Retrieval service tier with connection pooling.
- Distributed cache (short TTL) for hot keys.
- Message bus optional for burst smoothing.

---

## 18) Testing Strategy

- **Unit tests:** intent normalization, placeholder typing, merge logic.
- **Contract tests:** schema compatibility between tracks.
- **Load tests:** p95/p99 under mixed traffic.
- **Chaos tests:** retrieval outages, slow dependencies, stale data injection.
- **Golden tests:** response quality and policy correctness.

---

## 19) Risks and Mitigations

1. **Semantic drift in intent mapping**
	 - Mitigation: periodic evaluation set + rule guardrails.
2. **Placeholder schema drift**
	 - Mitigation: strict versioned contracts.
3. **Source inconsistency across providers**
	 - Mitigation: confidence-weighted source ranking + reconciliation.
4. **Tail-latency spikes**
	 - Mitigation: hedged reads + adaptive deadlines.

---

## 20) Rollout Plan

1. Shadow mode (no user impact), collect traces/metrics.
2. Canary rollout (5%, then 25%, then 50%).
3. Full rollout with alert thresholds and rollback playbook.

---

## 21) Success Criteria

- 30–50% reduction in p95 response latency vs synchronous baseline.
- ≥ 99% placeholder fill rate in non-degraded responses.
- ≥ 95% responses satisfy freshness SLA.
- Significant reduction in stale-fact incidents in production.

---

## 22) Appendix: Why Late-Binding Works

If generation and retrieval run sequentially, total latency is approximately:

$$
T_{sync} = T_{intent} + T_{retrieval} + T_{generation} + T_{merge}
$$

With decoupled parallel tracks:

$$
T_{async} = T_{intent} + \max(T_{retrieval}, T_{generation}) + T_{merge}
$$

Therefore, expected latency gain is:

$$
\Delta T = T_{sync} - T_{async} \approx \min(T_{retrieval}, T_{generation})
$$

This is the core performance advantage, while JIT insertion preserves data freshness at dispatch time.
