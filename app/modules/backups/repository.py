"""SQLite snapshot and compatibility checks."""

import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from app.core.exceptions import BackupError
from app.modules import accounts, analytics, categories, reminders, transactions


def _schema(connection: sqlite3.Connection) -> list[tuple]:
    return connection.execute(
        "SELECT type, name, tbl_name, sql FROM sqlite_schema ORDER BY type, name"
    ).fetchall()


class SQLiteSnapshotStorage:
    """Use SQLite's online backup API and the current public schema contracts."""

    def snapshot(self, source: Path, destination: Path) -> None:
        """Copy a consistent image while the finance database serves requests."""
        deadline = monotonic() + 30

        def check_deadline(_status: int, _remaining: int, _total: int) -> None:
            if monotonic() >= deadline:
                raise BackupError("SQLite snapshot timed out.")

        try:
            with closing(sqlite3.connect(f"{source.as_uri()}?mode=ro")) as live:
                with closing(sqlite3.connect(destination)) as copy:
                    live.backup(copy, pages=256, progress=check_deadline, sleep=0.1)
                    mode = copy.execute("PRAGMA journal_mode=DELETE").fetchone()[0]
                    if mode != "delete":
                        raise BackupError("SQLite snapshot requires a standalone database file.")
        except sqlite3.Error as error:
            raise BackupError(f"Could not create snapshot: {error}") from error

    def validate(self, database: Path) -> None:
        """Check the standalone database against the current release schema."""
        try:
            with TemporaryDirectory() as directory:
                reference = Path(directory) / "schema.db"
                accounts.initialize_schema(reference)
                categories.initialize_schema(reference)
                transactions.initialize_schema(reference)
                reminders.initialize_schema(reference)
                analytics.initialize_schema(reference)
                with closing(sqlite3.connect(reference)) as expected:
                    expected_schema = _schema(expected)

            uri = f"{database.as_uri()}?mode=ro&immutable=1"
            with closing(sqlite3.connect(uri)) as restored:
                restored.execute("PRAGMA trusted_schema=OFF")
                if _schema(restored) != expected_schema:
                    raise BackupError("Snapshot database schema is incompatible with this release.")
                if restored.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise BackupError("Snapshot database failed SQLite integrity validation.")
                if restored.execute("PRAGMA foreign_key_check").fetchone() is not None:
                    raise BackupError("Snapshot database contains invalid foreign keys.")
        except sqlite3.Error as error:
            raise BackupError(f"Could not restore snapshot: {error}") from error
