"""SQLite storage owned by the analytics/quotas feature."""

import sqlite3
from pathlib import Path

from app.core.database import connect
from app.core.exceptions import NotFoundError

from .config import load_quota_rules
from .models import SpendingQuota


def _to_quota(row: sqlite3.Row) -> SpendingQuota:
    return SpendingQuota(
        scope=row["scope"],
        label=row["label"],
        limit_paise=row["limit_paise"],
        warn_pct=row["warn_pct"],
        alert_pct=row["alert_pct"],
        updated_at=row["updated_at"],
    )


def initialize_schema(path: Path) -> None:
    """Create the spending_quotas table and seed defaults from quotas.yaml."""
    rules = load_quota_rules()
    with connect(path) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS spending_quotas (
                scope TEXT PRIMARY KEY NOT NULL CHECK (scope IN ('overall', 'bank', 'credit_card')),
                label TEXT NOT NULL CHECK (length(label) BETWEEN 1 AND 40),
                limit_paise INTEGER NOT NULL DEFAULT 0 CHECK (limit_paise >= 0),
                warn_pct INTEGER NOT NULL DEFAULT 80 CHECK (warn_pct BETWEEN 1 AND 200),
                alert_pct INTEGER NOT NULL DEFAULT 100 CHECK (alert_pct BETWEEN 1 AND 200),
                updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
            ) STRICT
        """)
        for rule in rules:
            connection.execute(
                """
                INSERT INTO spending_quotas (scope, label, limit_paise, warn_pct, alert_pct)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(scope) DO UPDATE SET
                    label = excluded.label,
                    warn_pct = excluded.warn_pct,
                    alert_pct = excluded.alert_pct
                """,
                (rule.scope, rule.label, rule.limit_paise, rule.warn_pct, rule.alert_pct),
            )


class SQLiteQuotaRepository:
    """Persist and read monthly spending quotas."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def list_quotas(self) -> list[SpendingQuota]:
        """Return quotas in display order: overall, bank, credit_card."""
        order = {"overall": 0, "bank": 1, "credit_card": 2}
        with connect(self._path) as connection:
            rows = connection.execute(
                "SELECT scope, label, limit_paise, warn_pct, alert_pct, updated_at FROM spending_quotas"
            ).fetchall()
        quotas = [_to_quota(row) for row in rows]
        quotas.sort(key=lambda item: order.get(item.scope, 99))
        return quotas

    def update_limit(self, scope: str, limit_paise: int) -> SpendingQuota:
        """Update the monthly INR limit for a quota scope."""
        with connect(self._path) as connection:
            row = connection.execute(
                """
                UPDATE spending_quotas
                SET limit_paise = ?, updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                WHERE scope = ?
                RETURNING scope, label, limit_paise, warn_pct, alert_pct, updated_at
                """,
                (limit_paise, scope),
            ).fetchone()
        if row is None:
            raise NotFoundError(f"Quota scope '{scope}' not found")
        return _to_quota(row)
