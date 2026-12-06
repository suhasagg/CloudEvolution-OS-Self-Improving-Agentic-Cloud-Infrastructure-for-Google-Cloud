# CloudEvolution OS
### Self-Improving Agentic Cloud Infrastructure for Google Cloud

![Architecture](docs/architecture.svg)

**Bounded evolutionary search for cloud configurations, reproducible experiments, independent holdout evaluation, and evidence-driven recommendations.**

Independent engineering project, not an official Google product. This is a runnable reference implementation, not a certified production service. The default evaluator is synthetic; Google Cloud adapters require credentials and have not been exercised against live resources.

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
