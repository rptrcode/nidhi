"""Verify the OCI Caddy allowlist covers every registered FastAPI route."""

import asyncio
from fnmatch import fnmatchcase
from pathlib import Path
import re

import httpx
import pytest

from app.main import app
from app.modules.auth import configure_auth

CADDYFILE_PATH = Path(__file__).resolve().parents[1] / "deploy" / "oci" / "Nidhi.Caddyfile"
PATH_PARAM_PATTERN = re.compile(r"\{[^/]+\}")


def _extract_caddy_allowlist(caddyfile: Path) -> list[str]:
    """Return the path patterns declared in the @nidhi Caddy matcher."""
    text = caddyfile.read_text(encoding="utf-8")
    match = re.search(r"@nidhi\s*\{[^}]*?\bpath\s+([^\n}]+)", text, re.DOTALL)
    assert match is not None, "Could not find @nidhi path matcher in Nidhi.Caddyfile"
    return match.group(1).split()


def _iter_registered_paths(routes, prefix: str = "") -> set[str]:
    """Recursively collect all registered FastAPI route paths."""
    collected: set[str] = set()
    for route in routes:
        if hasattr(route, "original_router"):
            sub_prefix = prefix + getattr(route.include_context, "prefix", "")
            collected.update(_iter_registered_paths(route.original_router.routes, sub_prefix))
        elif hasattr(route, "path") and hasattr(route, "methods"):
            collected.add(prefix + route.path)
    return collected


def _matches_caddy_allowlist(request_path: str, patterns: list[str]) -> bool:
    """Evaluate Caddy v2 path wildcard matching against the allowlist."""
    return any(fnmatchcase(request_path, pattern) for pattern in patterns)


def test_caddy_allowlist_covers_every_registered_fastapi_route() -> None:
    """Every FastAPI endpoint must be reachable through the OCI Caddy allowlist."""
    patterns = _extract_caddy_allowlist(CADDYFILE_PATH)
    registered_paths = _iter_registered_paths(app.routes)
    assert registered_paths, "Expected registered FastAPI routes"

    missing = []
    for route_path in sorted(registered_paths):
        concrete_path = PATH_PARAM_PATTERN.sub("1", route_path)
        if not _matches_caddy_allowlist(concrete_path, patterns):
            missing.append(route_path)

    assert not missing, f"Routes missing from deploy/oci/Nidhi.Caddyfile: {missing}"


@pytest.mark.parametrize(
    "allowed_web_path",
    [
        "/",
        "/static/manifest.json",
        "/static/js/app.js",
        "/static/css/base.css",
    ],
)
def test_caddy_allowlist_permits_web_shell_and_static_assets(allowed_web_path: str) -> None:
    """Desktop web shell and static assets must be reachable through Caddy."""
    patterns = _extract_caddy_allowlist(CADDYFILE_PATH)
    assert _matches_caddy_allowlist(allowed_web_path, patterns)


@pytest.mark.parametrize(
    "blocked_path",
    [
        "/docs",
        "/redoc",
        "/openapi.json",
        "/admin",
        "/api/unknown",
        "/api/transactions/unknown",
        "/api/reminders/unknown",
    ],
)
def test_caddy_allowlist_rejects_unexpected_and_doc_paths(blocked_path: str) -> None:
    """Docs and unexpected paths must stay outside the @nidhi allowlist."""
    patterns = _extract_caddy_allowlist(CADDYFILE_PATH)
    assert not _matches_caddy_allowlist(blocked_path, patterns)


def test_newly_allowlisted_protected_routes_require_owner_auth(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Protected income, card-payment, and reminder routes must reject unauthenticated calls."""
    database = tmp_path / "finance.db"
    monkeypatch.setenv("NIDHI_DB_PATH", str(database))
    configure_auth(database).provision("isolated test owner password")

    async def verify() -> None:
        async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            assert (await client.get("/api/transactions/incomes")).status_code == 401
            assert (await client.post("/api/transactions/incomes", json={})).status_code == 401
            assert (await client.put("/api/transactions/incomes/1", json={})).status_code == 401
            assert (await client.post("/api/transactions/card-payments", json={})).status_code == 401
            assert (await client.get("/api/reminders/statements")).status_code == 401
            assert (await client.post("/api/reminders/statements", json={})).status_code == 401
            assert (await client.get("/api/reminders/bills")).status_code == 401
            assert (await client.post("/api/reminders/bills", json={})).status_code == 401
            assert (await client.get("/api/reminders/config")).status_code == 401
            assert (await client.get("/api/categories")).status_code == 401
            assert (await client.post("/api/categories", json={})).status_code == 401
            assert (await client.post("/api/categories/suggest", json={})).status_code == 401
            assert (await client.get("/api/analytics/summary")).status_code == 401
            assert (await client.get("/api/analytics/quotas")).status_code == 401
            assert (await client.put("/api/analytics/quotas/overall", json={})).status_code == 401

    asyncio.run(verify())
