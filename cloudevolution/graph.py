"""Persistent evidence graph with grounded retrieval and controlled contrast."""
import json, hashlib, re, sqlite3
from contextlib import closing

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)
def key(x):
    return hashlib.sha256(canonical(x).encode()).hexdigest()

class EvidenceGraph:
    def __init__(self,path):
        self.path=str(path)
        with closing(self.connect()) as db, db:
            db.executescript("""CREATE TABLE IF NOT EXISTS nodes(id TEXT PRIMARY KEY, kind TEXT NOT NULL, data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS edges(src TEXT NOT NULL, dst TEXT NOT NULL, relation TEXT NOT NULL,
            PRIMARY KEY(src,dst,relation), FOREIGN KEY(src) REFERENCES nodes(id), FOREIGN KEY(dst) REFERENCES nodes(id));
            CREATE INDEX IF NOT EXISTS edge_dst ON edges(dst);""")
    def connect(self):
        db=sqlite3.connect(self.path,timeout=15)
        db.execute("PRAGMA foreign_keys=ON")
        return db
    def ingest(self,report):
        eid=key(report)
        with closing(self.connect()) as db, db:
            def node(kind,data):
                n=key([kind,data])
                db.execute("INSERT OR IGNORE INTO nodes VALUES (?,?,?)",(n,kind,canonical(data)))
                return n
            def edge(s,d,r):
                db.execute("INSERT OR IGNORE INTO edges VALUES (?,?,?)",(s,d,r))
            exp=node("experiment",{"id":eid,"evaluator":report["evaluator"],"holdout_passed":report["holdout_passed"]})
            for label in ("baseline","candidate","recommended"):
                c=node("configuration",report[label])
                edge(exp,c,label)
            for step in report["history"]:
                n=node("generation",{"experiment":eid,**step})
                edge(exp,n,"contains")
                edge(n,node("configuration",step["candidate"]),"tested")
            for label,h in report["workload_hashes"].items():
                edge(exp,node("trace",{"sha256":h}),label)
            contrast=node("paired_contrast",{"experiment":eid,"before":report["baseline_test"],
                       "after":report["candidate_test"],"scope":"simulated controlled contrast, not field causality"})
            edge(exp,contrast,"evidence")
        return exp
    def retrieve(self,query,limit=8):
        if not isinstance(query,str) or not 1<=len(query)<=500 or not 1<=limit<=20:
            raise ValueError("invalid retrieval budget")
        terms=set(re.findall(r"[a-z0-9_]+",query.lower()))
        if not terms:
            return []
        with closing(self.connect()) as db:
            # Bound the lexical scan; use indexed search/vector storage for large deployments.
            rows=db.execute("SELECT id,kind,data FROM nodes ORDER BY rowid DESC LIMIT 10000").fetchall()
            ranked=[]
            for n,k,d in rows:
                overlap=len(terms & set(re.findall(r"[a-z0-9_]+",(k+" "+d).lower())))
                if overlap:
                    ranked.append((overlap,n,k,d))
            result=[]
            for _,n,k,d in sorted(ranked,reverse=True)[:limit]:
                links=db.execute("""SELECT dst,relation FROM edges WHERE src=? ORDER BY dst LIMIT 10""",(n,)).fetchall()
                result.append({"id":n,"kind":k,"data":json.loads(d),"links":[{"id":a,"relation":b} for a,b in links]})
        return result
    def context(self,query):
        return {"query":query,"sources":self.retrieve(query),"instruction":"Cite source IDs; distinguish simulated associations from field evidence."}
