"""Host commands for versioned finance snapshot and restore."""

import argparse
import logging
import os
from pathlib import Path

from app.core.database import database_path
from app.core.exceptions import BackupError

from .repository import SQLiteSnapshotStorage
from .cloud_service import restore_encrypted_backup, upload_backup
from .drive import AgeEncryption, RcloneDriveStore
from .service import create_snapshot, restore_snapshot
from .status import DriveStatusFile, status_path

logger = logging.getLogger(__name__)


def main() -> None:
    """Parse the command and wire the SQLite storage implementation."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    snapshot = commands.add_parser("snapshot", help="Snapshot the configured finance database.")
    snapshot.add_argument("archive", type=Path)
    restore = commands.add_parser("restore", help="Restore into an existing empty directory.")
    restore.add_argument("archive", type=Path)
    restore.add_argument("directory", type=Path)
    commands.add_parser("drive-upload", help="Encrypt and upload a new version to Google Drive.")
    drive_restore = commands.add_parser("drive-restore", help="Restore an encrypted Drive snapshot.")
    archive = drive_restore.add_mutually_exclusive_group(required=True)
    archive.add_argument("--archive", help="Versioned filename in Google Drive.")
    archive.add_argument("--local-file", type=Path, help="Encrypted file downloaded separately.")
    drive_restore.add_argument("--identity", required=True, type=Path)
    drive_restore.add_argument("directory", type=Path)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    storage = SQLiteSnapshotStorage()
    config = Path(os.environ.get("NIDHI_RCLONE_CONFIG")
                  or Path.home() / ".config/nidhi/rclone.conf")
    drive = RcloneDriveStore(config)
    try:
        if args.command == "snapshot":
            output = create_snapshot(database_path(), args.archive, storage)
        elif args.command == "restore":
            output = restore_snapshot(args.archive, args.directory, storage)
        elif args.command == "drive-upload":
            output = upload_backup(
                database_path(), os.environ.get("NIDHI_BACKUP_RECIPIENT", ""),
                storage, AgeEncryption(), drive, DriveStatusFile(status_path()),
            )
        else:
            output = restore_encrypted_backup(
                args.archive or args.local_file, args.identity, args.directory,
                storage, AgeEncryption(), drive,
            )
    except BackupError as error:
        parser.exit(1, f"{error}\n")
    logger.info("Created %s", output)


if __name__ == "__main__":
    main()
