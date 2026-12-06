# CloudEvolution OS
### Self-Improving Agentic Cloud Infrastructure for Google Cloud

![Architecture](docs/architecture.svg)

**Bounded evolutionary search for cloud configurations, reproducible experiments, independent holdout evaluation, and evidence-driven recommendations.**

Independent engineering project, not an official Google product. This is a runnable reference implementation, not a certified production service. The default evaluator is synthetic; Google Cloud adapters require credentials and have not been exercised against live resources.

## Documentation map

- [Executive overview](#executive-overview)
- [Quick start](#quick-start)
- [System architecture](#system-architecture)
- [Advanced release v0.2](#advanced-release-v02)
- [Extended architecture atlas](#extended-architecture-atlas-and-engineering-reference)
- [Evaluation and objective](#4-evaluation-objective-and-statistical-discipline)
- [Google Cloud integrations](#6-google-cloud-and-alphaevolve-integration)
- [Distributed execution](#7-distributed-execution-and-durable-ownership)
- [Security and release](#9-security-reliability-and-governed-release)
- [Deployment runbook](#10-deployment-and-operational-runbook)
- [Animated gallery](#12-animated-architecture-gallery)

## Executive overview

CloudEvolution OS targets expensive, high-dimensional infrastructure decisions: replica counts, inference batching and caching. Instead of treating AI-generated suggestions as safe deployments, it makes each proposed configuration compete against an incumbent under explicit cost, latency and reliability constraints. Successful experiments provide evidence for a separately governed operator decision. Failed experiments retain the incumbent.

![Evolution cycle](docs/evolution.svg)

![Animated evolution feedback loop](docs/evolution.gif)

*Animated illustration of candidate selection and feedback; not benchmark data.*

## What works in this release

| Capability | Status |
|---|---|
| Deterministic workload simulator | Implemented |
| Multi-generation evolutionary configuration search | Implemented |
| Adaptive search radius based on previous outcomes | Implemented |
| Bounded concurrent candidate evaluation | Implemented (local threads) |
| Train, validation and final holdout separation | Implemented |
| Policy gates and recommendation fallback | Implemented |
| Content-addressed experiment evidence and SQLite persistence | Implemented |
| CLI and authenticated FastAPI service | Implemented |
| Gemini proposal adapter | Implemented; live unverified |
| Monitoring read adapter and BigQuery export | Implemented; live unverified |
| AlphaEvolve typed import and native REST campaign lifecycle | Implemented; full evaluator workflow pending |
| Docker and GKE example | Included; not deployed |
| Distributed Pub/Sub and Cloud Batch adapters, evidence graph, ADK/MCP and limited A2A | Implemented; cloud unverified |
| Autonomous source rewriting and production deployment | Deliberately not included |

## Quick start

Python 3.11 or newer. Core runs without third-party libraries or cloud credentials.

```sh
git clone https://github.com/suhasagg/CloudEvolution-OS-Self-Improving-Agentic-Cloud-Infrastructure-for-Google-Cloud.git
cd CloudEvolution-OS-Self-Improving-Agentic-Cloud-Infrastructure-for-Google-Cloud
python -m venv .venv
source .venv/bin/activate
pip install -e .
cloudevolution run --seed 42 --generations 5 --count 1000
python -m unittest discover -s tests -v
```

The output includes an experiment ID, baseline and candidate metrics, holdout decision, workload hashes, and complete generation history. Retrieve it with `cloudevolution get EXPERIMENT_ID`. The same parameters and evaluator version are deterministic. No synthetic result should be marketed as an observed Google Cloud cost reduction.

## System architecture

```mermaid
flowchart TD
    A[CLI or authenticated API] --> B[Budget and policy validation]
    B --> C[Candidate search]
    G[Optional Gemini] --> C
    X[External typed candidate JSON] --> C
    C --> D[Concurrent training evaluation]
    D --> E[Separate validation]
    E --> F{Search improvement?}
    F -->|Accept or adapt step| C
    F -->|Generation budget reached| H[Final untouched holdout]
    H --> I{Policy and score gate}
    I -->|Pass| J[Recommendation]
    I -->|Fail| K[Retain baseline]
    J --> L[Evidence store]
    K --> L
    L --> M[Operator review]
    L -.-> N[Explicit BigQuery export]
```

### Layers
* **Control plane:** CLI, bounded API requests, policy validation and experiment admission.
* **Evolution plane:** finite configuration domain, mutation operators, seeded exploration, adaptive search radius.
* **Evaluation plane:** deterministic discrete-event approximation, shared training workload, separate validation and test traces.
* **Evidence plane:** canonical JSON, SHA-256 identifiers, SQLite WAL and immutable-by-API retrieval.
* **Integration plane:** Gemini for typed proposals, read-only Cloud Monitoring and explicit BigQuery exports.
* **Governance plane:** independent policy and evaluator, bounded budgets, no automatic resource mutation, human staging and release procedures.

![Evidence and governance](docs/governance.svg)

## Evolution algorithm and metrics

Start from the incumbent. Enumerate neighboring configurations and one random exploration candidate. Evaluate the population on identical training inputs. Compare a feasible alternative with the incumbent on validation. Expand the search step after failure; reset after acceptance. At the end, evaluate the resulting candidate against the baseline on a separate final trace. Return a recommendation only if it satisfies the configured constraints.

| Metric | Meaning |
|---|---|
| p99 latency | Nearest-rank 99th percentile simulated response time |
| Success | Fraction of requests completed by their deadline |
| Cost | Synthetic weighted replica-time and cache-time units |
| Objective | Normalized cost + 0.25 × normalized p99 + 2 × failure fraction |

Default constraints: p99 at most 1500 ms, success at least 99%, cost at most 150 abstract units and minimum 0.5% score improvement when the baseline is feasible. These are experiment defaults, not production SLOs.

```mermaid
sequenceDiagram
    participant O as Operator
    participant E as Evolution engine
    participant V as Evaluator
    participant S as Evidence store
    O->>E: Start bounded experiment
    loop Generation budget
        E->>V: Score typed candidates on training
        V-->>E: Metrics
        E->>V: Compare candidate on validation
        V-->>E: Accept or reject evidence
    end
    E->>V: Baseline and candidate on final holdout
    V-->>E: Independent gate result
    E->>S: Persist content-addressed report
    E-->>O: Recommendation or baseline
```

## Google Cloud integrations

See [integration guide and status matrix](docs/integrations.md) for exact commands and boundaries. AlphaEvolve is a separate Google Cloud service; the optional REST adapter supports bounded campaign lifecycle operations and typed import, but full managed evaluation remains pending. Gemini uses the Google Gen AI SDK and explicitly supplied model/project. ADC is used rather than embedding secrets.

## API service

```sh
pip install -e '.[api]'
export CLOUDEVOLUTION_TOKEN="$(python -c 'import secrets; print(secrets.token_hex(32))')"
uvicorn cloudevolution.api:app --host 127.0.0.1 --port 8080
```

In another shell with the same token:
```sh
curl -X POST http://127.0.0.1:8080/v1/experiments \
  -H "Authorization: Bearer $CLOUDEVOLUTION_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"seed":42,"generations":5,"count":1000}'
```

| Endpoint | Function |
|---|---|
| GET /healthz | Process health |
| POST /v1/experiments | Authenticated bounded synchronous optimization |
| GET /v1/experiments/{experiment_id} | Authenticated evidence retrieval |

## Container and GKE deployment

```sh
docker build -t cloudevolution:local .
docker run --rm -p 127.0.0.1:8080:8080 -e CLOUDEVOLUTION_TOKEN cloudevolution:local
```

For GKE, push the image to your authorized Artifact Registry, replace IMAGE in deploy/gke.yaml with a verified immutable image reference, create the cloudevolution-auth secret outside source control, and apply the manifest to a staging namespace. Use an authenticated private gateway and TLS before exposing any endpoint. The manifest is not an automated cloud deployment. SQLite requires one replica and durable storage; do not scale replicas against a shared SQLite file.

## Security, reliability and operations

No arbitrary code execution, autonomous IAM grants or production mutation. Model suggestions must be bounded integer configurations. The independent policy cannot be changed by the optimizer. Holdout failure returns the baseline. Back up the evidence volume, monitor CPU and admission rejections, rotate tokens, retain approved evidence, and keep credentials out of the repo. Synthetic holdout seeds are public; real assessments require private traces and independent governance.

## Design documentation

* [System architecture, invariants, complexity, scaling and failure modes](docs/architecture.md)
* [Google Cloud adapters and integration limitations](docs/integrations.md)
* [Security reporting](SECURITY.md)
* [Roadmap and verification checklist](docs/roadmap.md)

## Repository layout

```text
cloudevolution/
  core.py         workload model and evolutionary search
  store.py        content-addressed evidence
  gcp.py          optional Gemini, Monitoring, BigQuery adapters
  cli.py          local experiments
  api.py          bounded authenticated service
tests/            deterministic unit tests
deploy/           GKE staging deployment example
docs/             system design, integration matrix, graphics
Dockerfile        non-root container
```

## Validation and next steps

Run unit tests, then calibrate the simulator using authorized real workload traces. Compare with fixed configurations and HPA across workload regimes. Use independently held-out traces, stage changes, assess security and rollback readiness, and report measured confidence intervals. No real-cloud benchmark, live API validation, or production certification is claimed by this initial release.


## Advanced release v0.2

![Distributed architecture](docs/distributed.svg)

| Component | Implementation |
|---|---|
| Meta-evolution | Fixed strategy portfolio selected on discovery seeds and tested on a fresh seed |
| Trace replay | CSV ingestion, paired comparisons and bootstrap intervals |
| Evidence GraphRAG | Persistent lineage graph, bounded lexical retrieval, provenance context |
| Google ADK | Native read-only evidence agent |
| MCP / A2A | Native stdio MCP and limited authenticated A2A message/send |
| AlphaEvolve | Native REST create/start/get/list/acquire/submit; campaign seeding pending |
| Pub/Sub / Batch | Bounded message execution and digest-pinned batch worker |
| Spanner / AlloyDB | Idempotent evidence persistence; Spanner leases and fencing |
| Dataflow | Streaming report-to-BigQuery pipeline |
| JAX | Synchronized local accelerator microbenchmark |
| Governance | HMAC report integrity, Google OIDC and review-only staging patch |

See [advanced architecture and deployment guide](docs/advanced.md) and [remaining verification gates](docs/roadmap.md). These integrations are opt-in and have not been exercised on live cloud resources. No production deployment or unrestricted source modification is supported.

### Durable and authenticated execution
The Spanner schema includes immutable evidence and fenced job leases. Cloud Run can select durable Spanner evidence via environment configuration. Google-issued OIDC is supported with explicit audience and subject allowlist. AlphaEvolve candidates can be scored using a strict literal configuration parser; no generated source is executed. See [Cloud Run deployment](deploy/cloudrun.md) and [advanced integration guide](docs/advanced.md).

## Extended architecture atlas and engineering reference

![CloudEvolution OS · Platform architecture](docs/graphics/platform.svg)

### 1. Executive architecture and scope

CloudEvolution OS explores whether infrastructure configuration decisions can improve through measured, reproducible experiments rather than ad-hoc recommendations. It separates the **search procedure**, **independent evaluation**, **durable evidence**, and **operator-controlled release**. The current local optimizer changes a typed configuration, not its own source code, security policy or evaluator. The v0.2 cloud modules provide optional integration paths, not proof of a deployed, end-to-end managed service.

| Engineering concern | Design choice | Boundary |
|---|---|---|
| Optimization | Adaptive neighborhood search and finite strategy portfolios | Typed configurations only |
| Workload fidelity | Seeded request simulation and external trace replay | Calibration against live workload still required |
| Safety | Separate validation and final holdout | Public synthetic seeds are not private test data |
| Operational control | Authenticated API, bounded concurrency and experiment budgets | Global cloud quotas and recovery drills pending |
| Evidence | Content-addressed records, graph lineage and optional durable stores | HMAC is shared-secret integrity, not public attestation |
| Cloud integration | Explicit SDK/REST adapters and deployment templates | Live cloud validation not established |

![Six architectural planes](docs/graphics/planes.svg)

### 2. Component and data contracts

| Component | Input | Output |
|---|---|---|
| Configuration | Integer replicas, batch, cache_pct | Validated immutable configuration |
| Workload | Seed, request count and arrival rate | Immutable requests with arrival, work, cacheable flag and deadline |
| Simulator | Configuration and request trace | p99 latency, success ratio, synthetic cost and count |
| Evolution | Baseline, policy, generation budget, optional typed suggestions | Candidate, recommendation and generation history |
| Trace replay | Separate authorized CSV traces | Paired contrasts and bootstrap intervals |
| Evidence store | Canonical experiment report | Content-addressed evidence ID |
| Job ledger | Deterministic job identifier and lease owner | Fencing token and completion status |
| Evidence graph | Reports and query | Bounded provenance-grounded context |
| Operator review | Verified report and staging proposal | Human decision outside the optimizer |

The exact core configuration space has 16 × 16 × 81 = 20,736 possible integer configurations. The normal search does not exhaust this space; neighbor and random exploration steps sample a subset. Cache neighbors move by ten percentage points per search-step unit, whereas the type permits any integer from 0 to 80. Cost units are abstract simulator units, never an estimate of a Google Cloud bill.

### 3. Evolution engine: how the platform improves

![Adaptive evolutionary configuration search](docs/graphics/search.svg)

For each generation, the engine constructs neighbors of the incumbent, includes one seeded exploratory configuration, and evaluates the distinct options on the same training trace using four local worker threads. Optional Gemini/typed suggestions enter the initial candidate pool (maximum eight). Feasible options are preferred, then ranked by the scalar objective. The best eligible alternative is compared to the incumbent on validation.

- If the alternative is feasible and improves the objective by the minimum required gain (or replaces an infeasible incumbent), accept it and reset the step to one.
- Otherwise retain the incumbent and increase the step up to three.
- After the generation budget is exhausted, compare the final candidate with the **original** baseline on the separate final trace. Return the original baseline if the gate fails.

The core allows 1–30 generations and 100–20,000 requests per experiment. Workload construction and simulator functions have their own bounds. These constraints bound individual computation, not global cloud spend. The optimization procedure does not automatically modify IAM, deploy resources or evolve source code.

![Meta-evolution strategy selection](docs/graphics/meta.svg)

Meta-evolution selects among four authored strategies using three discovery runs and one fresh seed. This is a higher-level strategy-selection experiment, not open-ended recursive AI improvement or continuous retraining of Gemini.

### 4. Evaluation, objective and statistical discipline

![Evaluation data separation](docs/graphics/holdout.svg)

Default training/validation/test traces use seed offsets and different arrival rates (24, 27 and 29 requests/second respectively, before burst multipliers). The final trace is not used for selection inside an individual run. Repeated tuning across public seeds can still overfit; for real assessments keep independently managed traces and a preregistered evaluation schedule.

The objective minimized by the core is:

```text
score = cost / max_cost
        + 0.25 * p99_ms / p99_limit_ms
        + 2 * (1 - success)
```

| Gate / metric | Default | Interpretation |
|---|---:|---|
| p99 limit | 1,500 ms | Simulated tail latency ceiling |
| Minimum success | 0.99 | Requests meeting modeled deadline |
| Cost cap | 150 | Abstract synthetic units |
| Minimum gain | 0.005 | 0.5% score reduction over feasible baseline |
| Final recommendation | Pass or baseline | Never automatic deployment |

Feasibility is a hard constraint, not merely a contribution to the scalar score. A candidate that lowers cost but violates latency or success limits is not accepted. Do not describe any synthetic score gain as real cost savings.

![Trace replay and uncertainty](docs/graphics/replay.svg)

Trace replay consumes arrival,work,cacheable,deadline CSV data (time in seconds, cacheable 0/1). It compares policies using the same input traces and reports paired contrasts and bootstrap uncertainty. Multiple distinct traces are required. Real causal attribution requires a calibrated simulator and an independently controlled staging experiment; bootstrap intervals alone do not establish external validity.

### 5. Simulator internals and performance model

![Workload simulation model](docs/graphics/simulator.svg)

The seeded workload generator creates bursty exponentially spaced arrivals, service-work samples and cacheability flags. A min-heap models replica availability. Cache-eligible hits follow a deterministic index-based rule with modeled 8 ms service time; other requests are assigned to the earliest available replica. Batch configuration reduces modeled service work while adding explicit overhead:

```text
service_time = work / (1 + 0.10 * (batch - 1))
               + 0.002 * (batch - 1)
cost = replicas * completion_horizon * 0.10
       + cache_pct * completion_horizon * 0.0015
```

This is a single-request service-time approximation, not an implementation of dynamic request batching, real cache eviction, GPU kernels, network jitter or cloud pricing. A candidate evaluation costs approximately O(N log R + N log N) time (replica heap and percentile sort) and O(N + R) memory, for N requests and R replicas. Search costs approximately O(G × C × N log N), with G generations and C candidates per generation. Local threads provide bounded concurrency; Python CPU scaling is not assumed.

### 6. Google Cloud and AlphaEvolve integration

![AlphaEvolve interoperability](docs/graphics/alphaevolve.svg)

| Google Cloud technology | Current implementation | Remaining validation / scope |
|---|---|---|
| Gemini / Gen AI SDK | Explicit typed configuration proposal | Live provider calls and model-specific eval |
| AlphaEvolve | Native REST campaign lifecycle, acquire and literal-only score submission | Native seeding and end-to-end managed campaign validation |
| Cloud Monitoring | Read-only metric queries | Authorized staging data and calibration |
| BigQuery | Explicit evidence export and Dataflow destination | Provisioned tables, ingestion reconciliation and live scale |
| Pub/Sub | Validated job publish and bounded worker | Dead-letter setup, global quotas and recovery tests |
| Cloud Batch | Digest-pinned batch worker and result publication | Staging cloud execution |
| Spanner | Durable evidence, transactional lease/fencing | Live contention and failover testing |
| AlloyDB | Idempotent reports and full-text search | Vector ANN and live performance pending |
| Dataflow | Streaming result ingestion | Deployed pipeline and dead-letter routing |
| Cloud Run | Private deployment guide and durable evidence option | Deployment/IAM validation |
| GKE | Single-replica staging manifest | Actual deployment, HPA comparison and canaries |
| ADK | Native read-only agent factory | Managed agent deployment and live sessions |
| MCP | Read-only stdio tools | Client interoperability validation |
| A2A | Limited authenticated message/send subset | Full protocol conformance pending |
| JAX / GPU / TPU | Local synchronized accelerator microbenchmark | Actual inference and accelerator workloads untested |
| Cloud Deploy, SCC, Cloud Assist, Ray | Architectural targets / partial coverage | Native implementation not established |

AlphaEvolve is an external Google service. The implementation supports native session operations and validates acquired candidates as literal configuration data. It never executes generated source. A candidate score submitted to the managed campaign is a synthetic training evaluation; any imported winner must pass the project's independent gate. See [Google integration guide](docs/integrations.md) and [advanced implementation details](docs/advanced.md).

### 7. Distributed execution and durable ownership

![Distributed experiment execution](docs/graphics/jobs.svg)

The optional Pub/Sub publisher emits validated experiment JSON and a deterministic ID. Workers operate under bounded experiment limits, persist results before acknowledgement and surface failures for retry. Batch submission uses an explicitly approved, digest-pinned worker image and up to 16 seeds with maximum parallelism four. Batch workers publish to a separate result topic; Dataflow can ingest those records into BigQuery.

These components are optional paths, not a fully deployed distributed orchestration system. Configure least-privilege publisher, worker and analytics identities, dead-letter queues, bounded retries, IAM and billing quotas outside the optimizer.

![Durable job ownership and fencing](docs/graphics/fencing.svg)

Spanner JobLedger uses transactional leases and fencing. A reclaimed job receives a new ownership token; stale workers cannot complete the job under the old token. Cancelled jobs cannot mark completion, but compute that has already begun may continue. Evidence writes are content-addressed and idempotent; an orphan report can remain when the worker loses its completion lease. At-least-once delivery is not exactly-once computation. Global admission, orphan reconciliation, recovery drills and cancellation propagation are still required for a managed service.

### 8. Evidence graph, storage and agent tools

![Evidence and GraphRAG lineage](docs/graphics/evidence.svg)

A report ties together the original baseline, candidate, recommendation, holdout decision, evaluator identifier, configuration policy, seed, trace hashes and generation history. Canonical report hashing provides content identity. The local graph represents experiments, configurations, traces, generations and paired contrasts and returns bounded lexical context with provenance. Its scan is capped at 10,000 recent nodes. This is a graph-grounded lexical retrieval implementation, not a semantic embedding/ANN service.

![Persistence and analytics topology](docs/graphics/storage.svg)

SQLite WAL is the default local store; one API replica with persistent storage is the intended topology. Cloud Run local files are ephemeral, so use the documented Spanner-backed mode for durable evidence. AlloyDB provides full-text retrieval over an authorized database; BigQuery is an analytics destination, not the transaction authority. Each cloud adapter requires separately configured credentials and provisioned schema.

![Agent interoperability boundaries](docs/graphics/agents.svg)

The ADK agent is read-only and uses evidence context. MCP serves read-only local stdio tools. A2A supports a limited authenticated message/send operation rather than full protocol conformance. None of these agent tools grant cloud mutation privileges or automatic release authority. Keep operator-only job submission and staging procedures separate.

### 9. Security, reliability and governed release

![Authentication and authority boundaries](docs/graphics/identity.svg)

| Risk | Existing control | Production control still required |
|---|---|---|
| Untrusted model output | Typed integers / literal parser, no execution | Independent adversarial input tests |
| Unauthorized API use | Shared token or Google OIDC with subject allowlist | Private TLS gateway, scoped identities, rotation |
| Search resource exhaustion | Request/generation caps and process admission | Global budgets, rate limits, tenant quotas |
| Duplicate work | Content hashes, fenced job completion | End-to-end duplicate reconciliation |
| Stale or cancelled jobs | Transactional fencing | Lease-expiry chaos tests |
| Evidence alteration | SHA-256 identifiers and optional HMAC | External immutable audit and key management |
| Unsafe deployment | Recommendation-only output | Independently approved staging/canary/rollback |
| Sensitive telemetry | Operator-scoped reads | Data classification, minimization, retention review |

![Governed staging recommendation](docs/graphics/release.svg)

The staging proposal emits a review-only configuration patch. HMAC evidence integrity uses a shared secret and does not prove public non-repudiation. No automatic Cloud Deploy execution, IAM grant, resource mutation or production release is included. Review exact evidence, confirm target environment and rollback instructions, then make any external changes through the organization's separate authorized deployment process.

### 10. Deployment and operational runbook

![Reference deployment alternatives](docs/graphics/deployment.svg)

Choose a deployment topology deliberately:

| Environment | Persistence | Intended use |
|---|---|---|
| Local CLI / container | SQLite | Development and reproducible synthetic studies |
| GKE example | One replica and PVC | Controlled staging evaluation |
| Private Cloud Run | Spanner evidence option | Authenticated reference API with durable reports |
| Cloud Batch + Pub/Sub | External ledger and result topic | Bounded distributed experiments |

Use the original quick start above for offline operation. For optional features, install only the necessary extras and use an authorized staging project:

```bash
pip install -e '.[api,gcp,distributed,agents]'
# Separate environment recommended for Dataflow dependencies:
pip install -e '.[dataflow]'
# Optional accelerator microbenchmark:
pip install -e '.[accelerator]'
python -m unittest discover -s tests -v
```

For Cloud Run with durable evidence, follow [deployment instructions](deploy/cloudrun.md). For Dataflow and Batch, follow [advanced integration guide](docs/advanced.md). Set Google Application Default Credentials outside the repository; never commit tokens, service account JSON or workload traces containing sensitive data.

Operational checklist: provision least-privilege identities and storage; pin the container digest; verify schema and permissions; enforce private ingress and quotas; run synthetic and staging smoke tests; monitor admission failures, job leases, latency, error rates and spend; test restoration and stale-worker recovery; independently review evidence before any release.

### 11. Validation roadmap and credible performance reporting

![From synthetic research to production evidence](docs/graphics/validation.svg)

The current repository includes executable research logic, integration adapters and deployment examples. No production-grade certification, verified live cloud scale, or measured savings is claimed. To turn the project into a credible production demonstration:

1. Establish green CI and run isolated cloud SDK smoke tests.
2. Validate a native AlphaEvolve campaign from seed through acquisition, score submission and candidate import.
3. Calibrate the simulator against authorized workload traces; compare prediction errors and fixed/HPA baselines.
4. Measure real p50/p95/p99 latency, error rate, resource utilization and actual cost with independent trials.
5. Exercise duplicate delivery, lease expiration, stale fencing, recovery and backup restoration in staging.
6. Validate ADK/MCP/A2A interoperability, IAM boundaries, regional service availability and spend controls.
7. Review canary and rollback evidence independently before any operational adoption.

Report source revision, hardware, environment, sample size, workload distribution, baseline, units and confidence intervals. Use [verification gates](docs/roadmap.md) to track completion. Do not extrapolate synthetic scores to real infrastructure outcomes.

### 12. Animated architecture gallery

These original repository-local SVGs use declarative SVG motion; no JavaScript, external assets or remote rendering service. Each also has a static counterpart. GitHub viewer behavior can vary, so all essential labels and arrows remain visible even if animations do not play. The original animated GIF above is preserved.

![Animated CloudEvolution OS · Platform architecture](docs/animations/platform.svg)

![Animated Adaptive evolutionary configuration search](docs/animations/search.svg)

![Animated Evaluation data separation](docs/animations/holdout.svg)

![Animated AlphaEvolve interoperability](docs/animations/alphaevolve.svg)

![Animated Distributed experiment execution](docs/animations/jobs.svg)

![Animated Durable job ownership and fencing](docs/animations/fencing.svg)

![Animated Evidence and GraphRAG lineage](docs/animations/evidence.svg)

![Animated Governed staging recommendation](docs/animations/release.svg)

### 13. Static diagram index

- [CloudEvolution OS · Platform architecture](docs/graphics/platform.svg)
- [Six architectural planes](docs/graphics/planes.svg)
- [Adaptive evolutionary configuration search](docs/graphics/search.svg)
- [Evaluation data separation](docs/graphics/holdout.svg)
- [Workload simulation model](docs/graphics/simulator.svg)
- [Meta-evolution strategy selection](docs/graphics/meta.svg)
- [AlphaEvolve interoperability](docs/graphics/alphaevolve.svg)
- [Distributed experiment execution](docs/graphics/jobs.svg)
- [Durable job ownership and fencing](docs/graphics/fencing.svg)
- [Evidence and GraphRAG lineage](docs/graphics/evidence.svg)
- [Agent interoperability boundaries](docs/graphics/agents.svg)
- [Persistence and analytics topology](docs/graphics/storage.svg)
- [Authentication and authority boundaries](docs/graphics/identity.svg)
- [Reference deployment alternatives](docs/graphics/deployment.svg)
- [Trace replay and uncertainty](docs/graphics/replay.svg)
- [Governed staging recommendation](docs/graphics/release.svg)
- [From synthetic research to production evidence](docs/graphics/validation.svg)

For full implementation details, consult [system design](docs/architecture.md), [advanced architecture](docs/advanced.md), [integration guide](docs/integrations.md), [Cloud Run deployment](deploy/cloudrun.md), [security](SECURITY.md), and [verification roadmap](docs/roadmap.md). The extended atlas documents the existing v0.2 implementation and explicitly identified future work; it does not change runtime behavior.
