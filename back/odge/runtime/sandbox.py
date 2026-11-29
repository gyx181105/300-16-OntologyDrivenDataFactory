"""Restricted in-process connection, not an OS security sandbox."""
from contextlib import contextmanager
import duckdb

@contextmanager
def isolated_connection():
    conn = duckdb.connect(":memory:", config={
        "enable_external_access": "false", "threads": "1", "memory_limit": "512MB",
        "autoinstall_known_extensions": "false", "autoload_known_extensions": "false",
    })
    try:
        yield conn
    finally:
        conn.close()
