"""Check encrypted backup orchestration without accessing a Google account."""

import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.database import connect
from app.core.exceptions import BackupError
from app.main import app
from app.modules import accounts, reminders, transactions
from app.modules.auth import configure_auth
from app.modules.backups.cloud_service import restore_encrypted_backup, upload_backup
from app.modules.backups.drive import AgeEncryption, RcloneDriveStore
from app.modules.backups.repository import SQLiteSnapshotStorage
from app.modules.backups.status import DriveStatusFile


class LocalDrive:
    """Store ciphertext locally and allow a failed transfer to be simulated."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.fail_upload = False
        directory.mkdir()

    def upload(self, archive: Path) -> None:
        if self.fail_upload:
            raise BackupError("Simulated Drive upload failure")
        shutil.copyfile(archive, self.directory / archive.name)

    def download(self, name: str, destination: Path) -> None:
        shutil.copyfile(self.directory / name, destination)


def _age_identity(path: Path) -> str:
    subprocess.run(["age-keygen", "-o", str(path)], check=True, capture_output=True, timeout=10)
    return subprocess.check_output(["age-keygen", "-y", str(path)], text=True, timeout=10).strip()


@pytest.mark.skipif(
    not shutil.which("age") or not shutil.which("age-keygen"), reason="age tools are not installed"
)
def test_encrypted_drive_round_trip_and_failed_upload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = tmp_path / "source.db"
    accounts.initialize_schema(database)
    transactions.initialize_schema(database)
    reminders.initialize_schema(database)
    with connect(database) as connection:
        connection.execute(
            "INSERT INTO accounts (id, name, balance_paise) "
            "VALUES (1, 'Synthetic account', 87500)"
        )
        connection.execute("""
            INSERT INTO expenses (id, account_id, description, amount_paise)
            VALUES (1, 1, 'Synthetic expense', 12500)
        """)
    identity = tmp_path / "offline.agekey"
    recipient = _age_identity(identity)
    wrong_identity = tmp_path / "wrong.agekey"
    _age_identity(wrong_identity)
    status_path = tmp_path / "status.json"
    status = DriveStatusFile(status_path)
    drive = LocalDrive(tmp_path / "drive")
    storage, encryption = SQLiteSnapshotStorage(), AgeEncryption()

    name = upload_backup(database, recipient, storage, encryption, drive, status)
    good_status = status.read()
    assert good_status.state == "succeeded"
    assert good_status.last_archive == name
    ciphertext = drive.directory / name
    original = ciphertext.read_bytes()
    assert original.startswith(b"age-encryption.org/v1\n")
    assert b"Synthetic account" not in original

    drive.fail_upload = True
    with pytest.raises(BackupError, match="Simulated Drive upload failure"):
        upload_backup(database, recipient, storage, encryption, drive, status)
    assert [entry.name for entry in drive.directory.iterdir()] == [name]
    assert ciphertext.read_bytes() == original
    assert status.read().last_success_at == good_status.last_success_at

    destination = tmp_path / "restore"
    destination.mkdir()
    with pytest.raises(BackupError, match="decryption failed"):
        restore_encrypted_backup(name, wrong_identity, destination, storage, encryption, drive)
    assert list(destination.iterdir()) == []
    restored = restore_encrypted_backup(name, identity, destination, storage, encryption, drive)
    with connect(restored) as connection:
        assert connection.execute("SELECT balance_paise FROM accounts").fetchone()[0] == 87500
        assert connection.execute("SELECT amount_paise FROM expenses").fetchone()[0] == 12500
    offline = tmp_path / "offline-restore"
    offline.mkdir()
    local_restore = restore_encrypted_backup(ciphertext, identity, offline, storage, encryption, drive)
    assert local_restore.read_bytes() == restored.read_bytes()

    monkeypatch.setenv("NIDHI_DB_PATH", str(restored))
    monkeypatch.setenv("NIDHI_BACKUP_STATUS_PATH", str(status_path))
    password = "isolated restored owner password"
    configure_auth(restored).provision(password)
    with TestClient(app) as client:
        assert client.get("/api/backups/status").status_code == 401
        token = client.post("/api/auth/sign-in", json={"password": password}).json()["access_token"]
        response = client.get("/api/backups/status", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        assert response.json()["state"] == "failed"
        assert response.json()["last_archive"] == name
        assert response.json()["error"]


def test_drive_rejects_broad_scope_before_starting_rclone(tmp_path: Path) -> None:
    config = tmp_path / "rclone.conf"
    config.write_text("[nidhi-drive]\ntype = drive\nscope = drive\ntoken = fixture\n")
    config.chmod(0o600)
    store = RcloneDriveStore(config)
    with pytest.raises(BackupError, match="drive.file scope"):
        store.upload(tmp_path / "snapshot.zip.age")
