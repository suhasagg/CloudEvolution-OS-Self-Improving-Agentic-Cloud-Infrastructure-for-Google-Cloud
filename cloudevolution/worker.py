"""Pub/Sub and Cloud Batch worker entrypoints; output is immutable evidence."""
import json, os, sys
from .core import Config, Policy, evolve
from .store import EvidenceStore
from .graph import canonical

def handle(data,store):
    if len(data)>4096:
        raise ValueError("oversized message")
    value=json.loads(data)
    if set(value)!={"seed","generations","count"} or any(type(v) is not int for v in value.values()):
        raise ValueError("invalid job")
    seed,g,c=(value[k] for k in ("seed","generations","count"))
    if not 0<=seed<2**31 or not 1<=g<=10 or not 100<=c<=5000:
        raise ValueError("job budget")
    report=evolve(Config(),Policy(),seed,g,c)
    return {"id":store.save(report),"report":report}

def subscriber(subscription,store,ledger=None):
    from google.cloud import pubsub_v1
    client=pubsub_v1.SubscriberClient()
    def callback(message):
        try:
            import hashlib
            if len(message.data)>4096:
                raise ValueError("oversized message")
            data=json.loads(message.data)
            job=hashlib.sha256(canonical(data).encode()).hexdigest()
            if ledger is not None:
                state,token=ledger.claim(job)
                if state in ("done","cancelled"):
                    message.ack()
                    return
                if state=="busy":
                    message.nack()
                    return
            result=handle(message.data,store)
            if ledger is not None and not ledger.finish(job,token,result["id"]):
                message.nack()
                return
        except (ValueError,TypeError):
            # Permanent malformed messages: configure dead-letter policy and alert.
            message.nack()
        except Exception:
            message.nack()
        else:
            message.ack()
    with client:
        future=client.subscribe(subscription,callback=callback,
            flow_control=pubsub_v1.types.FlowControl(max_messages=2,max_bytes=65536))
        try:
            future.result()
        except KeyboardInterrupt:
            future.cancel()
            future.result()

def batch():
    from google.cloud import pubsub_v1
    seeds=json.loads(os.environ["CE_SEEDS"])
    index=int(os.environ["BATCH_TASK_INDEX"])
    report=evolve(Config(),Policy(),int(seeds[index]),5,1000)
    publisher=pubsub_v1.PublisherClient()
    publisher.publish(os.environ["CE_TOPIC"],canonical(report).encode()).result(timeout=30)

if __name__=="__main__":
    if len(sys.argv)==2 and sys.argv[1]=="batch":
        batch()
    else:
        raise SystemExit("Use batch or import subscriber")
