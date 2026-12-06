import unittest, tempfile, json
from pathlib import Path
from cloudevolution.core import Config,Policy,evolve,workload
from cloudevolution.graph import EvidenceGraph
from cloudevolution.trace import paired_replay
from cloudevolution.meta import meta_evolve
from cloudevolution.release import sign_evidence,verify_evidence,proposal
from cloudevolution.worker import handle
from cloudevolution.store import EvidenceStore
from cloudevolution.cloud_services import AlphaEvolve

class Advanced(unittest.TestCase):
    def test_graph(self):
        with tempfile.TemporaryDirectory() as d:
            g=EvidenceGraph(Path(d)/"graph.db")
            r=evolve(Config(),Policy(),42,2,100)
            self.assertEqual(g.ingest(r),g.ingest(r))
            self.assertTrue(g.retrieve("experiment"))
    def test_replay(self):
        t=[workload(x,100) for x in range(3)]
        r=paired_replay(Config(),Config(),Policy(),t)
        self.assertFalse(r["recommendation"])
        with self.assertRaises(ValueError):
            paired_replay(Config(),Config(),Policy(),[t[0]]*3)
    def test_meta(self):
        r=meta_evolve(count=100,generations=1)
        self.assertEqual(len(r["discovery"]),4)
        self.assertEqual(r["fresh_evaluation"]["scope"],"recommendation_only")
    def test_worker(self):
        with tempfile.TemporaryDirectory() as d:
            s=EvidenceStore(Path(d)/"e.db")
            msg=b'{"seed":42,"generations":1,"count":100}'
            self.assertEqual(handle(msg,s)["id"],handle(msg,s)["id"])
            with self.assertRaises(ValueError):
                handle(b'{"seed":42,"generations":100,"count":100}',s)
    def test_signature(self):
        r={"a":1}
        sig=sign_evidence(r,b"x"*32)
        self.assertTrue(verify_evidence(r,b"x"*32,sig))
        self.assertFalse(verify_evidence({"a":2},b"x"*32,sig))
    def test_staging(self):
        with self.assertRaises(ValueError):
            proposal(evolve(Config(),Policy(),42,1,100),"production","api","api")
    def test_alpha(self):
        class Reply:
            status_code=200
            def raise_for_status(self): pass
            def json(self): return {"state":"CREATED"}
        class Session:
            def request(self,method,url,**kw):
                self.url=url
                self.kw=kw
                return Reply()
        s=Session()
        a=AlphaEvolve("projects/p/locations/global/collections/c/engines/e/sessions/s",s)
        with self.assertRaises(ValueError):
            a.create("test","test","model")
        self.assertEqual(a.create("test","test","model",approved=True)["state"],"CREATED")
        self.assertTrue(s.url.endswith("/alphaEvolveExperiments"))
        self.assertEqual(s.kw["json"]["config"]["runSettings"]["maxPrograms"],12)

if __name__=="__main__":
    unittest.main()
