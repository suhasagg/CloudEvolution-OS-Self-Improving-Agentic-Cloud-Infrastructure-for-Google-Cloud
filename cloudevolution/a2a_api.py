"""Minimal A2A JSON-RPC v0.3 read-only message/send server."""
import os, secrets, uuid
from fastapi import FastAPI, Request, HTTPException
from .agents import evidence_search
app=FastAPI(title="CloudEvolution A2A")
@app.get("/.well-known/agent-card.json")
def card():
    return {"protocolVersion":"0.3.0","name":"CloudEvolution Evidence","description":"Read-only evidence search",
            "url":os.environ.get("CE_A2A_URL","http://localhost:8081/"),"version":"0.2.0",
            "capabilities":{"streaming":False,"pushNotifications":False},"defaultInputModes":["text/plain"],
            "defaultOutputModes":["application/json"],"skills":[{"id":"evidence","name":"Evidence search",
             "description":"Retrieve optimization evidence","tags":["cloud","evidence"]}]}
@app.post("/")
async def rpc(request: Request):
    token=os.environ.get("CLOUDEVOLUTION_TOKEN","")
    if len(token)<32 or not secrets.compare_digest(request.headers.get("authorization","").encode(),("Bearer "+token).encode()):
        raise HTTPException(401,"Unauthorized")
    raw=await request.body()
    if len(raw)>16384:
        raise HTTPException(413,"Message too large")
    import json
    try:
        body=json.loads(raw)
        ident=body.get("id")
        if body.get("jsonrpc")!="2.0" or body.get("method")!="message/send":
            return {"jsonrpc":"2.0","id":ident,"error":{"code":-32601,"message":"Method not supported"}}
        msg=body["params"]["message"]
        if msg["role"]!="user" or len(msg["parts"])!=1 or msg["parts"][0]["kind"]!="text":
            raise ValueError("invalid message")
        data=evidence_search(msg["parts"][0]["text"])
    except (ValueError,KeyError,TypeError,AttributeError):
        return {"jsonrpc":"2.0","id":None,"error":{"code":-32602,"message":"Invalid parameters"}}
    return {"jsonrpc":"2.0","id":ident,"result":{"kind":"message","messageId":str(uuid.uuid4()),
        "role":"agent","parts":[{"kind":"data","data":data}]}}
