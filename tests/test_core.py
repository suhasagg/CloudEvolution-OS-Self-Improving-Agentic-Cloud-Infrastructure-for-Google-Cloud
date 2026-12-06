import unittest
import tempfile
from pathlib import Path
from cloudevolution.core import Config, Policy, evolve, workload, simulate, feasible, score
from cloudevolution.store import EvidenceStore

class EvolutionTests(unittest.TestCase):
    def test_invalid(self):
        for v in (0,17,True,2.5):
            with self.assertRaises(ValueError):
                Config(replicas=v)
        with self.assertRaises(ValueError):
            Policy(min_success=1.5)
    def test_repeatability(self):
        a=evolve(Config(),Policy(),42,3,300)
        self.assertEqual(a,evolve(Config(),Policy(),42,3,300))
        self.assertEqual(len(set(a["workload_hashes"].values())),3)
    def test_promotion(self):
        from cloudevolution.core import Metrics
        p=Policy()
        for seed in range(5):
            r=evolve(Config(),p,seed,3,300)
            if r["holdout_passed"]:
                a=Metrics(**r["candidate_test"])
                b=Metrics(**r["baseline_test"])
                self.assertTrue(feasible(a,p))
                self.assertTrue(not feasible(b,p) or score(a,p)<score(b,p)*(1-p.min_gain))
            else:
                self.assertEqual(r["baseline"],r["recommended"])
    def test_budget(self):
        with self.assertRaises(ValueError):
            evolve(Config(),Policy(),generations=31)
    def test_impossible_policy(self):
        r=evolve(Config(),Policy(p99_limit_ms=.001),42,2,100)
        self.assertFalse(r["holdout_passed"])
        self.assertEqual(r["recommended"],r["baseline"])
    def test_simulation(self):
        m=simulate(Config(),workload(1,100))
        self.assertGreater(m.cost,0)
        self.assertTrue(0<=m.success<=1)
        self.assertEqual(m.requests,100)
    def test_store(self):
        with tempfile.TemporaryDirectory() as d:
            s=EvidenceStore(Path(d)/"evidence.db")
            report=evolve(Config(),Policy(),42,1,100)
            k=s.save(report)
            self.assertEqual(k,s.save(report))
            self.assertEqual(report,s.get(k))
            with self.assertRaises(KeyError):
                s.get("missing")

if __name__=="__main__":
    unittest.main()
