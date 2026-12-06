"""Append-only local experiment evidence with transactional writes."""
from contextlib import closing
import hashlib
import json
import sqlite3
from datetime import datetime, timezone

class EvidenceStore:
    def __init__(self, path):
        self.path = str(path)
        with closing(self.connect()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS evidence (id TEXT PRIMARY KEY, created TEXT NOT NULL, payload TEXT NOT NULL)")
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.execute("PRAGMA journal_mode=WAL")
        return db
    def save(self, report):
        payload = json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
        key = hashlib.sha256(payload.encode()).hexdigest()
        with closing(self.connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO evidence VALUES (?,?,?)",(key,datetime.now(timezone.utc).isoformat(),payload))
        return key
    def get(self,key):
        with closing(self.connect()) as db, db:
            row = db.execute("SELECT payload FROM evidence WHERE id=?",(key,)).fetchone()
        if row is None:
            raise KeyError(key)
        if hashlib.sha256(row[0].encode()).hexdigest() != key:
            raise ValueError("evidence integrity error")
        return json.loads(row[0])
