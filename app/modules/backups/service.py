"""Create versioned local archives and publish validated restorations."""

import json
import os
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_STORED, BadZipFile, ZipFile

from app.core.exceptions import BackupError

from .interfaces import SnapshotStorage

DATABASE_NAME = "finance.sqlite3"
MANIFEST_NAME = "manifest.json"
FORMAT = "nidhi-wealth-finance"
VERSION = 1


def create_snapshot(source: Path, archive: Path, storage: SnapshotStorage) -> Path:
    """Create a finance archive without replacing an existing destination."""
    source = source.absolute()
    archive = archive.absolute()
    try:
        with TemporaryDirectory(dir=archive.parent) as directory:
            staging = Path(directory)
            database = staging / DATABASE_NAME
            storage.snapshot(source, database)
            storage.validate(database)
            manifest = {
                "format": FORMAT,
                "version": VERSION,
                "database": DATABASE_NAME,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            staged_archive = staging / "snapshot.zip"
            with ZipFile(staged_archive, "x") as output:
                output.writestr(MANIFEST_NAME, json.dumps(manifest))
                output.write(database, DATABASE_NAME)
            _publish(staged_archive, archive)
    except (OSError, sqlite3.Error, BadZipFile) as error:
        raise BackupError(f"Could not create snapshot: {error}") from error
    return archive


def restore_snapshot(archive: Path, destination: Path, storage: SnapshotStorage) -> Path:
    """Restore the archive into an existing empty directory with no replacement."""
    destination = destination.absolute()
    try:
        if destination.is_symlink() or any(destination.iterdir()):
            raise BackupError("Restore requires an empty directory that is not a symlink.")
        with TemporaryDirectory(dir=destination.parent) as directory:
            database = Path(directory) / DATABASE_NAME
            _read_archive(archive, database)
            storage.validate(database)
            if any(destination.iterdir()):
                raise BackupError("Restore directory is no longer empty.")
            _publish(database, destination / DATABASE_NAME)
    except (OSError, sqlite3.Error, BadZipFile, RuntimeError, ValueError) as error:
        raise BackupError(f"Could not restore snapshot: {error}") from error
    return destination / DATABASE_NAME


def _read_archive(archive: Path, database: Path) -> None:
    with ZipFile(archive) as snapshot:
        entries = snapshot.infolist()
        if sorted(entry.filename for entry in entries) != sorted((MANIFEST_NAME, DATABASE_NAME)):
            raise BackupError("Snapshot must contain exactly a manifest and a finance database.")
        if any(entry.compress_type != ZIP_STORED or entry.flag_bits & 1 for entry in entries):
            raise BackupError("Snapshot entries must use the version 1 storage format.")
        manifest_entry = snapshot.getinfo(MANIFEST_NAME)
        if manifest_entry.file_size > 4096:
            raise BackupError("Snapshot manifest is too large.")
        manifest = json.loads(snapshot.read(manifest_entry))
        if (
            not isinstance(manifest, dict)
            or manifest.get("format") != FORMAT
            or type(manifest.get("version")) is not int
            or manifest["version"] != VERSION
            or manifest.get("database") != DATABASE_NAME
            or not isinstance(manifest.get("created_at"), str)
        ):
            raise BackupError("Unsupported snapshot manifest.")
        datetime.fromisoformat(manifest["created_at"])
        with snapshot.open(DATABASE_NAME) as source, database.open("xb") as output:
            shutil.copyfileobj(source, output)


def _publish(staged: Path, destination: Path) -> None:
    # A hard link publishes the finished file atomically and fails if the name exists.
    staged.chmod(0o600)
    with staged.open("rb") as file:
        os.fsync(file.fileno())
    destination.hardlink_to(staged)
