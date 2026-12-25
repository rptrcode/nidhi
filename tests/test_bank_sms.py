"""Verify review and duplicate-safe posting through the protected finance API."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.auth import configure_auth

EXPENSES = "/api/transactions/expenses"
ALERT = "Rs.125.50 debited from A/c XX4521 to DEMO STORE via UPI Ref 634891230122. Avl Bal Rs.874.50."


def test_review_and_concurrent_replay(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    database = tmp_path / "finance.db"
    monkeypatch.setenv("NIDHI_DB_PATH", str(database))
    password = "isolated sms fixture password"
    configure_auth(database).provision(password)
    with TestClient(app) as client:
        assert client.post(f"{EXPENSES}/sms/preview", json={"message": ALERT}).status_code == 401
        token = client.post("/api/auth/sign-in", json={"password": password}).json()["access_token"]
        client.headers["Authorization"] = f"Bearer {token}"
        accounts = [
            client.post("/api/accounts", json={"name": name, "opening_balance_paise": 100_000}).json()
            for name in ("Demo Bank", "Second Bank")
        ]
        payload = {"message": ALERT, "account_id": accounts[0]["id"]}

        assert client.post(f"{EXPENSES}/sms/preview", json={"message": ALERT}).json() == {
            "amount_paise": 12_550, "account_suffix": "4521", "account_type": "bank",
            "bank": None, "suggested_account_id": None, "account_match_count": 0,
            "transaction_type": "expense", "description": None, "transaction_date": None,
            "suggested_category_id": None, "suggested_category_name": None,
        }
        sbi_card_alert = (
            "Rs.790.00 spent on your SBI Credit Card ending 5529 at AMAZONPAYINDIAPRIVA "
            "on 19/12/26. Trxn. not done by you? Report at https\\://sbicard.com/Dispute"
        )
        sbi_preview = client.post(f"{EXPENSES}/sms/preview", json={"message": sbi_card_alert}).json()
        assert sbi_preview["suggested_category_name"] == "Shopping"
        assert sbi_preview["suggested_category_id"] is not None
        assert {k: v for k, v in sbi_preview.items() if k not in {"suggested_category_id", "suggested_category_name"}} == {
            "amount_paise": 79_000, "account_suffix": "5529", "account_type": "credit_card",
            "bank": "SBI", "suggested_account_id": None, "account_match_count": 0,
            "transaction_type": "expense", "description": None, "transaction_date": None,
        }
        assert client.get(EXPENSES).json() == []
        assert client.get("/api/accounts").json() == accounts

        for unsupported in (
            "A/c XX4521 credited by Rs.125.50",
            "A/c XX4521 debited by Rs.125.501",
            f"{ALERT} {ALERT}",
            "Spent Rs.125.50 on Credit Card ending 4521",
        ):
            assert client.post(
                f"{EXPENSES}/sms", json={**payload, "message": unsupported},
            ).status_code == 409
        assert client.get(EXPENSES).json() == []

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(client.post, f"{EXPENSES}/sms", json=payload)
            retry = executor.submit(
                client.post, f"{EXPENSES}/sms",
                json={**payload, "message": ALERT.lower().replace(" ", "  ")},
            )
            responses = [first.result(), retry.result()]
        for response in responses:
            response.raise_for_status()
        assert responses[0].json() == responses[1].json()
        assert client.post(
            f"{EXPENSES}/sms", json={**payload, "account_id": accounts[1]["id"]},
        ).status_code == 409
        assert client.get(EXPENSES).json() == [responses[0].json()]
        assert client.get("/api/accounts").json() == [
            {**accounts[0], "balance_paise": 87_450}, accounts[1],
        ]

    with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as client:
        retried = client.post(f"{EXPENSES}/sms", json=payload)
        retried.raise_for_status()
        assert retried.json() == responses[0].json()


def test_captured_replay_and_unique_sms_match(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    database = tmp_path / "capture.db"
    monkeypatch.setenv("NIDHI_DB_PATH", str(database))
    password = "isolated capture fixture password"
    configure_auth(database).provision(password)
    with TestClient(app) as client:
        token = client.post("/api/auth/sign-in", json={"password": password}).json()["access_token"]
        client.headers["Authorization"] = f"Bearer {token}"
        match_url = "/api/accounts/sms-match"
        assert client.post(match_url, json={"suffix": "0452"}).json() == {"account_id": None}
        account_input = {"name": "Salary Account", "opening_balance_paise": 100_000, "sms_suffix": "4521"}
        client.post("/api/accounts", json=account_input).raise_for_status()
        account, = client.get("/api/accounts").json()
        assert client.post(match_url, json={"suffix": "4521"}).json() == {"account_id": account["id"]}
        assert client.post("/api/accounts", json={**account_input, "sms_suffix": 4521}).status_code == 422
        client.post("/api/accounts", json={**account_input, "name": "Second Bank"}).raise_for_status()
        assert client.post(match_url, json={"suffix": "4521"}).json() == {"account_id": None}

        receipt = sha256(" ".join(ALERT.split()).casefold().encode()).hexdigest()
        # Mirror every field sent by Android's BankSmsApi.saveCaptured request.
        payload = {
            "account_id": account["id"],
            "amount_paise": 12_550,
            "receipt": receipt,
            "account_type": "bank",
            "transaction_type": "expense",
            "description": "Demo SMS capture",
            "transaction_date": "2026-12-24",
        }
        captured_url = f"{EXPENSES}/sms/captured"
        saved = client.post(captured_url, json=payload)
        saved.raise_for_status()
        assert client.post(captured_url, json=payload).json() == saved.json()
        assert client.post(
            f"{EXPENSES}/sms", json={"message": ALERT, "account_id": account["id"]},
        ).json() == saved.json()
        assert client.post(captured_url, json={**payload, "amount_paise": 100}).status_code == 409
        assert client.get(EXPENSES).json() == [saved.json()]
        assert client.get("/api/accounts").json()[0]["balance_paise"] == 87_450


def test_captured_card_purchase_is_saved_against_card_account(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "captured-card.db"
    monkeypatch.setenv("NIDHI_DB_PATH", str(database))
    password = "isolated card capture password"
    configure_auth(database).provision(password)
    with TestClient(app) as client:
        signed_in = client.post("/api/auth/sign-in", json={"password": password})
        signed_in.raise_for_status()
        client.headers["Authorization"] = f"Bearer {signed_in.json()['access_token']}"
        card_response = client.post("/api/accounts", json={
            "name": "Axis 7131", "account_type": "credit_card", "sms_suffix": "7131",
            "opening_balance_paise": 0, "credit_limit_paise": 100_000, "payment_due_day": 12,
        })
        card_response.raise_for_status()
        card = card_response.json()
        assert client.post("/api/accounts/sms-match", json={
            "suffix": "7131", "bank": "AXIS", "account_type": "credit_card",
        }).json() == {"account_id": card["id"]}

        payload = {
            "account_id": card["id"], "amount_paise": 22_000,
            "receipt": "a" * 64, "account_type": "credit_card", "description": "Demo Merchant",
        }
        saved = client.post(f"{EXPENSES}/sms/captured", json=payload)
        saved.raise_for_status()
        assert saved.json()["description"] == "Demo Merchant"
        assert client.post(f"{EXPENSES}/sms/captured", json=payload).json() == saved.json()
        assert client.get(EXPENSES).json() == [saved.json()]
        assert client.get("/api/accounts").json()[0]["balance_paise"] == 22_000


def test_recognized_sender_disambiguates_saved_suffix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "sender-links.db"
    monkeypatch.setenv("NIDHI_DB_PATH", str(database))
    password = "isolated sender link password"
    configure_auth(database).provision(password)
    with TestClient(app) as client:
        response = client.post("/api/auth/sign-in", json={"password": password})
        response.raise_for_status()
        client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
        accounts = [
            client.post("/api/accounts", json={"name": name, "sms_suffix": "4521"}).json()
            for name in ("Axis Salary", "HDFC Savings", "Unlinked Bank")
        ]
        axis, hdfc, unlinked = [account["id"] for account in accounts]
        match_url = "/api/accounts/sms-match"

        def link(account_id: int, bank: str, suffix: str = "4521"):
            return client.post(f"/api/accounts/{account_id}/sms-link", json={"bank": bank, "suffix": suffix})

        def match(bank: str, suffix: str = "4521"):
            response = client.post(match_url, json={"bank": bank, "suffix": suffix})
            response.raise_for_status()
            return response.json()["account_id"]

        assert match("AXIS") is None
        assert link(axis, "AXIS").json() == {"account_id": axis}
        assert link(hdfc, "HDFC").json() == {"account_id": hdfc}
        assert match("AXIS") == axis
        assert match("HDFC") == hdfc
        assert match("AXIS", "0452") is None
        assert link(999, "AXIS").status_code == 404
        assert link(unlinked, "UNKNOWN").status_code == 422
        assert link(unlinked, "AXIS").json() == {"account_id": unlinked}
        assert match("AXIS") is None
        assert match("HDFC") == hdfc
        assert link(unlinked, "AXIS", "0452").json() == {"account_id": unlinked}
        assert match("AXIS") == axis
        assert match("AXIS", "0452") == unlinked
        assert client.get(EXPENSES).json() == []

    with TestClient(app, headers=client.headers) as reopened:
        response = reopened.post(match_url, json={"bank": "HDFC", "suffix": "4521"})
        response.raise_for_status()
        assert response.json() == {"account_id": hdfc}


def test_unattended_sms_requires_unique_confirmed_link(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "auto-sms.db"
    monkeypatch.setenv("NIDHI_DB_PATH", str(database))
    password = "isolated unattended sms password"
    configure_auth(database).provision(password)
    url = f"{EXPENSES}/sms/captured/auto"
    payload = {"suffix": "4521", "bank": "AXIS", "receipt": "a" * 64, "amount_paise": 12_550}
    with TestClient(app) as client:
        assert client.post(url, json=payload).status_code == 401
        signed_in = client.post("/api/auth/sign-in", json={"password": password})
        signed_in.raise_for_status()
        client.headers["Authorization"] = f"Bearer {signed_in.json()['access_token']}"
        first, second = [
            client.post("/api/accounts", json={
                "name": name, "opening_balance_paise": 100_000, "sms_suffix": "4521",
            }).json()
            for name in ("First", "Second")
        ]

        def link(account: dict, bank: str) -> None:
            client.post(f"/api/accounts/{account['id']}/sms-link", json={
                "suffix": "4521", "bank": bank,
            }).raise_for_status()

        assert client.post(url, json=payload).json() == {"expense": None}
        link(first, "AXIS")
        assert client.post(url, json={**payload, "bank": None}).json() == {"expense": None}
        link(second, "AXIS")
        assert client.post(url, json=payload).json() == {"expense": None}
        assert client.get(EXPENSES).json() == []
        assert client.get("/api/accounts").json() == [first, second]

        link(second, "HDFC")
        with ThreadPoolExecutor(max_workers=2) as executor:
            requests = [executor.submit(client.post, url, json=payload) for _ in range(2)]
        saved, replay = [request.result().json()["expense"] for request in requests]
        assert saved == replay
        assert saved["account_id"] == first["id"]
        assert saved["amount_paise"] == 12_550

    with TestClient(app, headers=client.headers) as restarted:
        assert restarted.post(url, json=payload).json() == {"expense": saved}
        assert restarted.post(url, json={**payload, "bank": "HDFC"}).status_code == 409
        assert restarted.get(EXPENSES).json() == [saved]
        assert restarted.get("/api/accounts").json() == [
            {**first, "balance_paise": 87_450}, second,
        ]
