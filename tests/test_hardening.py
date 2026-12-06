import os,unittest
from unittest.mock import patch
from cloudevolution.alpha_eval import extract_config,evaluate_program
from cloudevolution.auth import authorized
from cloudevolution.core import Config
class Hardening(unittest.TestCase):
    def test_literal(self):
        self.assertEqual(extract_config('# EVOLVE-BLOCK-START\nCONFIG = {"replicas":2,"batch":8,"cache_pct":40}\n# EVOLVE-BLOCK-END'),Config(2,8,40))
        for x in ('import os','CONFIG = dict(replicas=2,batch=8,cache_pct=40)','CONFIG = {"replicas":2,"batch":8,"cache_pct":40}; print(1)','CONFIG = {"replicas":True,"batch":8,"cache_pct":40}'):
            with self.assertRaises(ValueError):
                extract_config(x)
    def test_evaluate(self):
        r=evaluate_program({"content":{"files":[{"content":'CONFIG = {"replicas":2,"batch":8,"cache_pct":40}'}]}},count=100)
        self.assertEqual(r["scope"],"training simulator only")
    def test_auth(self):
        with patch.dict(os.environ,{"CLOUDEVOLUTION_TOKEN":"a"*32,"CE_OIDC_AUDIENCE":""},clear=True):
            self.assertTrue(authorized("Bearer "+"a"*32))
            self.assertFalse(authorized("Bearer wrong"))
        with patch.dict(os.environ,{"CE_OIDC_AUDIENCE":"test","CLOUDEVOLUTION_TOKEN":"a"*32},clear=True):
            self.assertFalse(authorized("Bearer "+"a"*32))
