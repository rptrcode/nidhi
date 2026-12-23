"""SQLite configuration and connection lifecycle."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "nidhi_core.db"


def database_path() -> Path:
    """Resolve the database file for this application instance."""
    return Path(os.environ.get("NIDHI_DB_PATH") or DEFAULT_DB_PATH).expanduser().resolve()


@contextmanager
def connect(path: Path) -> Iterator[sqlite3.Connection]:
    """Open a connection and commit or roll back the operation before closing."""
    with closing(sqlite3.connect(path)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            yield connection
