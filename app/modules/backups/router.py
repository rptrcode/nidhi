"""Owner-facing read-only backup status."""

from typing import Annotated

from fastapi import APIRouter, Depends

from .status import DriveBackupStatus, current_drive_status

router = APIRouter(prefix="/api/backups", tags=["backups"])


@router.get("/status")
def drive_backup_status(
    result: Annotated[DriveBackupStatus, Depends(current_drive_status)],
) -> DriveBackupStatus:
    """Read the latest scheduled Drive backup result."""
    return result
