"""Evaluate only a literal configuration from AlphaEvolve; never execute generated code."""
import ast, math, re
from dataclasses import asdict
from .core import Config, Policy, workload, simulate, score, feasible

def extract_config(source):
    if not isinstance(source,str) or len(source)>4096:
        raise ValueError("source budget")
    tree=ast.parse(source)
    if len(tree.body)!=1 or not isinstance(tree.body[0],ast.Assign):
        raise ValueError("only CONFIG assignment permitted")
    node=tree.body[0]
    if len(node.targets)!=1 or not isinstance(node.targets[0],ast.Name) or node.targets[0].id!="CONFIG":
        raise ValueError("only CONFIG assignment permitted")
    if not isinstance(node.value,ast.Dict) or len(node.value.keys)!=3:
        raise ValueError("literal dictionary required")
    if any(not isinstance(k,ast.Constant) or not isinstance(v,ast.Constant) for k,v in zip(node.value.keys,node.value.values)):
        raise ValueError("literal fields required")
    keys=[k.value for k in node.value.keys]
    if set(keys)!={"replicas","batch","cache_pct"}:
        raise ValueError("invalid fields")
    return Config(**{k.value:v.value for k,v in zip(node.value.keys,node.value.values)})

def evaluate_program(program,seed=100,count=1000):
    files=program["content"]["files"]
    if not isinstance(files,list) or len(files)!=1:
        raise ValueError("exactly one candidate file required")
    c=extract_config(files[0]["content"])
    p=Policy()
    m=simulate(c,workload(seed,count))
    return {"score":-score(m,p) if feasible(m,p) else -1000-score(m,p),
            "metrics":asdict(m),"config":asdict(c),"scope":"training simulator only"}

def submit(client,campaign,program,approved=False):
    if not approved:
        raise ValueError("operator approval required")
    name=program["name"]
    parent=client._campaign(campaign)
    if not re.fullmatch(re.escape(parent)+r"/alphaEvolvePrograms/[\w.-]+",name):
        raise ValueError("program outside campaign")
    token=program["lockToken"]
    if not isinstance(token,str) or not 1<=len(token)<=2048:
        raise ValueError("invalid lock")
    try:
        value=evaluate_program(program)["score"]
        note="Training simulator only; candidate requires independent holdout."
    except (ValueError,TypeError,KeyError,SyntaxError):
        value=-1000000.
        note="Rejected: candidate not a valid literal configuration."
    if not math.isfinite(value):
        raise ValueError("nonfinite score")
    return client._request("POST",parent+":submitProgramsEvaluations",json={"evaluationSubmissions":[{
        "lockToken":token,"program":name,"evaluation":{"scores":{"scores":[{"metric":"configuration_score","score":value}]},
        "insights":{"insights":[{"label":"scope","text":note}]}}}]})
