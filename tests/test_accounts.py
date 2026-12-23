"""Integration checks for the accounts API and SQLite lifecycle."""

import asyncio
from pathlib import Path

import httpx
import pytest

from app.main import app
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
                    "currency": "INR",
                }

                for payload in (
                    {"name": "   "},
                    {"name": "Demo Bank", "opening_balance_paise": 1.25},
                    {"name": "Demo Bank", "opening_balance_paise": -1},
                    {"name": "Demo Bank", "opening_balance_paise": 2**63},
                ):
                    assert (await client.post("/api/accounts", json=payload)).status_code == 422

            async with app.router.lifespan_context(app):
                response = await client.get("/api/accounts")
                assert response.status_code == 200
                assert response.json() == [saved]

    asyncio.run(verify())
