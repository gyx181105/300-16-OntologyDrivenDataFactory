"""Synthetic fixtures only; no hospital data."""
from itertools import chain
import pytest
from openpyxl import Workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from infrastructure.database.base import Base
from app.models.project import Project
from app.models.source import DataSource, SourceType
from app.models.dataset import Dataset
from app.models.metadata import FieldMetadata
from infrastructure.connectors.base import ConnectorError
from infrastructure.connectors.csv import CSVConnector
from infrastructure.connectors.excel import ExcelConnector
from odge.profiling.profiler import profile_fields


def test_csv_profile(tmp_path):
    (tmp_path / "sample.csv").write_text("id,age\n001,42\n002,\n003,50\n", encoding="utf-8")
    connector = CSVConnector(tmp_path, "sample.csv")
    result = profile_fields(connector.fields(), chain.from_iterable(connector.batches(2)))
    assert result.sampled_rows == 3
    assert result.fields[0].inferred_type == "string"
    assert result.fields[0].patterns["leading_zero"] == 1
    assert result.fields[1].statistics.null_count == 1
    assert result.fields[1].statistics.numeric_mean == 46
    assert len(connector.fingerprint()) == 64


def test_excel(tmp_path):
    book = Workbook()
    book.active.append(["code", "age"])
    book.active.append(["001", 42])
    book.save(tmp_path / "sample.xlsx")
    book.close()
    connector = ExcelConnector(tmp_path, "sample.xlsx")
    assert connector.fields() == ("code", "age")
    assert list(connector.batches()) == [[("001", 42)]]


def test_duplicate_header(tmp_path):
    (tmp_path / "bad.csv").write_text("a,a\n1,2\n")
    with pytest.raises(ConnectorError):
        CSVConnector(tmp_path, "bad.csv").fields()


def test_sampling_budget():
    result = profile_fields(["a", "b"], [(1, 2)] * 5, max_cells=4)
    assert result.sampled_rows == 2
    assert result.truncated


def test_wide_schema():
    fields = [f"field_{i}" for i in range(15400)]
    result = profile_fields(fields, [list(range(len(fields)))])
    assert len(result.fields) == 15400


def test_metadata_persistence():
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            project = Project(code="TEST", name="Synthetic")
            session.add(project)
            session.flush()
            source = DataSource(project_id=project.id, code="CSV", name="Synthetic",
                                source_type=SourceType.CSV)
            session.add(source)
            session.flush()
            dataset = Dataset(source_id=source.id, code="D", name="Synthetic",
                              snapshot_uri="raw/sample.csv", content_hash="a"*64,
                              row_count=1, field_count=1)
            session.add(dataset)
            session.flush()
            field = FieldMetadata(dataset_id=dataset.id, ordinal=0, physical_name="code")
            session.add(field)
            session.commit()
            assert field.dataset_id == dataset.id
    finally:
        engine.dispose()
