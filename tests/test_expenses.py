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

            async with app.router.lifespan_context(app):
                assert (await client.get(url)).json() == [saved]
                assert (await client.get("/api/accounts")).json() == [
                    {**account, "balance_paise": 87_500}
                ]

    asyncio.run(verify())
