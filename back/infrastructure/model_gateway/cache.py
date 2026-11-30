"""合成数据专用 SQLite 缓存基础设施；调用方必须先完成授权。"""
import hashlib
import json
import sqlite3
import time
from pathlib import Path

class ModelCache:
    def __init__(self, path, *, ttl=86400, max_entries=10000):
        if ttl <= 0 or max_entries < 1:
            raise ValueError("Invalid cache limits")
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.ttl, self.max_entries = ttl, max_entries
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS model_cache (key TEXT PRIMARY KEY, value TEXT NOT NULL, expires REAL NOT NULL)")

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    @staticmethod
    def key(scope, model, task, payload):
        data = json.dumps([scope, model, task, payload], sort_keys=True, ensure_ascii=False, allow_nan=False)
        return hashlib.sha256(data.encode()).hexdigest()

    def get(self, key):
        from contextlib import closing
        with closing(self.connect()) as db:
            row = db.execute("SELECT value FROM model_cache WHERE key=? AND expires>?", (key,time.time())).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, key, value):
        from contextlib import closing
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False)
        if len(encoded.encode()) > 8*1024*1024:
            raise ValueError("Cache entry too large")
        with closing(self.connect()) as db, db:
            now = time.time()
            db.execute("DELETE FROM model_cache WHERE expires<=?", (now,))
            db.execute("INSERT OR REPLACE INTO model_cache VALUES (?,?,?)", (key,encoded,now+self.ttl))
            db.execute("DELETE FROM model_cache WHERE key IN (SELECT key FROM model_cache ORDER BY expires DESC, key LIMIT -1 OFFSET ?)", (self.max_entries,))
