"""Exercise the owner authentication boundary through FastAPI."""

import asyncio
from pathlib import Path

import httpx
import pytest

from app.core.database import connect
from app.main import app
from app.modules.auth import configure_auth


def test_owner_session_lifecycle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    database = tmp_path / "finance.db"
    monkeypatch.setenv("NIDHI_DB_PATH", str(database))
    password = "isolated test owner password"
    configure_auth(database).provision(password)

    async def verify() -> None:
        async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            assert (await client.get("/api/health")).json() == {"status": "ok"}
            assert (await client.get("/docs")).status_code == 404
            assert (await client.get("/openapi.json")).status_code == 404
            assert (await client.get("/api/accounts")).status_code == 401
            assert (await client.post("/api/accounts", json={})).status_code == 401
            assert (await client.get("/api/transactions/expenses")).status_code == 401
            assert (await client.post("/api/auth/sign-in", json={"password": "wrong"})).status_code == 401

            session = await client.post("/api/auth/sign-in", json={"password": password})
            assert session.status_code == 200
            assert session.headers["Cache-Control"] == "no-store"
            client.headers["Authorization"] = f"Bearer {session.json()['access_token']}"
            assert (await client.get("/api/accounts")).json() == []
            assert (await client.post("/api/auth/sign-out")).status_code == 204
            assert (await client.get("/api/accounts")).status_code == 401

            session = await client.post("/api/auth/sign-in", json={"password": password})
            session.raise_for_status()
            client.headers["Authorization"] = f"Bearer {session.json()['access_token']}"
            with connect(database.with_suffix(".db.auth.db")) as db:
                db.execute("UPDATE sessions SET expires = 0")
            assert (await client.get("/api/accounts")).status_code == 401

            for _ in range(2):
                assert (await client.post("/api/auth/sign-in", json={"password": "wrong"})).status_code == 401
            assert (await client.post("/api/auth/sign-in", json={"password": password})).status_code == 429

    asyncio.run(verify())
