"""Spanner-backed evidence and fenced at-least-once job leases."""
import hashlib,json,uuid
from datetime import datetime,timezone,timedelta
from .cloud_services import SpannerEvidence

def params_type():
    from google.cloud.spanner_v1 import param_types
    return param_types

class DurableEvidence(SpannerEvidence):
    def get(self,key):
        with self.database.snapshot() as snap:
            rows=list(snap.execute_sql("SELECT payload FROM Evidence WHERE id=@id",params={"id":key},
                                       param_types={"id":params_type().STRING}))
        if not rows:
            raise KeyError(key)
        payload=rows[0][0]
        if hashlib.sha256(payload.encode()).hexdigest()!=key:
            raise ValueError("evidence integrity error")
        return json.loads(payload)

class JobLedger:
    def __init__(self,database,lease_seconds=600):
        if not 60<=lease_seconds<=1800:
            raise ValueError("lease budget")
        self.db=database
        self.seconds=lease_seconds
    def claim(self,job_id):
        token=uuid.uuid4().hex
        def transact(tx):
            rows=list(tx.execute_sql("SELECT state, expires FROM Jobs WHERE id=@id",params={"id":job_id},
                                      param_types={"id":params_type().STRING}))
            now=datetime.now(timezone.utc)
            expires=now+timedelta(seconds=self.seconds)
            if rows:
                state,until=rows[0]
                if state in ("DONE","CANCELLED"):
                    return state.lower(),None
                if until>now:
                    return "busy",None
                tx.update("Jobs",("id","state","token","expires"),[(job_id,"RUNNING",token,expires)])
            else:
                tx.insert("Jobs",("id","state","token","expires"),[(job_id,"RUNNING",token,expires)])
            return "claimed",token
        return self.db.run_in_transaction(transact)
    def finish(self,job_id,token,evidence_id):
        def transact(tx):
            rows=list(tx.execute_sql("SELECT state, token, expires FROM Jobs WHERE id=@id",params={"id":job_id},
                                      param_types={"id":params_type().STRING}))
            if not rows or rows[0][0]!="RUNNING" or rows[0][1]!=token or rows[0][2]<=datetime.now(timezone.utc):
                return False
            tx.update("Jobs",("id","state","evidence_id"),[(job_id,"DONE",evidence_id)])
            return True
        return self.db.run_in_transaction(transact)
    def cancel(self,job_id,approved=False):
        if not approved:
            raise ValueError("operator approval required")
        def transact(tx):
            rows=list(tx.execute_sql("SELECT state FROM Jobs WHERE id=@id",params={"id":job_id},param_types={"id":params_type().STRING}))
            if not rows or rows[0][0]=="DONE":
                return False
            tx.update("Jobs",("id","state"),[(job_id,"CANCELLED")])
            return True
        return self.db.run_in_transaction(transact)

def database_from_env():
    import os
    from google.cloud import spanner
    return spanner.Client(project=os.environ["CE_SPANNER_PROJECT"]).instance(os.environ["CE_SPANNER_INSTANCE"]).database(os.environ["CE_SPANNER_DATABASE"])
