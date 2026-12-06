"""Bounded meta-optimization over a fixed portfolio of search strategies."""
from dataclasses import asdict
from .core import Config, Policy, evolve, Metrics, score, feasible

PORTFOLIO=(("replica_first",(Config(2,4,0),Config(3,4,0))),
           ("batch_first",(Config(4,8,0),Config(4,12,0))),
           ("cache_first",(Config(4,4,40),Config(4,4,70))),
           ("balanced",(Config(3,8,40),Config(2,12,60))))
def meta_evolve(seed=42,count=300,generations=3):
    """Choose a strategy using discovery runs; assess it once on a fresh run."""
    p=Policy()
    trials=[]
    for name,suggestions in PORTFOLIO:
        reports=[evolve(Config(),p,seed+i*13,generations,count,suggestions) for i in range(3)]
        gains=[]
        for r in reports:
            b=Metrics(**r["baseline_test"])
            a=Metrics(**r["candidate_test"]) if r["holdout_passed"] else b
            gains.append(score(b,p)-score(a,p))
        trials.append({"strategy":name,"mean_gain":sum(gains)/len(gains),"gains":gains})
    winner=max(trials,key=lambda x:(x["mean_gain"],x["strategy"]))
    suggestions=dict(PORTFOLIO)[winner["strategy"]]
    final=evolve(Config(),p,seed+5000003,generations,count,suggestions)
    return {"strategy":winner["strategy"],"discovery":trials,"fresh_evaluation":final,
            "scope":"fixed portfolio optimization; no evaluator, authorization or executable modification"}
