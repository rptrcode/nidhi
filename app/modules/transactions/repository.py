"""SQLite storage owned by the expense ledger."""

import sqlite3
from collections.abc import Callable
from pathlib import Path

from app.core.database import connect

from .interfaces import AccountDebits
from .models import Expense


def initialize_schema(path: Path) -> None:
    """Create the ledger without altering an existing accounts database."""
    with connect(path) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY,
                account_id INTEGER NOT NULL CHECK (account_id > 0),
                description TEXT NOT NULL CHECK (length(description) BETWEEN 1 AND 120),
                amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
                recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
            ) STRICT
        """)


class SQLiteExpenseRepository:
    """Use one SQLite transaction for the debit and its ledger entry."""

    def __init__(
        self, path: Path, bind_account_debits: Callable[[sqlite3.Connection], AccountDebits]
    ) -> None:
        self._path = path
        self._bind_account_debits = bind_account_debits

    def record(self, account_id: int, description: str, amount_paise: int) -> Expense:
        """Debit the account and save the expense atomically."""
        with connect(self._path) as connection:
            # Debit first so the balance check and ledger insert share SQLite's write lock.
            self._bind_account_debits(connection).debit(account_id, amount_paise)
            row = connection.execute(
                """
                INSERT INTO expenses (account_id, description, amount_paise)
                VALUES (?, ?, ?)
                RETURNING id, account_id, description, amount_paise, recorded_at
                """,
                (account_id, description, amount_paise),
            ).fetchone()
        return Expense(**dict(row))

    def list_expenses(self) -> list[Expense]:
        """Return saved expenses with newest entries first."""
        with connect(self._path) as connection:
            rows = connection.execute(
                "SELECT id, account_id, description, amount_paise, recorded_at FROM expenses ORDER BY id DESC"
            ).fetchall()
        return [Expense(**dict(row)) for row in rows]
