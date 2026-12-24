"""SQLite snapshot and compatibility checks."""

import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from app.core.exceptions import BackupError
from app.modules import accounts, transactions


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

        with closing(sqlite3.connect(f"{source.as_uri()}?mode=ro")) as live:
            with closing(sqlite3.connect(destination)) as copy:
                live.backup(copy, pages=256, progress=check_deadline, sleep=0.1)
                mode = copy.execute("PRAGMA journal_mode=DELETE").fetchone()[0]
                if mode != "delete":
                    raise BackupError("SQLite snapshot requires a standalone database file.")

    def validate(self, database: Path) -> None:
        """Check the standalone database and its schema before publication."""
        with TemporaryDirectory() as directory:
            reference = Path(directory) / "schema.db"
            accounts.initialize_schema(reference)
            transactions.initialize_schema(reference)
            with closing(sqlite3.connect(reference)) as expected:
                expected_schema = _schema(expected)

        pre_bank_schema = accounts.legacy_bank_schema(expected_schema)
        pre_suffix_schema = accounts.legacy_suffix_schema(pre_bank_schema)
        accepted_schemas = (
            expected_schema,
            pre_bank_schema, transactions.legacy_sms_schema(pre_bank_schema),
            pre_suffix_schema, transactions.legacy_sms_schema(pre_suffix_schema),
        )
        uri = f"{database.as_uri()}?mode=ro&immutable=1"
        with closing(sqlite3.connect(uri)) as restored:
            restored.execute("PRAGMA trusted_schema=OFF")
            if _schema(restored) not in accepted_schemas:
                raise BackupError("Snapshot database schema is incompatible with this release.")
            if restored.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise BackupError("Snapshot database failed SQLite integrity validation.")
            if restored.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise BackupError("Snapshot database contains invalid foreign keys.")
