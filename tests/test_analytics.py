"""Integration and unit tests for dashboard analytics, trends, and YAML-backed quotas."""

import asyncio
from pathlib import Path

import httpx
import pytest

from app.main import app
from app.modules.analytics.config import load_quota_rules
from app.modules.auth import configure_auth


def test_quotas_yaml_override_and_validation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """NIDHI_CONFIG_DIR overrides quotas.yaml and rejects invalid scopes/limits."""
    cfg_dir = tmp_path / "cfg"
    cfg_dir.mkdir()
    yaml_file = cfg_dir / "quotas.yaml"
    yaml_file.write_text(
        """
quotas:
  - scope: overall
    label: Monthly Budget
    limit_paise: 5000000
    warn_pct: 75
    alert_pct: 100
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("NIDHI_CONFIG_DIR", str(cfg_dir))
    rules = load_quota_rules()
    assert len(rules) == 1
    assert rules[0].scope == "overall"
    assert rules[0].limit_paise == 5_000_000
    assert rules[0].warn_pct == 75

    yaml_file.write_text("quotas:\n  - scope: invalid_scope\n    limit_paise: 100\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid quota scope"):
        load_quota_rules()


def test_analytics_summary_categories_and_quotas_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify server-calculated totals, trend buckets, category breakdown, and quota updates."""
    database = tmp_path / "analytics.db"
    monkeypatch.setenv("NIDHI_DB_PATH", str(database))
    password = "isolated analytics owner password"
    configure_auth(database).provision(password)

    async def verify() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            async with app.router.lifespan_context(app):
                assert (await client.get("/api/analytics/summary")).status_code == 401
                assert (await client.get("/api/analytics/quotas")).status_code == 401

                session = await client.post("/api/auth/sign-in", json={"password": password})
                session.raise_for_status()
                client.headers["Authorization"] = f"Bearer {session.json()['access_token']}"

                cats = {c["name"]: c for c in (await client.get("/api/categories")).json()}
                bank = (await client.post(
                    "/api/accounts", json={"name": "HDFC Bank", "opening_balance_paise": 500_000}
                )).json()
                card = (await client.post(
                    "/api/accounts",
                    json={
                        "name": "Axis Card",
                        "account_type": "credit_card",
                        "opening_balance_paise": 0,
                        "credit_limit_paise": 200_000,
                        "payment_due_day": 15,
                    },
                )).json()

                # Record income and categorized + uncategorized expenses across bank & card.
                assert (await client.post(
                    "/api/transactions/incomes",
                    json={"account_id": bank["id"], "description": "Salary", "amount_paise": 250_000, "category_id": cats["Salary"]["id"]},
                )).status_code == 201
                assert (await client.post(
                    "/api/transactions/expenses",
                    json={"account_id": bank["id"], "description": "HPCL Petrol", "amount_paise": 60_000, "category_id": cats["Fuel"]["id"]},
                )).status_code == 201
                assert (await client.post(
                    "/api/transactions/expenses",
                    json={"account_id": card["id"], "description": "Swiggy Dinner", "amount_paise": 30_000, "category_id": cats["Dining"]["id"]},
                )).status_code == 201
                assert (await client.post(
                    "/api/transactions/expenses",
                    json={"account_id": bank["id"], "description": "Misc cash item", "amount_paise": 10_000},
                )).status_code == 201

                for range_key in ("1W", "1M", "3M", "6M"):
                    resp = await client.get(f"/api/analytics/summary?range={range_key}")
                    assert resp.status_code == 200
                    body = resp.json()
                    assert body["range_key"] == range_key
                    assert body["income_paise"] == 250_000
                    assert body["spending_paise"] == 100_000
                    assert body["net_paise"] == 150_000
                    assert len(body["trend"]) >= 6
                    assert sum(p["spending_paise"] for p in body["trend"]) == 100_000
                    assert [c["category_name"] for c in body["categories"]] == ["Fuel", "Dining", "Uncategorized"]
                    assert body["categories"][0]["share_pct"] == 60
                    assert body["categories"][1]["share_pct"] == 30
                    assert body["categories"][2]["share_pct"] == 10

                assert (await client.get("/api/analytics/summary?range=2Y")).status_code == 422

                # Quotas default to unset (limit_paise=0).
                quotas = (await client.get("/api/analytics/quotas")).json()
                by_scope = {q["scope"]: q for q in quotas}
                assert by_scope["overall"]["status"] == "unset"
                assert by_scope["overall"]["spent_paise"] == 100_000
                assert by_scope["bank"]["spent_paise"] == 70_000
                assert by_scope["credit_card"]["spent_paise"] == 30_000

                # Update quotas and verify ok / warn / exceeded statuses.
                updated_overall = (await client.put(
                    "/api/analytics/quotas/overall", json={"limit_paise": 100_000}
                )).json()
                assert updated_overall["percent_used"] == 100
                assert updated_overall["status"] == "exceeded"

                updated_bank = (await client.put(
                    "/api/analytics/quotas/bank", json={"limit_paise": 80_000}
                )).json()
                assert updated_bank["percent_used"] == 88
                assert updated_bank["status"] == "warn"

                updated_card = (await client.put(
                    "/api/analytics/quotas/credit_card", json={"limit_paise": 100_000}
                )).json()
                assert updated_card["percent_used"] == 30
                assert updated_card["status"] == "ok"

    asyncio.run(verify())
