"""Coordinate encrypted uploads and isolated restores."""

import fcntl
import re
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from app.core.exceptions import BackupError

from .interfaces import ArchiveEncryption, EncryptedArchiveStore, SnapshotStorage
from .service import create_snapshot, restore_snapshot
from .status import DriveStatusFile

ARCHIVE_NAME = re.compile(r"nidhi-v1-\d{8}T\d{6}Z-[0-9a-f]{32}\.zip\.age")


def upload_backup(
    source: Path, recipient: str, storage: SnapshotStorage, encryption: ArchiveEncryption,
    drive: EncryptedArchiveStore, status_file: DriveStatusFile,
) -> str:
    """Create, encrypt and upload one versioned snapshot, then record its outcome."""
    folder = status_file.path.parent
    try:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        lock = folder / f"{status_file.path.name}.lock"
        with lock.open("a") as file:
            try:
                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise BackupError("A Drive backup is already running.") from error
            return _upload(source, recipient, storage, encryption, drive, status_file)
    except OSError as error:
        raise BackupError("Could not manage Drive backup files on the host.") from error


def _upload(
    source: Path, recipient: str, storage: SnapshotStorage, encryption: ArchiveEncryption,
    drive: EncryptedArchiveStore, status_file: DriveStatusFile,
) -> str:
    started = datetime.now(timezone.utc)
    status = status_file.read()
    status.state = "uploading"
    status.last_attempt_at = started.isoformat()
    status.error = None
    status_file.write(status)
    name = f"nidhi-v1-{started:%Y%m%dT%H%M%SZ}-{uuid4().hex}.zip.age"
    try:
        with TemporaryDirectory() as directory:
            work = Path(directory)
            archive = create_snapshot(source, work / "finance.zip", storage)
            ciphertext = work / name
            encryption.encrypt(archive, ciphertext, recipient)
            archive.unlink()
            drive.upload(ciphertext)
    except (BackupError, OSError) as error:
        status.state = "failed"
        status.error = "Drive backup failed. Check the host backup job logs."
        status_file.write(status)
        raise BackupError(f"Drive backup failed: {error}") from error
    status.state = "succeeded"
    status.last_success_at = datetime.now(timezone.utc).isoformat()
    status.last_archive = name
    status_file.write(status)
    return name


def restore_encrypted_backup(
    archive: str | Path, identity: Path, destination: Path, storage: SnapshotStorage,
    encryption: ArchiveEncryption, drive: EncryptedArchiveStore,
) -> Path:
    """Restore from Drive by version name or from a locally downloaded ciphertext file."""
    if isinstance(archive, str) and not ARCHIVE_NAME.fullmatch(archive):
        raise BackupError("Supply a versioned Nidhi Drive backup filename.")
    try:
        if destination.is_symlink() or any(destination.iterdir()):
            raise BackupError("Restore requires an empty directory that is not a symlink.")
        with TemporaryDirectory(dir=destination.absolute().parent) as directory:
            staging = Path(directory)
            if isinstance(archive, str):
                ciphertext = staging / archive
                drive.download(archive, ciphertext)
            else:
                ciphertext = archive.absolute()
            decrypted = staging / "finance.zip"
            encryption.decrypt(ciphertext, decrypted, identity.absolute())
            return restore_snapshot(decrypted, destination, storage)
    except OSError as error:
        raise BackupError("Could not access encrypted restore files on the host.") from error
