"""End-to-end FastAPI + SQLite tests for NidhiWealth."""

from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import db
from backend.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db = tmp_path / "test_nidhi.db"
    monkeypatch.setenv("NIDHI_DB_PATH", str(test_db))
    db.init_db()
    with TestClient(app) as c:
        yield c


def test_starts_empty_with_default_tags(client: TestClient):
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/accounts").json() == []
    assert client.get("/api/transactions").json() == []
    tags = client.get("/api/tags").json()
    tag_names = {t["name"] for t in tags}
    assert {"Entertainment", "Education", "Books", "Utility", "Fuel", "Car/Bike"}.issubset(tag_names)


def test_accounts_transactions_credit_card_and_quotas(client: TestClient):
    today = date.today().isoformat()

    # Create Bank, Credit Card, Cash, and Amazon Pay Wallet
    bank = client.post(
        "/api/accounts",
        json={"name": "HDFC Bank", "account_type": "bank", "institution": "HDFC", "last4": "4521", "balance": 100000},
    ).json()
    card = client.post(
        "/api/accounts",
        json={
            "name": "ICICI Coral",
            "account_type": "credit_card",
            "institution": "ICICI",
            "last4": "9012",
            "balance": 0,
            "credit_limit": 150000,
            "billing_day": 15,
            "due_day": 5,
        },
    ).json()
    cash = client.post(
        "/api/accounts",
        json={"name": "Cash in Hand", "account_type": "cash", "balance": 5000},
    ).json()
    wallet = client.post(
        "/api/accounts",
        json={"name": "Amazon Pay", "account_type": "wallet", "institution": "Amazon", "balance": 2000},
    ).json()

    # Set monthly quotas for Credit / Bank / Cash
    q = client.put(
        "/api/quotas",
        json={"credit_card": 20000, "bank": 30000, "cash": 4000, "wallet": 5000},
    ).json()
    assert {b["key"]: b["quota"] for b in q["buckets"]} == {
        "credit_card": 20000.0,
        "bank": 30000.0,
        "cash": 4000.0,
        "wallet": 5000.0,
    }

    # Credit card spend increases card usage & counts against credit quota
    tx_cc = client.post(
        "/api/transactions",
        json={
            "tx_date": today,
            "tx_type": "expense",
            "amount": 18000,
            "account_id": card["id"],
            "merchant": "Croma Electronics",
            "category": "Shopping",
            "tags": ["Shopping"],
            "payment_mode": "Card",
        },
    ).json()
    assert tx_cc["amount"] == 18000

    # Cash spend reduces cash balance
    client.post(
        "/api/transactions",
        json={
            "tx_date": today,
            "tx_type": "expense",
            "amount": 1200,
            "account_id": cash["id"],
            "merchant": "Local Books & Groceries",
            "category": "Books",
            "tags": ["Books", "Education"],
            "payment_mode": "Cash",
        },
    )

    # Pay partial credit card bill (Bank -> Credit Card transfer)
    pay_res = client.post(
        f"/api/cards/{card['id']}/pay",
        json={"from_account_id": bank["id"], "amount": 10000, "paid_date": today},
    ).json()
    assert pay_res["card"]["balance"] == 8000.0  # 18000 - 10000

    # Check quotas -> Credit Card spent 18000 / 20000 = 90% (warning)
    q_after = client.get("/api/quotas").json()
    cc_bucket = next(b for b in q_after["buckets"] if b["key"] == "credit_card")
    assert cc_bucket["spent"] == 18000.0
    assert cc_bucket["status"] == "warning"

    # Check dashboard summaries across all 4 periods: week / month / qtr / year
    for period in ("week", "month", "qtr", "year"):
        dash = client.get(f"/api/dashboard?period={period}").json()
        assert dash["period"] == period
        # Bank (90000) + Cash (3800) + Wallet (2000) - CC Due (8000) = 87800
        assert dash["overview"]["net_worth"] == 87800.0
        assert len(dash["analytics_bars"]) >= 4


