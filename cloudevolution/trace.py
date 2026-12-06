"""Authorized trace replay and paired evaluation; no production changes."""
import csv, math, random, statistics
from dataclasses import asdict
from .core import Request, Config, Policy, simulate, score, feasible, digest

def load_trace(path):
    rows=[]
    with open(path, encoding="utf-8", newline="") as stream:
        reader=csv.DictReader(stream)
        if reader.fieldnames != ["arrival","work","cacheable","deadline"]:
            raise ValueError("invalid trace columns")
        for row in reader:
            if len(rows)>=100000 or row["cacheable"] not in ("0","1"):
                raise ValueError("invalid or oversized trace")
            a,w,d=map(float,(row["arrival"],row["work"],row["deadline"]))
            if not all(math.isfinite(x) for x in (a,w,d)) or a<0 or not 0<w<=60 or not 0<d<=600 or (rows and a<rows[-1].arrival):
                raise ValueError("invalid trace values")
            rows.append(Request(a,w,row["cacheable"]=="1",d))
    if len(rows)<100:
        raise ValueError("trace requires at least 100 rows")
    return tuple(rows)

def paired_replay(baseline: Config, candidate: Config, policy: Policy, traces):
    """Each trace is an independent replay unit; confidence interval is across traces."""
    if not 3<=len(traces)<=30 or len({digest(t) for t in traces})!=len(traces):
        raise ValueError("3–30 distinct traces required")
    records=[]
    for t in traces:
        b,c=simulate(baseline,t),simulate(candidate,t)
        records.append({"trace":digest(t),"baseline":asdict(b),"candidate":asdict(c),
                        "gain":score(b,policy)-score(c,policy),"feasible":feasible(c,policy)})
    gains=[x["gain"] for x in records]
    rng=random.Random(7)
    draws=sorted(statistics.mean(rng.choices(gains,k=len(gains))) for _ in range(1000))
    low,high=draws[25],draws[974]
    return {"kind":"paired_trace_simulation","records":records,"mean_gain":statistics.mean(gains),
            "bootstrap_95":[low,high],"recommendation":low>0 and all(x["feasible"] for x in records),
            "limitations":"Trace replay is a model; bootstrap assumes independent representative traces."}
