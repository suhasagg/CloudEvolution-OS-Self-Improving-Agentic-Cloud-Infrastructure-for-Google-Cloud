# Architecture and system design

## Goals and boundaries
CloudEvolution produces reproducible recommendations for an operator. It does not grant itself IAM permissions, change cloud resources, alter evaluators, execute model-generated code or deploy candidates. Its search space is a typed, finite set of configuration values. Simulation metrics are not production measurements.

## Data flow
1. CLI/API validates an experiment budget and creates deterministic synthetic workloads.
2. Candidate engine enumerates bounded neighbors plus seeded random exploration; optional Gemini or imported JSON contributes typed configurations.
3. Four worker threads evaluate candidates against the same training trace. Threads provide bounded concurrency, not distributed scaling.
4. The best feasible candidate is compared against incumbent on a separate validation trace. Search step adapts to acceptance history.
5. The final candidate is evaluated once on a third trace. Failure returns the original configuration. Holdout success is a recommendation, never deployment authorization.
6. Evidence contains policy, traces' SHA-256 digests, metrics, generation lineage and recommendation. SQLite persists content-addressed JSON.
7. An operator can inspect evidence and separately execute an approved change in a staging environment.

## Interfaces and invariants
* Config: replicas 1–16, batch 1–16, cache percentage 0–80. Exact integer values only.
* Policy: p99 threshold, minimum successful-request ratio, maximum synthetic cost, minimum fractional score gain.
* Metrics: nearest-rank p99, fraction completing before deadline, abstract cost units, request count.
* Score = cost / max_cost + 0.25 × p99 / p99_limit + 2 × (1 − success).
* Gate: feasible candidate and improvement over feasible baseline; infeasible baseline may be replaced by a feasible one. Never accept on training score alone.
* Experiment budgets bound requests, generations, model suggestions and worker concurrency.
* Evidence ID hashes canonical JSON, allowing idempotent persistence and read integrity checks. This is not a cryptographic signature or external audit log.

## Storage and scaling
SQLite WAL supports a single service replica and bounded concurrent reads/writes. Retain a backup before migration. The intended next architecture is Pub/Sub for job delivery, Cloud Run/Batch for isolated evaluation, Spanner for transactional experiment state, BigQuery for analytics. These are not wired to the experiment path. Distributed execution requires lease ownership, idempotent result ingestion, cancellation and quota enforcement. BigQuery adapter explicitly exports a completed report; its destination table must be provisioned separately.

## Workload simulator
Requests arrive from a seeded bursty exponential process. A heap tracks worker availability. Cacheable requests may bypass compute; larger batches reduce per-request service time with modeled overhead. This is a simplified model (not real dynamic batching, GPU/TPU simulation or true cache semantics). Cost is a synthetic weighted resource-time measure. Time complexity per candidate O(N log R + N log N) due to worker heap and percentile sort, space O(N+R). Search complexity approximately O(G × C × N log N), bounded by CLI/API limits.

## Deployment architecture
Container runs unprivileged. GKE example uses one replica, PVC, ClusterIP, read-only root, requests/limits and probes. Supply token through a secret. Add private ingress, TLS, workload identity and organizational controls before real usage. No cloud write role is required by the core. Cloud Monitoring uses read-only credentials; BigQuery export requires narrowly scoped table insert permission. Gemini requires authorized model access and billing controls.

## Failure modes
Invalid suggestions fail validation; model outage fails explicit model-assisted run; baseline and holdout failure return baseline; duplicate result writes use the same hash; corrupt evidence fails read integrity; concurrent API experiments beyond limit return 429. A killed run is not resumed. SQLite backup/restore, global rate limiting, identity-based auth, workload isolation, distributed job recovery and live SLO validation require further work.

## Threat model
Untrusted model output is data only. No shell, eval, source rewriting or arbitrary plugin calls. Token must be at least 32 characters, never commit it. API has process-local admission control; deploy behind authenticated gateway for multi-user access. Treat telemetry as potentially sensitive, redact and apply retention policy. Holdout seeds are deterministic and public: use private independently maintained traces for real evaluation, avoid tuning against the final test and measure confidence intervals. Maintain immutable policy and evaluator review outside the optimizer.

## Real-world validation plan
Calibrate on authorized traces, compare against HPA and static baseline, replay multiple traffic regimes, measure tail latency, errors, cost, utilization and confidence intervals, evaluate security and fairness, run staging canaries with human review, rollback on SLO violation. No claim of production readiness until these checks pass.
