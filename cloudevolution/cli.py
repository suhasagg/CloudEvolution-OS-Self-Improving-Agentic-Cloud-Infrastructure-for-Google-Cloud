import argparse
import json
from .core import Config, Policy, evolve
from .store import EvidenceStore

def main():
    parser=argparse.ArgumentParser(description="CloudEvolution OS — recommendation-only experiments")
    parser.add_argument("--db",default="evidence.db")
    sub=parser.add_subparsers(dest="cmd",required=True)
    run=sub.add_parser("run")
    run.add_argument("--seed",type=int,default=42)
    run.add_argument("--generations",type=int,default=5)
    run.add_argument("--count",type=int,default=1000)
    run.add_argument("--candidates",help="JSON file with at most eight typed configurations")
    run.add_argument("--project")
    run.add_argument("--location",default="global")
    run.add_argument("--model",help="Explicit Gemini model identifier; requires --project")
    get=sub.add_parser("get")
    get.add_argument("id")
    args=parser.parse_args()
    store=EvidenceStore(args.db)
    if args.cmd=="get":
        print(json.dumps(store.get(args.id),indent=2))
        return
    suggestions=()
    if args.candidates:
        with open(args.candidates,encoding="utf-8") as handle:
            raw=json.loads(handle.read(16385))
        if not isinstance(raw,list) or len(raw)>8:
            parser.error("expected a JSON array with at most 8 candidates")
        suggestions=tuple(Config(**x) for x in raw)
    if args.model:
        if not args.project:
            parser.error("--model requires --project")
        from .gcp import gemini_suggestions
        suggestions += gemini_suggestions(args.project,args.location,args.model,Config(),Policy())
    report=evolve(Config(),Policy(),args.seed,args.generations,args.count,suggestions)
    print(json.dumps({"id":store.save(report),**report},indent=2))

if __name__=="__main__":
    main()
