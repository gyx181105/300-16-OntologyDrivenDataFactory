"""Read-only local file connector contract."""
from abc import ABC, abstractmethod
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from hashlib import sha256


class ConnectorError(ValueError):
    pass


class FileConnector(ABC):
    extensions: frozenset[str] = frozenset()

    def __init__(self, root: Path, uri: str, *, max_bytes: int = 500 * 1024**2):
        root = root.resolve()
        path = (root / uri).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ConnectorError("Invalid local file reference")
        if path.suffix.lower() not in self.extensions:
            raise ConnectorError("Unsupported file extension")
        if path.stat().st_size > max_bytes:
            raise ConnectorError("File exceeds size limit")
        self.path = path

    def fingerprint(self) -> str:
        digest = sha256()
        with self.path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024**2), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @abstractmethod
    def fields(self) -> tuple[str, ...]:
        """Ordered physical column names."""

    @abstractmethod
    def batches(self, batch_size: int = 1024) -> Iterator[list[tuple[Any, ...]]]:
        """Read ordered rows without changing source data."""

    @staticmethod
    def validate_fields(fields: tuple[str, ...]) -> tuple[str, ...]:
        if not fields or any(not f.strip() for f in fields) or len(set(fields)) != len(fields):
            raise ConnectorError("Empty or duplicate column names")
        return fields
