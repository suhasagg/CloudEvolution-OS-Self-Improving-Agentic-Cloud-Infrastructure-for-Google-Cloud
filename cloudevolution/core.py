"""Deterministic workload simulator and guarded configuration optimization."""
from dataclasses import dataclass, asdict
import hashlib
import json
import math
import random
from concurrent.futures import ThreadPoolExecutor

@dataclass(frozen=True, slots=True)
class Config:
    replicas: int = 4
    batch: int = 4
    cache_pct: int = 0

    def __post_init__(self):
        for name, low, high in (("replicas", 1, 16), ("batch", 1, 16), ("cache_pct", 0, 80)):
            value = getattr(self, name)
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"{name} must be an integer in [{low}, {high}]")

@dataclass(frozen=True, slots=True)
class Policy:
    p99_limit_ms: float = 1500
    min_success: float = .99
    max_cost: float = 150
    min_gain: float = .005

    def __post_init__(self):
        if not all(math.isfinite(x) for x in (self.p99_limit_ms, self.min_success, self.max_cost, self.min_gain)):
            raise ValueError("non-finite policy")
        if not (0 < self.p99_limit_ms and 0 < self.min_success <= 1 and 0 < self.max_cost and 0 <= self.min_gain < 1):
            raise ValueError("invalid policy")

@dataclass(frozen=True, slots=True)
class Request:
    arrival: float
    work: float
    cacheable: bool
    deadline: float

@dataclass(frozen=True, slots=True)
class Metrics:
    p99_ms: float
    success: float
    cost: float
    requests: int

def workload(seed: int, count: int = 1000, rate: float = 24):
    if type(count) is not int or not 1 <= count <= 100000 or not math.isfinite(rate) or not 0 < rate <= 10000:
        raise ValueError("invalid workload")
    rng = random.Random(seed)
    arrival = 0.
    rows = []
    for i in range(count):
        arrival += rng.expovariate(rate * (1.8 if i % 200 < 50 else .8))
        rows.append(Request(arrival, rng.uniform(.025, .16), rng.random() < .65, 1.5))
    return tuple(rows)

def digest(rows):
    return hashlib.sha256(json.dumps([asdict(r) for r in rows], sort_keys=True).encode()).hexdigest()

def simulate(c: Config, rows: tuple[Request, ...]) -> Metrics:
    """Discrete event approximation; cost units are synthetic, not cloud dollars."""
    import heapq
    if not rows:
        raise ValueError("empty workload")
    available = [0.] * c.replicas
    heapq.heapify(available)
    latencies = []
    success = 0
    end = 0.
    for i, r in enumerate(rows):
        if r.cacheable and ((i * 7919) % 100) < c.cache_pct:
            finish = r.arrival + .008
        else:
            start = max(heapq.heappop(available), r.arrival)
            # Throughput benefit and batching overhead are deliberately explicit assumptions.
            finish = start + r.work / (1 + .10 * (c.batch - 1)) + .002 * (c.batch - 1)
            heapq.heappush(available, finish)
        delay = finish - r.arrival
        latencies.append(delay * 1000)
        success += delay <= r.deadline
        end = max(end, finish)
    p99 = sorted(latencies)[math.ceil(.99 * len(latencies)) - 1]
    cost = c.replicas * end * .10 + c.cache_pct * end * .0015
    return Metrics(p99, success / len(rows), cost, len(rows))

def feasible(m: Metrics, p: Policy):
    return m.p99_ms <= p.p99_limit_ms and m.success >= p.min_success and m.cost <= p.max_cost

def score(m: Metrics, p: Policy):
    return m.cost / p.max_cost + .25 * m.p99_ms / p.p99_limit_ms + 2 * (1 - m.success)

def neighbors(c: Config, rng, step=1):
    values = asdict(c)
    for key, high, delta in (("replicas",16,step),("batch",16,step),("cache_pct",80,10*step)):
        for sign in (-1,1):
            v = dict(values)
            v[key] = max(0 if key == "cache_pct" else 1, min(high, v[key]+sign*delta))
            yield Config(**v)
    yield Config(rng.randint(1,16),rng.randint(1,16),rng.randrange(0,81,10))

def evolve(start: Config, policy: Policy, seed: int = 42, generations: int = 5,
           count: int = 1000, suggestions: tuple[Config,...] = ()):
    """Optimize typed parameters only. Never execute generated code or deploy resources."""
    if type(generations) is not int or not 1 <= generations <= 30 or not 100 <= count <= 20000:
        raise ValueError("experiment budget exceeded")
    if len(suggestions) > 8:
        raise ValueError("too many suggestions")
    train = workload(seed, count)
    validation = workload(seed + 1000003, count, 27)
    test = workload(seed + 2000003, count, 29)
    rng = random.Random(seed)
    current = start
    history = []
    step = 1
    seen = set()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for generation in range(generations):
            options = set(neighbors(current, rng, step)) | {current}
            if generation == 0:
                options.update(suggestions)
            options = sorted(options, key=lambda c: (c.replicas,c.batch,c.cache_pct))
            measurements = list(pool.map(lambda c: simulate(c, train), options))
            seen.update(options)
            ranked = sorted(zip(options, measurements), key=lambda x: (not feasible(x[1],policy),score(x[1],policy)))
            baseline = simulate(current, validation)
            candidate = next((c for c,m in ranked if c != current and feasible(m,policy)), current)
            measured = simulate(candidate, validation)
            accepted = candidate != current and feasible(measured,policy) and (
                not feasible(baseline,policy) or score(measured,policy) < score(baseline,policy)*(1-policy.min_gain))
            history.append({"generation": generation+1, "incumbent": asdict(current),
                            "candidate": asdict(candidate), "validation": asdict(measured),
                            "accepted_in_search": accepted, "step":step})
            if accepted:
                current = candidate
                step = 1
            else:
                step = min(3, step+1)
    before, after = simulate(start,test), simulate(current,test)
    # Final untouched holdout. No retry or selection against this test inside a run.
    passed = current != start and feasible(after,policy) and (
        not feasible(before,policy) or score(after,policy) < score(before,policy)*(1-policy.min_gain))
    return {"schema_version":1,"seed":seed,"policy":asdict(policy),"baseline":asdict(start),
            "candidate":asdict(current),"recommended":asdict(current if passed else start),
            "holdout_passed":passed,"baseline_test":asdict(before),"candidate_test":asdict(after),
            "workload_hashes":{"train":digest(train),"validation":digest(validation),"test":digest(test)},
            "evaluated_distinct":len(seen),"history":history,
            "evaluator":"synthetic-simulator-v1","scope":"recommendation_only"}