def test_bills_vehicles_reminders_sms_import_and_backup(client: TestClient):
    today = date.today()
    bank = client.post(
        "/api/accounts",
        json={"name": "HDFC Savings", "account_type": "bank", "institution": "HDFC", "last4": "4521", "balance": 50000},
    ).json()

    # Add Electricity bill & mark paid
    bill = client.post(
        "/api/bills",
        json={
            "name": "BESCOM Power",
            "bill_type": "electricity",
            "provider": "BESCOM",
            "consumer_number": "104599",
            "amount": 2200,
            "due_date": (today + timedelta(days=3)).isoformat(),
            "recurrence": "monthly",
            "default_account_id": bank["id"],
        },
    ).json()
    rems = client.get("/api/reminders").json()["unified"]
    assert any(r["source_type"] == "bill" and r["source_id"] == bill["id"] for r in rems)

    paid = client.post(f"/api/bills/{bill['id']}/pay", json={"account_id": bank["id"]}).json()
    assert paid["transaction"]["category"] == "Electricity"
    assert paid["bill"]["due_date"] > bill["due_date"]

    # Add Car and log fuel expense
    car = client.post(
        "/api/vehicles",
        json={
            "name": "Maruti Baleno",
            "vehicle_type": "car",
            "reg_number": "KA-01-AA-1234",
            "fuel_type": "petrol",
            "odometer_km": 15000,
            "insurance_due": (today + timedelta(days=15)).isoformat(),
        },
    ).json()
    client.post(
        "/api/transactions",
        json={
            "tx_date": today.isoformat(),
            "tx_type": "expense",
            "amount": 2500,
            "account_id": bank["id"],
            "merchant": "IndianOil Fuel",
            "category": "Fuel",
            "tags": ["Fuel", "Car/Bike"],
            "vehicle_id": car["id"],
        },
    )
    vehicles = client.get("/api/vehicles").json()
    assert vehicles[0]["total_spend"] == 2500.0

    # SMS Parse + Commit
    parsed = client.post(
        "/api/sms/parse",
        json={"text": "Rs.950.00 debited from A/c XX4521 on 14-Dec-26 to GAIL GAS via UPI Ref 77889911."},
    ).json()
    assert parsed["count"] == 1
    assert parsed["items"][0]["account_id"] == bank["id"]
    commit_res = client.post(
        "/api/sms/commit",
        json={"items": [parsed["items"][0]]},
    ).json()
    assert commit_res["created_count"] == 1

    # CSV Preview + Commit + Duplicate skip
    csv_bytes = b"Date,Narration,Withdrawal Amt.,Deposit Amt.\n14/12/2026,CROSSWORD BOOKS,750.00,\n"
    prev = client.post(
        f"/api/import/preview?account_id={bank['id']}",
        files={"file": ("stmt.csv", csv_bytes, "text/csv")},
    ).json()
    assert len(prev["rows"]) == 1
    imp1 = client.post(
        "/api/import/commit",
        json={"account_id": bank["id"], "source": "csv", "items": prev["rows"], "skip_duplicates": True},
    ).json()
    assert imp1["imported"] == 1
    imp2 = client.post(
        "/api/import/commit",
        json={"account_id": bank["id"], "source": "csv", "items": prev["rows"], "skip_duplicates": True},
    ).json()
    assert imp2["imported"] == 0
    assert imp2["skipped_duplicates"] == 1

    # Full JSON Backup -> Reset -> Restore roundtrip
    backup = client.get("/api/export/json").json()
    assert len(backup["accounts"]) == 1
    assert len(backup["transactions"]) == 4

    client.post("/api/admin/reset")
    assert client.get("/api/accounts").json() == []

    restored = client.post("/api/backup/restore", json={"data": backup, "replace": True}).json()
    assert restored["restored"] is True
    assert len(client.get("/api/accounts").json()) == 1
    assert len(client.get("/api/transactions").json()) == 4
