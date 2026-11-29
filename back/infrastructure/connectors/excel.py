"""Read-only XLSX connector. Formula cells are not evaluated."""
from itertools import islice
from pathlib import Path
from zipfile import ZipFile
from openpyxl import load_workbook
from .base import FileConnector, ConnectorError


class ExcelConnector(FileConnector):
    extensions = frozenset({".xlsx"})

    def __init__(self, root: Path, uri: str, *, sheet_name=None, sheet_index=0,
                 header_row=0, skip_rows=0, max_bytes=500 * 1024**2):
        super().__init__(root, uri, max_bytes=max_bytes)
        if min(sheet_index, header_row, skip_rows) < 0:
            raise ConnectorError("Invalid worksheet configuration")
        with ZipFile(self.path) as archive:
            if sum(item.file_size for item in archive.infolist()) > max_bytes:
                raise ConnectorError("Expanded workbook exceeds size limit")
        self.sheet_name, self.sheet_index = sheet_name, sheet_index
        self.header_offset = header_row + skip_rows

    def _rows(self):
        book = load_workbook(self.path, read_only=True, data_only=False, keep_links=False)
        try:
            sheet = book[self.sheet_name] if self.sheet_name is not None else book.worksheets[self.sheet_index]
            for row in islice(sheet.iter_rows(), self.header_offset, None):
                if any(cell.data_type == "f" for cell in row):
                    raise ConnectorError("Formula cells require explicit preprocessing")
                yield tuple(cell.value for cell in row)
        finally:
            book.close()

    def fields(self):
        rows = self._rows()
        try:
            first = next(rows, None)
            if first is None:
                raise ConnectorError("Empty worksheet")
            return self.validate_fields(tuple("" if v is None else str(v) for v in first))
        finally:
            rows.close()

    def batches(self, batch_size=1024):
        if batch_size <= 0:
            raise ValueError("Positive batch size required")
        width = len(self.fields())
        rows = self._rows()
        try:
            next(rows, None)
            batch = []
            for row in rows:
                if len(row) != width:
                    raise ConnectorError("Worksheet row width mismatch")
                batch.append(row)
                if len(batch) == batch_size:
                    yield batch
                    batch = []
            if batch:
                yield batch
        finally:
            rows.close()
