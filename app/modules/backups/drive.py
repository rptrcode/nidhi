"""External tool adapters for Drive transfer and age encryption."""

import os
import stat
import subprocess
from configparser import ConfigParser, Error
from pathlib import Path

from app.core.exceptions import BackupError

REMOTE = "nidhi-drive"
FOLDER = f"{REMOTE}:NidhiWealthBackups"


def _run(arguments: list[str], timeout: int, operation: str, *, env=None) -> None:
    try:
        subprocess.run(
            arguments, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, check=True, timeout=timeout,
        )
    except FileNotFoundError as error:
        raise BackupError(f"Install {arguments[0]} before running {operation}.") from error
    except subprocess.TimeoutExpired as error:
        raise BackupError(f"{operation} timed out.") from error
    except subprocess.CalledProcessError as error:
        raise BackupError(f"{operation} failed (exit {error.returncode}).") from error
    except OSError as error:
        raise BackupError(f"{operation} could not start.") from error


class RcloneDriveStore:
    """Use a dedicated host-managed rclone Google Drive remote."""

    def __init__(self, config: Path) -> None:
        self._config = config.expanduser().absolute()

    def _copy(self, source: str, destination: str, operation: str) -> None:
        config = ConfigParser(interpolation=None)
        try:
            if stat.S_IMODE(self._config.stat().st_mode) & 0o077:
                raise BackupError("Drive configuration must be private to the host user.")
            with self._config.open() as file:
                config.read_file(file)
            remote = config[REMOTE]
        except (OSError, Error, KeyError, UnicodeError) as error:
            raise BackupError("Configure the host-managed nidhi-drive rclone remote.") from error
        if remote.get("type") != "drive" or remote.get("scope") != "drive.file":
            raise BackupError("The nidhi-drive remote must use Google Drive with drive.file scope.")
        if not remote.get("token") or any(
            remote.get(key) for key in ("service_account_file", "service_account_credentials", "env_auth")
        ):
            raise BackupError("The nidhi-drive remote requires a dedicated owner OAuth token.")

        # Keep environment overrides from silently changing the dedicated remote.
        env = {key: value for key, value in os.environ.items() if not key.startswith("RCLONE_")}
        _run([
            "rclone", "--config", str(self._config), "copyto", "--immutable", "--checksum",
            "--contimeout", "10s", "--timeout", "30s", "--retries", "3",
            "--retries-sleep", "5s", "--low-level-retries", "2", source, destination,
        ], 300, operation, env=env)

    def upload(self, archive: Path) -> None:
        """Upload ciphertext under a new versioned filename."""
        self._copy(str(archive), f"{FOLDER}/{archive.name}", "Drive upload")

    def download(self, name: str, destination: Path) -> None:
        """Download ciphertext for a named snapshot."""
        self._copy(f"{FOLDER}/{name}", str(destination), "Drive download")


class AgeEncryption:
    """Use age with an explicit public recipient or private identity file."""

    def encrypt(self, source: Path, destination: Path, recipient: str) -> None:
        """Encrypt locally before handing the archive to the storage adapter."""
        if not recipient.startswith("age1"):
            raise BackupError("Set NIDHI_BACKUP_RECIPIENT to an age public recipient.")
        _run(["age", "--recipient", recipient, "--output", str(destination), str(source)],
             120, "Backup encryption")

    def decrypt(self, source: Path, destination: Path, identity: Path) -> None:
        """Decrypt locally using the separately held restore identity."""
        if not identity.is_file():
            raise BackupError("Provide the separately held age identity file.")
        _run(["age", "--decrypt", "--identity", str(identity), "--output", str(destination),
              str(source)], 120, "Backup decryption")
