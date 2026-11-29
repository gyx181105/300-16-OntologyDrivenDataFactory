"""Local immutable-attempt Parquet artifacts; DB report is the publication pointer."""
import hashlib
import os
import shutil
from uuid import uuid4
from pathlib import Path
import pyarrow.parquet as pq

def publish_result(root: Path, job_id: str, result):
    root = root.resolve() / "governance"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    attempt = uuid4().hex
    staging = root / (".tmp-" + attempt)
    final = root / attempt
    staging.mkdir(mode=0o700)
    try:
        artifacts = {}
        for name, table in (("processed", result.processed), ("quarantine", result.quarantine)):
            path = staging / (name + ".parquet")
            pq.write_table(table, path)
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(1024*1024), b""):
                    digest.update(block)
                os.fsync(stream.fileno())
            artifacts[name] = {"uri": "governance/"+attempt+"/"+path.name,
                               "rows": table.num_rows, "sha256": digest.hexdigest()}
        os.rename(staging, final)
        return {"job_id": job_id, "plan_hash": result.plan_hash,
                "input_hash": result.input_hash, "output_hash": result.output_hash,
                "artifacts": artifacts}
    finally:
        if staging.exists():
            shutil.rmtree(staging)
