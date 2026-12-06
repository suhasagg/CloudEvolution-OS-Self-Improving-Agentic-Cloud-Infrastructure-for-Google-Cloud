"""Optional real Google Cloud adapters. No resource mutation permissions needed."""
import json
from datetime import datetime, timedelta, timezone
from .core import Config

def gemini_suggestions(project, location, model, baseline, policy, count=4):
    from google import genai
    from google.genai import types
    from dataclasses import asdict
    if not 1 <= count <= 8:
        raise ValueError("candidate budget")
    client = genai.Client(vertexai=True, project=project, location=location,
                          http_options=types.HttpOptions(timeout=30000))
    prompt = ("Suggest at most "+str(count)+" typed cloud simulator configurations. "
              "Return only JSON array of objects with replicas 1..16, batch 1..16, cache_pct 0..80; integers only. "
              "No commands or code. Baseline: "+json.dumps(asdict(baseline))+
              " Policy: "+json.dumps(asdict(policy)))
    response = client.models.generate_content(model=model,contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json",max_output_tokens=1024))
    raw = json.loads(response.text)
    if not isinstance(raw,list) or len(raw)>count:
        raise ValueError("invalid response")
    return tuple(Config(**x) for x in raw)

def read_metric(project, metric_type, minutes=15):
    """Read only; no synthetic conversion of live telemetry into simulator data."""
    from google.cloud import monitoring_v3
    if not 1 <= minutes <= 60 or not metric_type.startswith(("kubernetes.io/","compute.googleapis.com/","run.googleapis.com/")):
        raise ValueError("metric or time range not allowed")
    end = datetime.now(timezone.utc)
    interval = monitoring_v3.TimeInterval(start_time=end-timedelta(minutes=minutes),end_time=end)
    client = monitoring_v3.MetricServiceClient()
    request = monitoring_v3.ListTimeSeriesRequest(name=f"projects/{project}",
        filter=f'metric.type = "{metric_type}"',interval=interval,
        view=monitoring_v3.ListTimeSeriesRequest.TimeSeriesView.FULL)
    if '"' in metric_type or '\n' in metric_type:
        raise ValueError("invalid metric type")
    from itertools import islice
    return [monitoring_v3.TimeSeries.to_dict(s) for s in islice(client.list_time_series(request=request,timeout=30),100)]

def export_summary(project, table, experiment_id, report):
    """Explicit operator invocation only. Requires an existing BigQuery table."""
    from google.cloud import bigquery
    client = bigquery.Client(project=project)
    errors = client.insert_rows_json(table,[{"experiment_id":experiment_id,
        "evaluator":report["evaluator"],"holdout_passed":report["holdout_passed"],
        "payload":json.dumps(report)}],row_ids=[experiment_id])
    if errors:
        raise RuntimeError(str(errors))
