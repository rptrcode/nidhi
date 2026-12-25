"""Integration checks for expense recording and atomic account debits."""

import asyncio
import sqlite3
from pathlib import Path

import httpx
import pytest

from app.core.database import connect
from app.main import app
from app.modules.auth import configure_auth


def test_expense_ledger_and_balance_commit_together(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "expenses.db"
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
                response = await client.post(
                    "/api/accounts", json={"name": "Demo Bank", "opening_balance_paise": 100_000}
                )
                assert response.status_code == 201
                account = response.json()
                url = "/api/transactions/expenses"
                expense = {"account_id": account["id"], "description": "Groceries", "amount_paise": 12_500}

                assert (await client.get(url)).json() == []
                assert (await client.post(url, json={**expense, "amount_paise": 0})).status_code == 422
                assert (await client.post(url, json={**expense, "amount_paise": 125.5})).status_code == 422
                assert (await client.post(url, json={**expense, "account_id": 99})).status_code == 404
                assert (await client.post(url, json={**expense, "amount_paise": 100_001})).status_code == 409

                with connect(database) as connection:
                    connection.execute("""
                        CREATE TRIGGER reject_expense BEFORE INSERT ON expenses
                        BEGIN
                            SELECT RAISE(ABORT, 'test ledger write failure');
                        END
                    """)
                with pytest.raises(sqlite3.IntegrityError, match="test ledger write failure"):
                    await client.post(url, json=expense)
                assert (await client.get(url)).json() == []
                assert (await client.get("/api/accounts")).json() == [account]

                with connect(database) as connection:
                    connection.execute("DROP TRIGGER reject_expense")
                response = await client.post(url, json=expense)
                assert response.status_code == 201
                saved = response.json()
                assert all(saved[key] == value for key, value in expense.items())
                next_expense_response = await client.post(url, json={
                    "account_id": account["id"], "description": "Bus", "amount_paise": 1_000
                })
                assert next_expense_response.status_code == 201
                next_expense = next_expense_response.json()
                page_one = await client.get(f"{url}/by-account/{account['id']}?limit=1&offset=0")
                assert page_one.status_code == 200
                assert page_one.json() == {
                    "items": [{**next_expense, "transaction_type": "expense"}],
                    "offset": 0, "limit": 1, "has_more": True
                }
                page_two = await client.get(f"{url}/by-account/{account['id']}?limit=1&offset=1")
                assert page_two.json() == {
                    "items": [{**saved, "transaction_type": "expense"}],
                    "offset": 1, "limit": 1, "has_more": False,
                }
                assert (await client.get(f"{url}/by-account/{account['id']}?limit=101")).status_code == 422

            async with app.router.lifespan_context(app):
                assert (await client.get(url)).json() == [next_expense, saved]
                assert (await client.get("/api/accounts")).json() == [
                    {**account, "balance_paise": 86_500}
                ]

    asyncio.run(verify())


def test_account_activity_includes_card_payments_for_both_accounts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "account-activity.db"
    monkeypatch.setenv("NIDHI_DB_PATH", str(database))
    password = "isolated test owner password"
    configure_auth(database).provision(password)

    async def verify() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            async with app.router.lifespan_context(app):
                session = await client.post("/api/auth/sign-in", json={"password": password})
                session.raise_for_status()
                client.headers["Authorization"] = f"Bearer {session.json()['access_token']}"
                bank = (await client.post("/api/accounts", json={
                    "name": "Activity bank", "opening_balance_paise": 100_000,
                })).json()
                card = (await client.post("/api/accounts", json={
                    "name": "Activity card", "account_type": "credit_card",
                    "opening_balance_paise": 50_000, "credit_limit_paise": 100_000,
                    "payment_due_day": 15,
                })).json()
                payment = await client.post("/api/transactions/card-payments", json={
                    "source_account_id": bank["id"], "card_account_id": card["id"],
                    "amount_paise": 10_000,
                })
                assert payment.status_code == 201
                for account in (bank, card):
                    page = await client.get(
                        f"/api/transactions/expenses/by-account/{account['id']}"
                    )
                    assert page.status_code == 200
                    assert page.json()["items"] == [{
                        "id": payment.json()["id"],
                        "account_id": account["id"],
                        "description": "Card payment",
                        "amount_paise": 10_000,
                        "recorded_at": payment.json()["recorded_at"],
                        "transaction_type": "card_payment",
                        "category_id": None,
                        "category_name": None,
                        "category_color": None,
                        "tags": [],
                    }]

    asyncio.run(verify())


def test_transactions_module_does_not_query_accounts_table() -> None:
    """Keep cross-module account lookups behind the accounts balance contract."""
    transactions_dir = Path(__file__).resolve().parents[1] / "app" / "modules" / "transactions"
    for source_file in sorted(transactions_dir.glob("*.py")):
        contents = source_file.read_text(encoding="utf-8")
        assert "FROM accounts" not in contents, (
            f"Unexpected direct accounts query in {source_file.name}"
        )
