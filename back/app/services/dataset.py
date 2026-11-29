"""Bounded local CSV import into immutable-by-convention Arrow IPC snapshots."""
from pathlib import Path
from uuid import uuid4
import csv
import io
import pyarrow as pa
from app.models.source import DataSource, SourceType
from app.models.dataset import Dataset
from app.models.metadata import FieldMetadata
from odge.runtime.lineage import table_digest

async def import_csv(session, root: Path, project_id: str, name: str, payload: bytes):
    if len(payload) > 8*1024**2:
        raise ValueError("CSV exceeds local import budget")
    reader = csv.reader(io.StringIO(payload.decode("utf-8-sig"), newline=""), strict=True)
    names = next(reader, [])
    if not names or len(names)>15400 or any(not n.strip() for n in names) or len({n.casefold() for n in names}) != len(names):
        raise ValueError("Invalid CSV header")
    columns = [[] for _ in names]
    count = 0
    for row in reader:
        count += 1
        if len(row)!=len(names) or count>100000 or count*len(names)>2000000:
            raise ValueError("Invalid row or import budget exceeded")
        for col, value in zip(columns, row, strict=True):
            col.append(value)
    table = pa.table({n: pa.array(c, type=pa.string()) for n,c in zip(names,columns,strict=True)})
    key = uuid4().hex
    root.mkdir(parents=True, exist_ok=True)
    path = root / (key+".arrow")
    source = DataSource(project_id=project_id, code=key, name=name, source_type=SourceType.CSV)
    session.add(source)
    await session.flush()
    dataset = Dataset(source_id=source.id, code=key, name=name, snapshot_uri=path.name,
        content_hash=table_digest(table), row_count=count, field_count=len(names))
    session.add(dataset)
    await session.flush()
    session.add_all([FieldMetadata(dataset_id=dataset.id, ordinal=i, physical_name=n,
        physical_type="string") for i,n in enumerate(names)])
    with path.open("xb") as stream:
        with pa.ipc.new_file(stream, table.schema) as writer:
            writer.write_table(table)
    return dataset

def load_snapshot(root: Path, dataset: Dataset):
    path = (root / dataset.snapshot_uri).resolve()
    if not path.is_relative_to(root.resolve()) or path.stat().st_size > 128*1024**2:
        raise ValueError("Invalid snapshot")
    with pa.ipc.open_file(str(path)) as reader:
        table = reader.read_all()
    if table_digest(table) != dataset.content_hash:
        raise ValueError("Snapshot content mismatch")
    return table
