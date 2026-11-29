"""Read-only bounded snapshot profiling; never expose raw values."""
from odge.profiling.profiler import profile_fields
from app.services.dataset import load_snapshot

def inspect_snapshot(root, dataset):
    table = load_snapshot(root, dataset)
    limit = min(10000, 2000000 // max(1, table.num_columns))
    sample = table.slice(0, limit + 1)
    def rows():
        for batch in sample.to_batches(max_chunksize=128):
            yield from zip(*(column.to_pylist() for column in batch.columns), strict=True)
    return profile_fields(table.column_names, rows(), sample_size=10000)
