"""Persist the latest Drive result independently of finance and auth records."""

import fcntl
import json
import logging
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal

from pydantic import BaseModel, ValidationError

from app.core.exceptions import BackupError

logger = logging.getLogger(__name__)


class DriveBackupStatus(BaseModel):
    """Expose completion metadata and a sanitized failure description."""

    state: Literal["never_run", "uploading", "succeeded", "failed", "unavailable"] = "never_run"
    last_attempt_at: str | None = None
    last_success_at: str | None = None
    last_archive: str | None = None
    error: str | None = None


def status_path() -> Path:
    """Locate status on the host for the API and scheduled job."""
    return Path(os.environ.get("NIDHI_BACKUP_STATUS_PATH")
                or Path.home() / ".local/state/nidhi/drive-backup.json").expanduser()


class DriveStatusFile:
    """Atomically replace the status visible to the owner API."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def read(self) -> DriveBackupStatus:
        """Return the last recorded result, if one exists."""
        try:
            return DriveBackupStatus.model_validate_json(self.path.read_text())
        except FileNotFoundError:
            return DriveBackupStatus()
        except (OSError, UnicodeError, ValidationError) as error:
            raise BackupError("Drive backup status is unavailable.") from error

    def write(self, status: DriveBackupStatus) -> None:
        """Publish complete status data even if the API reads during an update."""
        with NamedTemporaryFile(mode="w", dir=self.path.parent, delete=False) as file:
            staged = Path(file.name)
            try:
                json.dump(status.model_dump(), file)
                file.flush()
                os.fsync(file.fileno())
                staged.replace(self.path)
            finally:
                staged.unlink(missing_ok=True)


def current_drive_status() -> DriveBackupStatus:
    """Report an interrupted job when its upload no longer holds the lock."""
    store = DriveStatusFile(status_path())
    try:
        status = store.read()
        if status.state != "uploading":
            return status
        lock_path = store.path.with_name(f"{store.path.name}.lock")
        with lock_path.open("r") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                return status
            status = store.read()
        if status.state == "uploading":
            status.state = "failed"
            status.error = "Drive backup was interrupted. Check the host backup job logs."
        return status
    except (BackupError, OSError):
        logger.warning("Could not read the host Drive backup status")
        return DriveBackupStatus(state="unavailable")
