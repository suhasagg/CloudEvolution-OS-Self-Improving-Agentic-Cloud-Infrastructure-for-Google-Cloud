"""Optional API; authenticated, bounded and recommendation-only."""
import os
import secrets
from fastapi import FastAPI, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from .core import Config, Policy, evolve
from .store import EvidenceStore
from threading import BoundedSemaphore

app=FastAPI(title="CloudEvolution OS",version="0.1.0")
slots=BoundedSemaphore(2)

def authorize(authorization: str=Header(default="")):
    token=os.environ.get("CLOUDEVOLUTION_TOKEN","")
    if len(token)<32 or not secrets.compare_digest(authorization.encode(),("Bearer "+token).encode()):
        raise HTTPException(401,"Unauthorized")

class Experiment(BaseModel):
    seed: int=Field(default=42,ge=0,le=2**31-1)
    generations: int=Field(default=5,ge=1,le=10)
    count: int=Field(default=1000,ge=100,le=5000)

def store():
    return EvidenceStore(os.getenv("CLOUDEVOLUTION_DB","evidence.db"))

@app.get("/healthz")
def health():
    return {"status":"ok","mode":"recommendation_only"}

@app.post("/v1/experiments",dependencies=[Depends(authorize)])
def run(request: Experiment):
    if not slots.acquire(blocking=False):
        raise HTTPException(429,"Experiment capacity reached")
    try:
        report=evolve(Config(),Policy(),request.seed,request.generations,request.count)
        return {"id":store().save(report),**report}
    finally:
        slots.release()

@app.get("/v1/experiments/{experiment_id}",dependencies=[Depends(authorize)])
def get(experiment_id: str):
    if len(experiment_id)!=64 or any(c not in "0123456789abcdef" for c in experiment_id):
        raise HTTPException(404,"Not found")
    try:
        return store().get(experiment_id)
    except KeyError:
        raise HTTPException(404,"Not found")
