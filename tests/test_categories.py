"""Integration and unit tests for YAML-configured categories, tags, and suggestions."""

import asyncio
from pathlib import Path

import httpx
import pytest

from app.main import app
from app.modules.auth import configure_auth
from app.modules.categories.config import load_category_rules


def _setup_auth(database: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("NIDHI_DB_PATH", str(database))
    password = "isolated test owner password"
    configure_auth(database).provision(password)
    return password


async def _sign_in(client: httpx.AsyncClient, password: str) -> None:
    session = await client.post("/api/auth/sign-in", json={"password": password})
    session.raise_for_status()
    client.headers["Authorization"] = f"Bearer {session.json()['access_token']}"


def test_yaml_override_and_validation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """NIDHI_CONFIG_DIR overrides repo categories.yaml and rejects malformed YAML."""
    custom_dir = tmp_path / "cfg"
    custom_dir.mkdir()
    yaml_file = custom_dir / "categories.yaml"
    yaml_file.write_text(
        """
categories:
  - name: Pet Care
    color_hex: "#22c55e"
    icon: heart
    keywords: [vet, petshop]
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("NIDHI_CONFIG_DIR", str(custom_dir))
    rules = load_category_rules()
    assert len(rules) == 1
    assert rules[0].name == "Pet Care"
    assert rules[0].color_hex == "#22C55E"
    assert rules[0].keywords == ("vet", "petshop")

    yaml_file.write_text("categories:\n  - name: Bad\n    color_hex: not-a-color\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid color_hex"):
        load_category_rules()


def test_categories_crud_suggestions_and_ledger_integration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify category seeding, custom CRUD, suggestions, tags, and deletion unlinking."""
    database = tmp_path / "categories.db"
    password = _setup_auth(database, monkeypatch)

    async def verify() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            async with app.router.lifespan_context(app):
                # Unauthenticated probes must fail closed with 401.
                assert (await client.get("/api/categories")).status_code == 401
                assert (await client.post("/api/categories/suggest", json={"description": "Swiggy"})).status_code == 401

                await _sign_in(client, password)

                listed = await client.get("/api/categories")
                assert listed.status_code == 200
                items = listed.json()
                names = {item["name"]: item for item in items}
                assert "Dining" in names
                assert "Fuel" in names
                assert "Insurance" in names
                assert names["Dining"]["is_default"] is True

                # Cannot delete a default category.
                del_default = await client.delete(f"/api/categories/{names['Dining']['id']}")
                assert del_default.status_code == 409

                # Create a custom category and reject case-insensitive duplicate.
                created_resp = await client.post(
                    "/api/categories",
                    json={"name": "Bike Mods", "color_hex": "#1d4ed8", "icon": "car"},
                )
                assert created_resp.status_code == 201
                custom = created_resp.json()
                assert custom["name"] == "Bike Mods"
                assert custom["color_hex"] == "#1D4ED8"
                assert custom["is_default"] is False

                dup = await client.post("/api/categories", json={"name": "bike mods"})
                assert dup.status_code == 409

                # Keyword suggestions from YAML + null fallback for unknown text.
                s1 = await client.post("/api/categories/suggest", json={"description": "Swiggy Instamart order"})
                assert s1.status_code == 200
                assert s1.json()["category_name"] in {"Groceries", "Dining"}

                s2 = await client.post("/api/categories/suggest", json={"description": "HPCL Petrol Bunk"})
                assert s2.status_code == 200
                assert s2.json()["category_name"] == "Fuel"

                s3 = await client.post("/api/categories/suggest", json={"description": "Random Unknown Merchant XYZ"})
                assert s3.status_code == 200
                assert s3.json() == {"category_id": None, "category_name": None, "category_color": None}

                # Create bank account and record categorized & tagged expense + income (exact Android JSON shape).
                acc = (await client.post(
                    "/api/accounts", json={"name": "HDFC Savings", "opening_balance_paise": 500_000}
                )).json()

                # Invalid category_id returns 404 without debiting.
                bad_cat = await client.post(
                    "/api/transactions/expenses",
                    json={
                        "account_id": acc["id"],
                        "description": "Helmet",
                        "amount_paise": 20_000,
                        "category_id": 99999,
                        "tags": ["gear"],
                    },
                )
                assert bad_cat.status_code == 404

                exp_resp = await client.post(
                    "/api/transactions/expenses",
                    json={
                        "account_id": acc["id"],
                        "description": "Exhaust guard",
                        "amount_paise": 25_000,
                        "category_id": custom["id"],
                        "tags": ["Bike", "bike", "  Upgrade "],
                    },
                )
                assert exp_resp.status_code == 201
                exp = exp_resp.json()
                assert exp["category_id"] == custom["id"]
                assert exp["category_name"] == "Bike Mods"
                assert exp["category_color"] == "#1D4ED8"
                assert exp["tags"] == ["bike", "upgrade"]

                inc_resp = await client.post(
                    "/api/transactions/incomes",
                    json={
                        "account_id": acc["id"],
                        "description": "Monthly Salary",
                        "amount_paise": 1_000_000,
                        "category_id": names["Salary"]["id"],
                        "tags": ["payroll"],
                    },
                )
                assert inc_resp.status_code == 201
                inc = inc_resp.json()
                assert inc["category_name"] == "Salary"
                assert inc["tags"] == ["payroll"]

                # Account activity hydrates category_name, category_color, and tags.
                page = (await client.get(f"/api/transactions/expenses/by-account/{acc['id']}")).json()
                by_id = {(row["transaction_type"], row["id"]): row for row in page["items"]}
                assert by_id[("expense", exp["id"])]["category_name"] == "Bike Mods"
                assert by_id[("expense", exp["id"])]["tags"] == ["bike", "upgrade"]
                assert by_id[("income", inc["id"])]["category_name"] == "Salary"

                # Editing updates category and tags.
                edited = (await client.put(
                    f"/api/transactions/expenses/{exp['id']}",
                    json={
                        "description": "Exhaust guard",
                        "amount_paise": 25_000,
                        "category_id": custom["id"],
                        "tags": ["bike", "service"],
                    },
                )).json()
                assert edited["tags"] == ["bike", "service"]

                # Deleting the custom category clears category_id on linked expense without deleting the expense.
                deleted = await client.delete(f"/api/categories/{custom['id']}")
                assert deleted.status_code == 204
                assert (await client.delete(f"/api/categories/{custom['id']}")).status_code == 404

                expenses_after = (await client.get("/api/transactions/expenses")).json()
                assert len(expenses_after) == 1
                assert expenses_after[0]["category_id"] is None
                assert expenses_after[0]["category_name"] is None
                assert expenses_after[0]["tags"] == ["bike", "service"]

                # SMS preview suggests a category from YAML rules.
                sms_preview = await client.post(
                    "/api/transactions/expenses/sms/preview",
                    json={"message": "Rs.450.00 debited from A/c XX4521 to SWIGGY via UPI Ref 123456789012."},
                )
                assert sms_preview.status_code == 200
                assert sms_preview.json()["suggested_category_name"] == "Dining"

    asyncio.run(verify())
