"""Integration checks for the accounts API and SQLite lifecycle."""

import asyncio
from pathlib import Path

import httpx
import pytest

from app.main import app
from app.core.database import connect
from app.modules.auth import configure_auth


def test_accounts_persist_across_startup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    database = tmp_path / "accounts.db"
    monkeypatch.setenv("NIDHI_DB_PATH", str(database))

    password = "isolated test owner password"
    configure_auth(database).provision(password)

    async def verify() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            async with app.router.lifespan_context(app):
                if "Authorization" not in client.headers:
                    session = await client.post("/api/auth/sign-in", json={"password": password})
                    session.raise_for_status()
                    client.headers["Authorization"] = f"Bearer {session.json()['access_token']}"
                assert (await client.get("/api/accounts")).json() == []

                response = await client.post(
                    "/api/accounts", json={"name": "  Demo Bank  ", "opening_balance_paise": 100_000}
                )
                assert response.status_code == 201
                saved = response.json()
                assert saved == {
                    "id": 1,
                    "name": "Demo Bank",
                    "balance_paise": 100_000,
                    "account_type": "bank",
                    "credit_limit_paise": None,
                    "payment_due_day": None,
                    "currency": "INR",
                }

                card = await client.post("/api/accounts", json={
                    "name": "Demo Card", "account_type": "credit_card",
                    "opening_balance_paise": 25_000, "credit_limit_paise": 500_000,
                    "payment_due_day": 12,
                })
                assert card.status_code == 201
                assert card.json()["account_type"] == "credit_card"
                assert card.json()["balance_paise"] == 25_000
                assert card.json()["credit_limit_paise"] == 500_000
                assert card.json()["payment_due_day"] == 12
                saved_card = card.json()

                for payload in (
                    {"name": "   "},
                    {"name": "Demo Bank", "opening_balance_paise": 1.25},
                    {"name": "Demo Bank", "opening_balance_paise": -1},
                    {"name": "Demo Bank", "opening_balance_paise": 2**63},
                    {"name": "Missing card settings", "account_type": "credit_card"},
                    {"name": "Over limit", "account_type": "credit_card", "opening_balance_paise": 600_000,
                     "credit_limit_paise": 500_000, "payment_due_day": 12},
                ):
                    assert (await client.post("/api/accounts", json=payload)).status_code == 422

            async with app.router.lifespan_context(app):
                response = await client.get("/api/accounts")
                assert response.status_code == 200
                assert response.json() == [saved, saved_card]

    asyncio.run(verify())


def test_delete_account_removes_associated_transactions_and_sms_receipts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "delete-account.db"
    monkeypatch.setenv("NIDHI_DB_PATH", str(database))
    password = "isolated test owner password"
    configure_auth(database).provision(password)

    async def verify() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            async with app.router.lifespan_context(app):
                session = await client.post("/api/auth/sign-in", json={"password": password})
                client.headers["Authorization"] = f"Bearer {session.json()['access_token']}"
                async def create(name: str, balance: int = 100_000) -> dict:
                    response = await client.post("/api/accounts", json={"name": name, "opening_balance_paise": balance})
                    assert response.status_code == 201
                    return response.json()

                account = await create("To remove")
                linked = await client.post(f"/api/accounts/{account['id']}/sms-link", json={"suffix": "1234", "bank": "HDFC"})
                assert linked.status_code == 200
                other = await create("Keep")
                expense = await client.post("/api/transactions/expenses", json={
                    "account_id": account["id"], "description": "Imported purchase", "amount_paise": 2500
                })
                assert expense.status_code == 201
                other_expense = await client.post("/api/transactions/expenses", json={
                    "account_id": other["id"], "description": "Keep this", "amount_paise": 1000
                })
                assert other_expense.status_code == 201
                expense_receipt = "a" * 64
                income_receipt = "b" * 64
                other_receipt = "c" * 64
                income = await client.post("/api/transactions/expenses/sms/captured", json={
                    "account_id": account["id"], "amount_paise": 5000, "receipt": income_receipt,
                    "account_type": "bank", "transaction_type": "income", "description": "Demo salary",
                })
                assert income.status_code == 200
                # Model card-payment references directly to cover both payment sides.
                with connect(database) as connection:
                    connection.execute("INSERT INTO card_payments (source_account_id, card_account_id, amount_paise) VALUES (?, ?, 500)", (account["id"], other["id"]))
                    connection.execute("INSERT INTO card_payments (source_account_id, card_account_id, amount_paise) VALUES (?, ?, 500)", (other["id"], account["id"]))
                    connection.execute("INSERT INTO expense_sms_receipts (receipt, expense_id) VALUES (?, ?)", (expense_receipt, expense.json()["id"]))
                    connection.execute("INSERT INTO expense_sms_receipts (receipt, expense_id) VALUES (?, ?)", (other_receipt, other_expense.json()["id"]))

                receipt_status_url = "/api/transactions/expenses/sms/receipts/status"
                receipt_status = await client.post(receipt_status_url, json={
                    "receipts": [expense_receipt, other_receipt, income_receipt],
                })
                assert receipt_status.status_code == 200
                assert set(receipt_status.json()["recorded_receipts"]) == {
                    expense_receipt, other_receipt, income_receipt,
                }

                deleted = await client.delete(f"/api/accounts/{account['id']}")
                assert deleted.status_code == 200
                assert set(deleted.json()["deleted_sms_receipts"]) == {expense_receipt, income_receipt}
                receipt_status = await client.post(receipt_status_url, json={
                    "receipts": [expense_receipt, other_receipt, income_receipt],
                })
                assert set(receipt_status.json()["recorded_receipts"]) == {other_receipt}
                assert (await client.delete(f"/api/accounts/{account['id']}")).status_code == 404
                assert [row["id"] for row in (await client.get("/api/accounts")).json()] == [other["id"]]
                assert [row["id"] for row in (await client.get("/api/transactions/expenses")).json()] == [other_expense.json()["id"]]
                with connect(database) as connection:
                    remaining_receipts = connection.execute(
                        "SELECT receipt FROM expense_sms_receipts"
                    ).fetchall()
                    assert [row["receipt"] for row in remaining_receipts] == [other_receipt]
                    assert connection.execute("SELECT COUNT(*) FROM income_sms_receipts").fetchone()[0] == 0
                    assert connection.execute("SELECT COUNT(*) FROM incomes").fetchone()[0] == 0
                    assert connection.execute("SELECT COUNT(*) FROM card_payments").fetchone()[0] == 0
                    assert connection.execute("SELECT COUNT(*) FROM account_sms_suffixes").fetchone()[0] == 0
                    assert connection.execute("SELECT COUNT(*) FROM account_sms_banks").fetchone()[0] == 0

    asyncio.run(verify())


def test_accounts_module_has_no_transactions_import() -> None:
    """Enforce one-way dependency flow: accounts must not import transactions."""
    accounts_dir = Path(__file__).resolve().parents[1] / "app" / "modules" / "accounts"
    for source_file in sorted(accounts_dir.glob("*.py")):
        contents = source_file.read_text(encoding="utf-8")
        assert "app.modules.transactions" not in contents, (
            f"Unexpected circular import of transactions in {source_file.name}"
        )
