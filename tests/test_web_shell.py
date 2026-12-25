"""Verify the Phase 3 desktop web shell, PWA assets, and end-to-end finance API contract."""

import asyncio
from pathlib import Path

import httpx
import pytest

from app.main import app
from app.modules.auth import configure_auth

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_web_shell_and_static_assets_serve_without_exposing_api(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GET / and /static/* serve the PWA shell while /api/* stays owner-protected."""
    database = tmp_path / "finance.db"
    monkeypatch.setenv("NIDHI_DB_PATH", str(database))
    configure_auth(database).provision("desktop web test password")

    async def verify() -> None:
        async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            shell = await client.get("/")
            assert shell.status_code == 200
            assert "text/html" in shell.headers["content-type"]
            assert '<link rel="manifest" href="/static/manifest.json"' in shell.text
            assert '<script type="module" src="/static/js/app.js"></script>' in shell.text
            assert "onclick=" not in shell.text.lower()

            manifest = await client.get("/static/manifest.json")
            assert manifest.status_code == 200
            manifest_data = manifest.json()
            assert manifest_data["display"] == "standalone"
            assert manifest_data["start_url"] == "/"

            app_js = await client.get("/static/js/app.js")
            assert app_js.status_code == 200

            # Protected APIs remain strictly unauthorized without a Bearer token.
            assert (await client.get("/api/accounts")).status_code == 401
            assert (await client.get("/api/analytics/summary")).status_code == 401

    asyncio.run(verify())


def test_frontend_js_modules_follow_es_module_and_no_inline_handler_rules() -> None:
    """All web modules avoid inline onclick handlers and route fetch() only through apiClient.js."""
    js_files = sorted((PROJECT_ROOT / "static" / "js").rglob("*.js"))
    assert js_files, "Expected frontend JS modules under static/js/"

    for js_file in js_files:
        text = js_file.read_text(encoding="utf-8")
        assert "onclick=" not in text.lower(), f"Inline onclick found in {js_file}"
        if js_file.name != "apiClient.js":
            assert "fetch(" not in text, f"Direct fetch() outside apiClient.js in {js_file}"


def test_desktop_web_core_finance_workflow(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise the exact payloads sent by the desktop web client for sign-in, account, and expense."""
    database = tmp_path / "finance.db"
    monkeypatch.setenv("NIDHI_DB_PATH", str(database))
    password = "desktop web workflow password"
    configure_auth(database).provision(password)

    async def verify() -> None:
        async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            sign_in = await client.post("/api/auth/sign-in", json={"password": password})
            assert sign_in.status_code == 200
            token = sign_in.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            created = await client.post(
                "/api/accounts",
                headers=headers,
                json={
                    "name": "Desktop Checking",
                    "account_type": "bank",
                    "opening_balance_paise": 100000,
                    "sms_suffix": None,
                },
            )
            assert created.status_code == 201
            account_id = created.json()["id"]

            expense = await client.post(
                "/api/transactions/expenses",
                headers=headers,
                json={
                    "account_id": account_id,
                    "description": "Filter Coffee",
                    "amount_paise": 12500,
                    "category_id": None,
                    "tags": ["coffee"],
                },
            )
            assert expense.status_code == 201

            accounts = (await client.get("/api/accounts", headers=headers)).json()
            assert accounts[0]["balance_paise"] == 87500

            summary = (await client.get("/api/analytics/summary?range=1M", headers=headers)).json()
            assert summary["spending_paise"] == 12500

    asyncio.run(verify())


def test_desktop_web_reminders_and_calendar_workflow(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise the exact desktop payloads for recurring bills, snooze, mark-paid, and statements."""
    database = tmp_path / "finance.db"
    monkeypatch.setenv("NIDHI_DB_PATH", str(database))
    password = "desktop reminders password"
    configure_auth(database).provision(password)

    async def verify() -> None:
        async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            token = (await client.post("/api/auth/sign-in", json={"password": password})).json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            reminders_js = await client.get("/static/js/modules/reminders/remindersController.js")
            assert reminders_js.status_code == 200

            account = (
                await client.post(
                    "/api/accounts",
                    headers=headers,
                    json={
                        "name": "Bills Checking",
                        "account_type": "bank",
                        "opening_balance_paise": 500000,
                        "sms_suffix": None,
                    },
                )
            ).json()

            created_bill = await client.post(
                "/api/reminders/bills",
                headers=headers,
                json={
                    "name": "BESCOM Power",
                    "bill_type": "utility",
                    "amount_paise": 150000,
                    "cadence": "monthly",
                    "next_due_date": "2027-01-10",
                    "remind_days_before": 3,
                    "account_id": account["id"],
                    "category_id": None,
                    "notes": "Home meter",
                },
            )
            assert created_bill.status_code == 201
            bill_id = created_bill.json()["id"]

            snoozed = await client.post(
                f"/api/reminders/bills/{bill_id}/snooze",
                headers=headers,
                json={"snooze_until": "2027-01-12"},
            )
            assert snoozed.status_code == 200
            assert snoozed.json()["snoozed_until"] == "2027-01-12"

            paid = await client.post(
                f"/api/reminders/bills/{bill_id}/mark-paid",
                headers=headers,
                json={"account_id": account["id"], "amount_paise": 155000},
            )
            assert paid.status_code == 200
            assert paid.json()["paid_amount_paise"] == 155000
            assert paid.json()["bill"]["next_due_date"] == "2027-02-10"

            accounts = (await client.get("/api/accounts", headers=headers)).json()
            assert accounts[0]["balance_paise"] == 345000

            config = (await client.get("/api/reminders/config", headers=headers)).json()
            assert "default_notification_hour" in config
            assert (await client.get("/api/reminders/statements", headers=headers)).status_code == 200

    asyncio.run(verify())
