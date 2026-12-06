# Advanced implementation v0.2

```mermaid
flowchart LR
    O[Authorized operator] --> S[Bounded search]
    S --> E[Trace replay and independent holdout]
    E --> G[Evidence graph]
    G --> A[ADK and MCP read tools]
    G --> Q[A2A message endpoint]
    O --> P[Pub/Sub jobs]
    P --> W[Bounded worker]
    O --> B[Cloud Batch jobs]
    B --> R[Result topic]
    R --> D[Dataflow]
    D --> V[BigQuery]
    W --> X[Evidence persistence]
    E --> H[Signed review proposal]
    O --> Z[AlphaEvolve campaign API]
```

## Meta-evolution
Run `python -c 'from cloudevolution.meta import meta_evolve; import json; print(json.dumps(meta_evolve(),indent=2))'`. Four fixed strategy portfolios compete over three discovery runs; one is assessed on a new seed. This learns strategy selection without changing source, policy, permissions or evaluator. A fresh evaluation does not prove indefinite gains.

## Trace replay
Import CSV columns arrival,work,cacheable,deadline (seconds, cacheable 0/1). Supply three or more distinct, independently collected traces to paired_replay; the result includes bootstrap intervals and evidence IDs. The simulator must be calibrated against measured staging workloads before interpreting cost or latency.

## Evidence GraphRAG
Use EvidenceGraph.ingest(report) and context(query). Lexical retrieval links experiments, configurations, generation lineage, traces and paired contrasts; grounded context is exposed through ADK, MCP and A2A. It is not a vector embedding implementation; causal claims are limited to controlled simulator contrasts. The local scan is capped at 10,000 recent nodes.

## Google Cloud services
Install `pip install -e '.[gcp,distributed,agents,api]'`. Use dedicated credentials and a staging project. All mutating cloud methods require explicit operator approval; no agent invokes them. Native AlphaEvolve REST client uses Discovery Engine v1alpha session resources and supports create/start/get/list/acquire. Literal-only AST parsing and evaluation submission are implemented in alpha_eval.py. Campaign seeding and live validation remain pending; generated programs are never executed. See [AlphaEvolve reference](https://docs.cloud.google.com/gemini/enterprise/docs/alphaevolve/reference-guide/api-reference).

* Pub/Sub: publish_experiment sends validated JSON and a deterministic ID; subscriber handles bounded jobs and acknowledges after persistence. Configure dead-letter topic and retry policy; SQLite deduplication does not prevent duplicate computation.
* Batch: batch_job submits fixed digest-pinned worker images and up to 16 seeds, maximum parallelism four. Build the Docker image with distributed dependencies; worker publishes reports to a distinct result topic.
* Spanner: apply deploy/spanner.sql and pass an authenticated database to SpannerEvidence. Transactional inserts are idempotent by content hash. JobLedger provides transactional lease claims, fencing and cancellation of completion; cancellation does not interrupt active compute.
* AlloyDB: apply deploy/alloydb.sql and pass an authenticated psycopg connection. Full-text search and idempotent report ingestion are implemented; vector ANN is pending.
* Dataflow: install dataflow extra, use `python -m cloudevolution.dataflow --input-topic projects/P/topics/results --output-table P:D.T --runner DataflowRunner --project P --region REGION --temp_location gs://BUCKET/tmp`. Table must exist; deduplicate by experiment_id. Invalid reports are discarded; production should route them to a dead-letter sink.
* Cloud Run: use the existing OCI API image with port 8080, private ingress and authenticated invocation; local SQLite on Cloud Run is ephemeral. Set CE_SPANNER_PROJECT, CE_SPANNER_INSTANCE and CE_SPANNER_DATABASE to select Spanner-backed evidence; see deploy/cloudrun.md.
* ADK: build_adk(model) returns a real ADK Agent with a read-only tool. Use the supported ADK deployment workflow for Agent Runtime; no live deployment claimed.
* MCP: run cloudevolution-mcp over stdio with CE_GRAPH_DB set. A2A: run uvicorn cloudevolution.a2a_api:app --port 8081, with a shared token and CE_A2A_URL. Implements a limited v0.3 read-only message/send subset, not full conformance.
* Accelerator: install JAX for your actual accelerator and run benchmark(). It identifies CPU/GPU/TPU backend and measures synchronized matrix multiplication. No GPU or TPU was allocated or tested by this commit.
* Staging release: proposal() validates evidence and emits a patch for human review. sign_evidence() is HMAC integrity, not public-key attestation. No automatic release, Cloud Deploy execution, or IAM changes.

## Failure handling and limits
Authentication errors fail closed; cloud clients surface errors and timeout; POST requests are not blindly retried. Use bounded budgets, separate publisher and worker identities, private networking and quotas. Do not give agent tools cloud mutation credentials. Distributed jobs are at-least-once; global quotas, signed external audit records, restore drills and independently verified canary rollback remain production gates.

## Durable job execution and identity
Use subscriber(subscription, DurableEvidence(db), JobLedger(db)) after applying the Spanner schema. Claim returns a fencing token; stale or cancelled jobs cannot mark completion. Evidence may remain as an orphan if completion loses its lease. Cancellation does not kill a running simulation. Configure Pub/Sub retries and dead-letter handling, quotas and observability.
Set CE_OIDC_AUDIENCE and CE_OIDC_SUBJECTS for Google-issued OIDC. Shared-token fallback is disabled when OIDC is enabled. Deploy behind a private authenticated gateway.
## AlphaEvolve evaluator
Seed a campaign independently with a one-file literal CONFIG candidate, no executable statements. For acquired programs, call alpha_eval.submit(client, campaign_name, program, approved=True). It accepts only three literal configuration fields, evaluates a fixed synthetic training trace and submits a score using the lock token. Import selected configurations into an independent holdout experiment.
