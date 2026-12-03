"""Local CSV import into immutable-by-convention Arrow IPC snapshots.

Import is a faithful wide-table snapshot (ADR-004): one CSV data row → one
Arrow row, columns unchanged. Do not melt/unpivot into long event tables here;
timeline observation streams are projected later via ontology field roles.
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path
from uuid import uuid4

import pyarrow as pa

from app.models.dataset import Dataset
from app.models.metadata import FieldMetadata
from app.models.source import DataSource, SourceType
from odge.runtime.lineage import table_digest

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _decode_csv(payload: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            return payload.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("CSV encoding is not supported (try UTF-8 or GB18030)")


def _is_identifier(cell: str) -> bool:
    return bool(_IDENT.match(cell.strip()))


def _nonempty_ratio(row: list[str]) -> float:
    if not row:
        return 0.0
    return sum(1 for cell in row if cell.strip()) / len(row)


def _looks_like_dense_row(row: list[str]) -> bool:
    if _nonempty_ratio(row) < 0.8:
        return False
    # Data rows often start with UUID / long hex ids.
    first = row[0].strip() if row else ""
    if re.fullmatch(r"[0-9a-fA-F-]{16,}", first):
        return False
    return True


def _identifier_ratio(row: list[str]) -> float:
    nonempty = [cell for cell in row if cell.strip()]
    if not nonempty:
        return 0.0
    return sum(1 for cell in nonempty if _is_identifier(cell)) / len(nonempty)


def _header_score(row: list[str]) -> tuple[int, int]:
    nonempty = sum(1 for cell in row if cell.strip())
    idents = sum(1 for cell in row if _is_identifier(cell))
    return nonempty, idents


def _dedupe_names(names: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    result: list[str] = []
    for index, raw in enumerate(names):
        base = raw.strip() or f"col_{index + 1}"
        key = base.casefold()
        count = seen.get(key, 0) + 1
        seen[key] = count
        result.append(base if count == 1 else f"{base}_{count}")
    return result


def _split_header_and_rows(
    rows: list[list[str]],
) -> tuple[list[str], list[list[str]]]:
    if not rows:
        raise ValueError("CSV is empty")

    index = 0
    # Skip section / merged-title rows that are mostly blank.
    while index < len(rows) and _nonempty_ratio(rows[index]) < 0.5:
        index += 1
    if index >= len(rows):
        raise ValueError("CSV header row not found")

    # First dense row is always treated as a header candidate.
    # Extra header rows (e.g. Chinese labels + English physical names)
    # are accepted only when strongly identifier-like, so ordinary data
    # like "Alice,001" is not swallowed as a second header.
    if not _looks_like_dense_row(rows[index]):
        raise ValueError("CSV header row not found")

    header_candidates = [rows[index]]
    index += 1
    while index < len(rows) and len(header_candidates) < 3:
        candidate = rows[index]
        if not _looks_like_dense_row(candidate):
            break
        if _identifier_ratio(candidate) < 0.6:
            break
        if _header_score(candidate) < _header_score(header_candidates[-1]):
            break
        header_candidates.append(candidate)
        index += 1

    header = max(header_candidates, key=_header_score)
    names = _dedupe_names(header)
    if not names:
        raise ValueError("CSV header is empty")
    return names, rows[index:]


def _normalize_row(row: list[str], width: int) -> list[str] | None:
    if len(row) == width:
        return row
    # Ignore trailing blank-only ragged rows.
    if not any(cell.strip() for cell in row):
        return None
    if len(row) < width:
        return row + [""] * (width - len(row))
    return row[:width]


async def import_csv(session, root: Path, project_id: str, name: str, payload: bytes):
    """Persist CSV as a wide Arrow snapshot (no reshape to long/event form)."""
    if not payload or not payload.strip():
        raise ValueError("CSV file is empty")

    text = _decode_csv(payload)
    rows = list(
        csv.reader(io.StringIO(text, newline=""), strict=True)
    )
    names, data_rows = _split_header_and_rows(rows)
    width = len(names)

    columns: list[list[str]] = [[] for _ in names]
    count = 0
    for row in data_rows:
        normalized = _normalize_row(row, width)
        if normalized is None:
            continue
        count += 1
        for column, value in zip(columns, normalized, strict=True):
            column.append(value)

    # Wide layout only: schema width equals CSV header width; cell strings as-is.
    table = pa.table(
        {
            field: pa.array(values, type=pa.string())
            for field, values in zip(names, columns, strict=True)
        }
    )
    if table.num_columns != width:
        raise ValueError("Wide snapshot column count must match CSV header")
    key = uuid4().hex
    root.mkdir(parents=True, exist_ok=True)
    path = root / (key + ".arrow")
    source = DataSource(
        project_id=project_id,
        code=key,
        name=name,
        source_type=SourceType.CSV,
    )
    session.add(source)
    await session.flush()
    dataset = Dataset(
        source_id=source.id,
        code=key,
        name=name,
        snapshot_uri=path.name,
        content_hash=table_digest(table),
        row_count=count,
        field_count=len(names),
    )
    session.add(dataset)
    await session.flush()
    session.add_all(
        [
            FieldMetadata(
                dataset_id=dataset.id,
                ordinal=i,
                physical_name=field,
                physical_type="string",
            )
            for i, field in enumerate(names)
        ]
    )
    with path.open("xb") as stream:
        with pa.ipc.new_file(stream, table.schema) as writer:
            writer.write_table(table)
    return dataset


def load_snapshot(root: Path, dataset: Dataset):
    path = (root / dataset.snapshot_uri).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Invalid snapshot")
    with pa.ipc.open_file(str(path)) as reader:
        table = reader.read_all()
    if table_digest(table) != dataset.content_hash:
        raise ValueError("Snapshot content mismatch")
    return table
