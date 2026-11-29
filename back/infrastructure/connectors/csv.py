"""Streaming CSV reader; preserve original strings and leading zeros."""
import csv
from collections.abc import Iterator
from itertools import islice
from pathlib import Path
from .base import FileConnector, ConnectorError


class CSVConnector(FileConnector):
    extensions = frozenset({".csv"})

    def __init__(self, root: Path, uri: str, *, encoding="utf-8-sig",
                 delimiter=",", has_header=True, quote_char='"', skip_rows=0,
                 max_bytes=500 * 1024**2):
        super().__init__(root, uri, max_bytes=max_bytes)
        if len(delimiter) != 1 or len(quote_char) != 1 or skip_rows < 0:
            raise ConnectorError("Invalid CSV configuration")
        self.encoding, self.delimiter = encoding, delimiter
        self.has_header, self.quote_char, self.skip_rows = has_header, quote_char, skip_rows

    def _reader(self, stream):
        reader = csv.reader(stream, delimiter=self.delimiter, quotechar=self.quote_char, strict=True)
        for _ in islice(reader, self.skip_rows):
            pass
        return reader

    def fields(self):
        with self.path.open(encoding=self.encoding, newline="") as stream:
            first = next(self._reader(stream), None)
            if first is None:
                raise ConnectorError("Empty CSV")
            return self.validate_fields(tuple(first) if self.has_header else
                                        tuple(f"column_{i+1}" for i in range(len(first))))

    def batches(self, batch_size=1024) -> Iterator[list[tuple[str, ...]]]:
        if batch_size <= 0:
            raise ValueError("Positive batch size required")
        width = len(self.fields())
        with self.path.open(encoding=self.encoding, newline="") as stream:
            reader = self._reader(stream)
            if self.has_header:
                next(reader, None)
            batch = []
            for row in reader:
                if len(row) != width:
                    raise ConnectorError("CSV row width mismatch")
                batch.append(tuple(row))
                if len(batch) == batch_size:
                    yield batch
                    batch = []
            if batch:
                yield batch
