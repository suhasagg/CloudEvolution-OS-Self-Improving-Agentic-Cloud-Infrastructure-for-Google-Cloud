"""Explicit operator-only cloud adapters; clients are injected for testability."""
import json, re, hashlib
from datetime import datetime, timezone
from .core import Config
from .graph import canonical

def resource(value):
    if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,511}",value) or ".." in value or "//" in value:
        raise ValueError("invalid resource")
    return value

class AlphaEvolve:
    """Discovery Engine v1alpha campaign lifecycle. Generated programs are never executed."""
    def __init__(self,parent,session=None):
        if not re.fullmatch(r"projects/[\w.-]+/locations/(global|us|eu)/collections/[\w.-]+/engines/[\w.-]+/sessions/[\w.-]+",parent):
            raise ValueError("invalid AlphaEvolve session")
        self.parent=parent
        loc=parent.split("/")[3]
        self.root="https://"+("" if loc=="global" else loc+"-")+"discoveryengine.googleapis.com/v1alpha/"
        if session is None:
            import google.auth
            from google.auth.transport.requests import AuthorizedSession
            credentials,_=google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
            session=AuthorizedSession(credentials)
        self.session=session
    def _request(self,method,path,**kw):
        r=self.session.request(method,self.root+path,timeout=30,**kw)
        r.raise_for_status()
        return {} if r.status_code==204 else r.json()
    def create(self,title,problem,model,max_programs=12,concurrency=2,approved=False):
        if not approved or not 2<=max_programs<=32 or not 1<=concurrency<=4:
            raise ValueError("explicit approval and bounded campaign required")
        return self._request("POST",self.parent+"/alphaEvolveExperiments",json={"config":{
            "title":title,"problemDescription":problem,"programLanguage":"python",
            "runSettings":{"maxPrograms":max_programs,"concurrency":concurrency,"maxDuration":"3600s","idleTimeout":"300s"},
            "generationSettings":{"models":[{"name":model,"weight":1.0}]}}})
    def _campaign(self,name):
        if not re.fullmatch(re.escape(self.parent)+r"/alphaEvolveExperiments/[\w.-]+",name):
            raise ValueError("campaign outside configured session")
        return name
    def get(self,name):
        return self._request("GET",self._campaign(name))
    def start(self,name,approved=False):
        if not approved:
            raise ValueError("operator approval required")
        return self._request("POST",self._campaign(name)+":start",json={"desiredProgramsCount":1})
    def programs(self,name):
        return self._request("GET",self._campaign(name)+"/alphaEvolvePrograms",params={"pageSize":20})
    def acquire(self,name,approved=False):
        if not approved:
            raise ValueError("operator approval required")
        return self._request("POST",self._campaign(name)+":acquirePrograms",json={"desiredProgramsCount":1})

def publish_experiment(client,topic,seed,generations,count,approved=False):
    if not approved or not 0<=seed<2**31 or not 1<=generations<=10 or not 100<=count<=5000:
        raise ValueError("approval and bounded job required")
    message=canonical({"seed":seed,"generations":generations,"count":count}).encode()
    job=hashlib.sha256(message).hexdigest()
    return job,client.publish(resource(topic),message,experiment_id=job).result(timeout=30)

def batch_job(client,project,region,job_id,image,service_account,topic,seeds,approved=False):
    """Submit fixed worker image with bounded task count. Never accepts arbitrary commands."""
    if not approved or not 1<=len(seeds)<=16 or any(type(s) is not int or not 0<=s<2**31 for s in seeds):
        raise ValueError("approval and bounded seeds required")
    if not re.fullmatch(r"[A-Za-z0-9./_-]+@sha256:[a-f0-9]{64}",image):
        raise ValueError("immutable container digest required")
    from google.cloud import batch_v1
    task=batch_v1.TaskSpec(runnables=[batch_v1.Runnable(container=batch_v1.Runnable.Container(
        image_uri=image,entrypoint="python",commands=["-m","cloudevolution.worker","batch"]))],
        compute_resource=batch_v1.ComputeResource(cpu_milli=1000,memory_mib=512),
        max_run_duration="600s",max_retry_count=1,
        environment=batch_v1.Environment(variables={"CE_SEEDS":json.dumps(seeds),"CE_TOPIC":resource(topic)}))
    job=batch_v1.Job(task_groups=[batch_v1.TaskGroup(task_spec=task,task_count=len(seeds),parallelism=min(4,len(seeds)))],
        allocation_policy=batch_v1.AllocationPolicy(service_account=batch_v1.ServiceAccount(email=service_account)),
        logs_policy=batch_v1.LogsPolicy(destination=batch_v1.LogsPolicy.Destination.CLOUD_LOGGING))
    return client.create_job(parent=f"projects/{resource(project)}/locations/{resource(region)}",job_id=resource(job_id),job=job,timeout=30)

class SpannerEvidence:
    def __init__(self,database):
        self.database=database
    def save(self,report):
        payload=canonical(report)
        ident=hashlib.sha256(payload.encode()).hexdigest()
        def write(tx):
            existing=list(tx.execute_sql("SELECT payload FROM Evidence WHERE id=@id",params={"id":ident},
                param_types={"id":__import__("google.cloud.spanner_v1",fromlist=["param_types"]).param_types.STRING}))
            if existing:
                if existing[0][0]!=payload:
                    raise ValueError("evidence collision")
                return
            tx.insert(table="Evidence",columns=("id","payload"),values=[(ident,payload)])
        self.database.run_in_transaction(write)
        return ident

def alloydb_ingest(conn,report):
    """Existing AlloyDB PostgreSQL database; parameterized immutable evidence insert."""
    payload=canonical(report)
    ident=hashlib.sha256(payload.encode()).hexdigest()
    with conn.cursor() as cur:
        cur.execute("INSERT INTO evidence(id,payload) VALUES (%s,%s::jsonb) ON CONFLICT (id) DO NOTHING",(ident,payload))
    conn.commit()
    return ident

def alloydb_search(conn,query,limit=10):
    if not 1<=len(query)<=500 or not 1<=limit<=20:
        raise ValueError("search budget")
    with conn.cursor() as cur:
        cur.execute("SELECT id,payload FROM evidence WHERE to_tsvector('simple',payload::text) @@ plainto_tsquery('simple',%s) ORDER BY id LIMIT %s",(query,limit))
        return [{"id":i,"payload":p} for i,p in cur.fetchall()]
