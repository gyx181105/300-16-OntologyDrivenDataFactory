import hashlib
import pyarrow as pa
import pyarrow.parquet as pq
from app.services.publishing import publish_result
from odge.runtime.models import ExecutionResult

def test_publish_result(tmp_path):
    good = pa.table({"patient_id":["synthetic-1"]})
    bad = pa.table({"patient_id":[""]})
    result = ExecutionResult(good,bad,(),"p","i","o")
    manifest = publish_result(tmp_path,"job",result)
    for name, expected in (("processed",good),("quarantine",bad)):
        item = manifest["artifacts"][name]
        path = tmp_path / item["uri"]
        assert pq.read_table(path).equals(expected)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]
    assert publish_result(tmp_path,"job",result)["artifacts"] != manifest["artifacts"]
