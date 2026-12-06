# Google Cloud integration matrix

| Service | Status | Notes |
|---|---|---|
| Gemini via Google Gen AI SDK | Adapter implemented; live untested | Typed candidate proposal via ADC and explicit model |
| Cloud Monitoring | Read-only adapter; live untested | Fetch up to 100 time series; operator controls metric and project |
| BigQuery | Explicit export adapter; live untested | Existing table with experiment_id STRING, evaluator STRING, holdout_passed BOOL, payload STRING |
| GKE | Example deployment manifest; not applied | Single replica; PVC; authenticated API |
| AlphaEvolve | REST create/start/get/list/acquire/submit | Literal CONFIG evaluation; native seeding and live validation pending |
| ADK / A2A / MCP | Implemented interfaces | Read-only ADK, stdio MCP, limited A2A |
| Agent Platform / Cloud Assist | Partial | Deployable ADK agent; direct platform deployment and Cloud Assist pending |
| Cloud Batch / TPU / Ray | Partial | Batch adapter; JAX microbenchmark; Ray pending |
| Spanner / AlloyDB / GraphRAG | Implemented adapters | Durable evidence, fenced jobs, full-text search and local graph |
| Pub/Sub / Dataflow / Cloud Run | Implemented adapters and deployment guide | Live unverified |
| Cloud Deploy / SCC | Design targets | Not implemented |

## Gemini
Install optional dependencies, enable appropriate API, configure Application Default Credentials and use an available model identifier:
```sh
python -m pip install -e '.[gcp]'
gcloud auth application-default login
cloudevolution run --project YOUR_PROJECT --location global --model YOUR_MODEL
```
Explicit model invocation may incur charges. Model responses are validated and never executed as source code.

## AlphaEvolve interoperability
Use an independently configured AlphaEvolve campaign to optimize an explicitly scoped evaluator or typed configuration. Export its results to candidates.json:
```json
[{"replicas":3,"batch":8,"cache_pct":40}]
```
Then run `cloudevolution run --candidates candidates.json`. No AlphaEvolve API request is made by this import. See [official API reference](https://docs.cloud.google.com/gemini/enterprise/docs/alphaevolve/reference-guide/api-reference) and [official guide](https://docs.cloud.google.com/gemini/enterprise/docs/alphaevolve/developer-guide/use-alphaevolve).

## Telemetry
```python
from cloudevolution.gcp import read_metric
series = read_metric("YOUR_PROJECT", "kubernetes.io/container/cpu/core_usage_time", 15)
```
Requires Monitoring Viewer and actual metric availability. Data is returned for operator inspection, not silently transformed into synthetic performance results.
