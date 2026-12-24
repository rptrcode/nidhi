"""Exercise the host backup commands against disposable finance databases."""

import json
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient

from app.core.database import connect
from app.main import app
from app.modules import accounts, transactions
from app.modules.auth import configure_auth


def _backup(database: Path, *arguments: str | Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "app.modules.backups", *map(str, arguments)],
        env={**os.environ, "NIDHI_DB_PATH": str(database)},
        capture_output=True,
        text=True,
        timeout=40,
    )


@pytest.fixture
def live_finance(tmp_path: Path) -> Iterator[Path]:
    database = tmp_path / "source.db"
    accounts.initialize_schema(database)
    transactions.initialize_schema(database)
    configure_auth(database).provision("isolated fixture password")
    with connect(database) as live:
        assert live.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
        live.execute("INSERT INTO accounts VALUES (1, 'Demo Bank', 87500)")
        live.execute("""
            INSERT INTO expenses (id, account_id, description, amount_paise)
            VALUES (1, 1, 'Groceries', 12500)
        """)
        live.commit()
        # Keep the connection open so the snapshot must read committed WAL data.
        yield database


@pytest.fixture
def snapshot(live_finance: Path, tmp_path: Path) -> Path:
    archive = tmp_path / "finance.zip"
    result = _backup(live_finance, "snapshot", archive)
    assert result.returncode == 0, result.stderr
    return archive


def test_snapshot_restores_committed_data_without_owner_state(
    live_finance: Path, snapshot: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with ZipFile(snapshot) as archive:
        assert set(archive.namelist()) == {"manifest.json", "finance.sqlite3"}
    destination = tmp_path / "restore"
    destination.mkdir()
    result = _backup(live_finance, "restore", snapshot, destination)
    assert result.returncode == 0, result.stderr
    restored = destination / "finance.sqlite3"
    assert list(destination.iterdir()) == [restored]

    for database in (live_finance, restored):
        with connect(database) as connection:
            assert tuple(connection.execute("SELECT * FROM accounts").fetchone()) == (
                1, "Demo Bank", 87500
            )
            expense = connection.execute(
                "SELECT id, account_id, description, amount_paise FROM expenses"
            ).fetchall()
            assert [tuple(row) for row in expense] == [(1, 1, "Groceries", 12500)]

    original_archive = snapshot.read_bytes()
    assert _backup(live_finance, "snapshot", snapshot).returncode == 1
    assert snapshot.read_bytes() == original_archive
    original_database = restored.read_bytes()
    assert _backup(live_finance, "restore", snapshot, destination).returncode == 1
    assert restored.read_bytes() == original_database

    monkeypatch.setenv("NIDHI_DB_PATH", str(restored))
    password = "fresh restored fixture password"
    with TestClient(app) as client:
        old_sign_in = client.post("/api/auth/sign-in", json={"password": "isolated fixture password"})
        assert old_sign_in.status_code == 401
        configure_auth(restored).provision(password)
        sign_in = client.post("/api/auth/sign-in", json={"password": password})
        assert sign_in.status_code == 200
        client.headers["Authorization"] = f"Bearer {sign_in.json()['access_token']}"
        account_response = client.get("/api/accounts")
        assert account_response.status_code == 200
        assert [row["balance_paise"] for row in account_response.json()] == [87500]
        expense_response = client.get("/api/transactions/expenses")
        assert expense_response.status_code == 200
        assert [row["amount_paise"] for row in expense_response.json()] == [12500]


@pytest.mark.parametrize(
    ("damage", "message"),
    [
        ("zip", "Could not restore snapshot"),
        ("version", "Unsupported snapshot manifest"),
        ("database", "Could not restore snapshot"),
    ],
)
def test_restore_rejects_invalid_archives(
    live_finance: Path, snapshot: Path, tmp_path: Path, damage: str, message: str
) -> None:
    invalid = tmp_path / "invalid.zip"
    if damage == "zip":
        invalid.write_bytes(snapshot.read_bytes()[:64])
    else:
        with ZipFile(snapshot) as source, ZipFile(invalid, "x") as output:
            manifest = json.loads(source.read("manifest.json"))
            database = source.read("finance.sqlite3")
            if damage == "version":
                manifest["version"] = 999
            else:
                database = b"invalid SQLite database"
            output.writestr("manifest.json", json.dumps(manifest))
            output.writestr("finance.sqlite3", database)
    destination = tmp_path / "restore"
    destination.mkdir()
    result = _backup(live_finance, "restore", invalid, destination)
    assert result.returncode == 1
    assert message in result.stderr
    assert not list(destination.iterdir())


def test_restore_pre_sms_snapshot(live_finance: Path, tmp_path: Path) -> None:
    with connect(live_finance) as connection:
        connection.execute("DROP TABLE expense_sms_receipts")
        connection.execute("DROP TABLE account_sms_banks")
        connection.execute("DROP TABLE account_sms_suffixes")

    archive = tmp_path / "pre-sms.zip"
    result = _backup(live_finance, "snapshot", archive)
    assert result.returncode == 0, result.stderr

    destination = tmp_path / "restore-pre-sms"
    destination.mkdir()
    result = _backup(live_finance, "restore", archive, destination)
    assert result.returncode == 0, result.stderr
    restored = destination / "finance.sqlite3"
    accounts.initialize_schema(restored)
    transactions.initialize_schema(restored)
    with connect(restored) as connection:
        assert connection.execute("SELECT COUNT(*) FROM expense_sms_receipts").fetchone()[0] == 0
        assert connection.execute("SELECT amount_paise FROM expenses").fetchone()[0] == 12_500
