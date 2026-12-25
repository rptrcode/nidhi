"""Integration and unit tests for YAML reminder defaults and recurring bills."""

import asyncio
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest

from app.main import app
from app.modules.auth import configure_auth
from app.modules.reminders.config import load_reminder_config
from app.modules.reminders.service import advance_due_date


def test_reminders_yaml_override_and_cadence_clamping(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify NIDHI_CONFIG_DIR override, validation, and month-end date clamping."""
    cfg_dir = tmp_path / "cfg"
    cfg_dir.mkdir()
    yaml_file = cfg_dir / "reminders.yaml"
    yaml_file.write_text(
        """
default_notification_hour: 8
default_calendar_duration_minutes: 45
lead_days_by_type:
  insurance: 21
  utility: 5
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("NIDHI_CONFIG_DIR", str(cfg_dir))
    cfg = load_reminder_config()
    assert cfg.default_notification_hour == 8
    assert cfg.lead_days_for("insurance") == 21
    assert cfg.lead_days_for("utility") == 5
    assert cfg.lead_days_for("other") == 3

    assert advance_due_date("2026-01-31", "monthly") == ("2026-02-28", True)
    assert advance_due_date("2028-01-31", "monthly") == ("2028-02-29", True)
    assert advance_due_date("2026-11-15", "quarterly") == ("2027-02-15", True)
    assert advance_due_date("2026-12-25", "yearly") == ("2027-12-25", True)
    assert advance_due_date("2026-12-25", "one_time") == ("2026-12-25", False)

    yaml_file.write_text("default_notification_hour: 25\n", encoding="utf-8")
    with pytest.raises(ValueError, match="default_notification_hour"):
        load_reminder_config()


def test_recurring_bills_crud_mark_paid_and_delete_hooks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify recurring bills CRUD, YAML lead-day defaults, Mark Paid expense commit, and cleanup."""
    database = tmp_path / "bills.db"
    monkeypatch.setenv("NIDHI_DB_PATH", str(database))
    password = "isolated bills owner password"
    configure_auth(database).provision(password)

    async def verify() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            async with app.router.lifespan_context(app):
                assert (await client.get("/api/reminders/bills")).status_code == 401

                session = await client.post("/api/auth/sign-in", json={"password": password})
                session.raise_for_status()
                client.headers["Authorization"] = f"Bearer {session.json()['access_token']}"

                cats = {c["name"]: c for c in (await client.get("/api/categories")).json()}
                bank = (await client.post(
                    "/api/accounts", json={"name": "HDFC Savings", "opening_balance_paise": 500_000}
                )).json()

                # Create a monthly utility bill due in 2 days (should default remind_days_before=3 -> due_soon).
                due_soon_date = (date.today() + timedelta(days=2)).isoformat()
                created_resp = await client.post(
                    "/api/reminders/bills",
                    json={
                        "name": "BESCOM Electricity",
                        "bill_type": "utility",
                        "amount_paise": 180_000,
                        "cadence": "monthly",
                        "next_due_date": due_soon_date,
                        "account_id": bank["id"],
                        "category_id": cats["Utilities"]["id"],
                        "notes": "Account 1234",
                    },
                )
                assert created_resp.status_code == 201
                bill = created_resp.json()
                assert bill["remind_days_before"] == 3
                assert bill["status"] == "due_soon"
                assert bill["category_name"] == "Utilities"

                # Create an overdue one-time insurance renewal (YAML insurance lead days = 15).
                overdue_date = (date.today() - timedelta(days=1)).isoformat()
                ins_resp = await client.post(
                    "/api/reminders/bills",
                    json={
                        "name": "Bike Insurance",
                        "bill_type": "insurance",
                        "amount_paise": 120_000,
                        "cadence": "one_time",
                        "next_due_date": overdue_date,
                        "category_id": cats["Insurance"]["id"],
                    },
                )
                assert ins_resp.status_code == 201
                ins_bill = ins_resp.json()
                assert ins_bill["remind_days_before"] == 15
                assert ins_bill["status"] == "overdue"

                # Reminder config returns YAML defaults.
                cfg_resp = await client.get("/api/reminders/config")
                assert cfg_resp.status_code == 200
                assert cfg_resp.json()["default_notification_hour"] == 9

                # Snooze monthly bill until tomorrow, reject past date, then mark paid clears snooze.
                tomorrow = (date.today() + timedelta(days=1)).isoformat()
                yesterday = (date.today() - timedelta(days=1)).isoformat()
                assert (await client.post(
                    f"/api/reminders/bills/{bill['id']}/snooze",
                    json={"snooze_until": yesterday},
                )).status_code == 409
                snoozed = await client.post(
                    f"/api/reminders/bills/{bill['id']}/snooze",
                    json={"snooze_until": tomorrow},
                )
                assert snoozed.status_code == 200
                assert snoozed.json()["snoozed_until"] == tomorrow

                # Mark monthly bill paid -> creates expense, debits account, advances next_due_date, clears snooze.
                paid_resp = await client.post(
                    f"/api/reminders/bills/{bill['id']}/mark-paid",
                    json={"account_id": bank["id"]},
                )
                assert paid_resp.status_code == 200
                paid = paid_resp.json()
                assert paid["paid_amount_paise"] == 180_000
                assert paid["bill"]["is_active"] is True
                assert paid["bill"]["snoozed_until"] is None
                assert paid["bill"]["next_due_date"] == advance_due_date(due_soon_date, "monthly")[0]
                assert paid["bill"]["last_paid_at"] is not None

                expenses = (await client.get("/api/transactions/expenses")).json()
                assert len(expenses) == 1
                assert expenses[0]["id"] == paid["expense_id"]
                assert expenses[0]["description"] == "BESCOM Electricity"
                assert expenses[0]["category_name"] == "Utilities"
                assert set(expenses[0]["tags"]) == {"utility", "bill"}

                accounts_after = (await client.get("/api/accounts")).json()
                assert accounts_after[0]["balance_paise"] == 320_000

                # Mark one-time bill paid -> marks completed; second mark-paid returns 409.
                ins_paid = await client.post(
                    f"/api/reminders/bills/{ins_bill['id']}/mark-paid",
                    json={"account_id": bank["id"], "amount_paise": 115_000},
                )
                assert ins_paid.status_code == 200
                assert ins_paid.json()["bill"]["is_active"] is False
                assert ins_paid.json()["bill"]["status"] == "completed"
                assert (await client.post(
                    f"/api/reminders/bills/{ins_bill['id']}/mark-paid",
                    json={"account_id": bank["id"]},
                )).status_code == 409

                # Edit monthly bill.
                edited = await client.put(
                    f"/api/reminders/bills/{bill['id']}",
                    json={
                        "name": "BESCOM Home Power",
                        "bill_type": "utility",
                        "amount_paise": 195_000,
                        "cadence": "monthly",
                        "next_due_date": paid["bill"]["next_due_date"],
                        "remind_days_before": 5,
                        "account_id": bank["id"],
                        "category_id": cats["Utilities"]["id"],
                        "notes": "Updated",
                        "is_active": True,
                    },
                )
                assert edited.status_code == 200
                assert edited.json()["name"] == "BESCOM Home Power"
                assert edited.json()["remind_days_before"] == 5

                # Deleting the linked account clears bill.account_id without deleting the bill.
                assert (await client.delete(f"/api/accounts/{bank['id']}")).status_code == 200
                listed = (await client.get("/api/reminders/bills")).json()
                remaining = {b["id"]: b for b in listed}
                assert remaining[bill["id"]]["account_id"] is None

                # Delete bill.
                assert (await client.delete(f"/api/reminders/bills/{bill['id']}")).status_code == 204
                assert (await client.delete(f"/api/reminders/bills/{bill['id']}")).status_code == 404

    asyncio.run(verify())
