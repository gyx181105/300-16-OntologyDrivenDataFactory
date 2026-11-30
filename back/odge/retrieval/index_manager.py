"""本地索引发布清单。仅在向量全部写入后发布；单写者研发模式。"""
import hashlib
import json
import os
import tempfile
from pathlib import Path

class IndexManager:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def path(self, scope):
        key = hashlib.sha256(scope.model_dump_json().encode()).hexdigest()
        return self.root / (key + ".json")

    def publish(self, scope, model, documents):
        path = self.path(scope)
        if path.exists():
            raise ValueError("Index revision already published")
        payload = {"scope": scope.model_dump(), "model": model,
                   "documents": [x.model_dump() for x in documents]}
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.root, delete=False) as f:
            temp = Path(f.name)
            try:
                json.dump(payload, f, ensure_ascii=False, allow_nan=False)
                f.flush()
                os.fsync(f.fileno())
            except BaseException:
                temp.unlink(missing_ok=True)
                raise
        try:
            os.link(temp, path)
        finally:
            temp.unlink(missing_ok=True)

    def load(self, scope, model):
        path = self.path(scope)
        if path.stat().st_size > 64 * 1024 * 1024:
            raise ValueError("Index manifest too large")
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload["scope"] != scope.model_dump() or payload["model"] != model:
            raise ValueError("Index identity mismatch")
        return payload["documents"]
