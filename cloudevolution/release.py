"""Generate a reviewable staging proposal. Never apply changes or approve itself."""
import hmac,hashlib
from .graph import canonical
from .core import Config, Metrics, Policy, feasible, score

def proposal(report,namespace,deployment,container):
    import re
    if namespace not in ("staging","cloudevolution-staging") or any(not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}",x) for x in (deployment,container)):
        raise ValueError("staging targets only")
    p=Policy(**report["policy"])
    before,after=Metrics(**report["baseline_test"]),Metrics(**report["candidate_test"])
    if not report["holdout_passed"] or not feasible(after,p) or (feasible(before,p) and score(after,p)>=score(before,p)*(1-p.min_gain)):
        raise ValueError("no passing recommendation")
    c=Config(**report["recommended"])
    if report["candidate"]!=report["recommended"]:
        raise ValueError("candidate mismatch")
    return {"scope":"review_only","namespace":namespace,"deployment":deployment,
            "patch":{"spec":{"replicas":c.replicas,"template":{"spec":{"containers":[{"name":container,
                "env":[{"name":"BATCH_SIZE","value":str(c.batch)},{"name":"CACHE_PCT","value":str(c.cache_pct)}]}]}}}},
            "requires":["independent evidence review","live SLO baseline","staging canary","operator authorization","rollback plan"]}
def sign_evidence(report,secret):
    if len(secret)<32:
        raise ValueError("32 byte minimum")
    return hmac.new(secret,canonical(report).encode(),hashlib.sha256).hexdigest()
def verify_evidence(report,secret,signature):
    return hmac.compare_digest(sign_evidence(report,secret),signature)
