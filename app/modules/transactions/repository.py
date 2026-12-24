"""SQLite storage owned by the expense ledger."""

import sqlite3
from collections.abc import Callable
from pathlib import Path

from app.core.database import connect
from app.core.exceptions import ConflictError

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

        connection.execute("""
            CREATE TABLE IF NOT EXISTS expense_sms_receipts (
                receipt TEXT PRIMARY KEY NOT NULL,
                expense_id INTEGER NOT NULL UNIQUE REFERENCES expenses(id)
            ) STRICT
        """)


def legacy_sms_schema(schema: list[tuple]) -> list[tuple]:
    """Return the pre-SMS schema accepted for restoring older snapshots."""
    return [entry for entry in schema if entry[2] != "expense_sms_receipts"]


class SQLiteExpenseRepository:
    """Use one SQLite transaction for the debit and its ledger entry."""

    def __init__(
        self,
        path: Path,
        bind_account_debits: Callable[[sqlite3.Connection], AccountDebits],
        confirmed_sms_match: Callable[[sqlite3.Connection, str, str], int | None],
    ) -> None:
        self._path = path
        self._bind_account_debits = bind_account_debits
        self._confirmed_sms_match = confirmed_sms_match

    def record(self, account_id: int, description: str, amount_paise: int) -> Expense:
        """Debit the account and save the expense atomically."""
        with connect(self._path) as connection:
            return self._insert(connection, account_id, description, amount_paise)

    def record_sms(self, account_id: int, amount_paise: int, receipt: str) -> Expense:
        """Save a receipt, ledger entry, and debit together."""
        with connect(self._path) as connection:
            # Lock before checking the receipt so concurrent retries cannot both debit.
            connection.execute("BEGIN IMMEDIATE")
            return self._record_sms(connection, account_id, amount_paise, receipt)

    def auto_record_sms(
        self, suffix: str, bank: str, amount_paise: int, receipt: str
    ) -> Expense | None:
        """Resolve the current link and post under the same write lock."""
        with connect(self._path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            account_id = self._confirmed_sms_match(connection, suffix, bank)
            if account_id is None:
                return None
            return self._record_sms(connection, account_id, amount_paise, receipt)

    def _record_sms(
        self, connection: sqlite3.Connection, account_id: int, amount_paise: int, receipt: str
    ) -> Expense:
        existing = connection.execute(
            """
            SELECT expenses.* FROM expense_sms_receipts
            JOIN expenses ON expenses.id = expense_sms_receipts.expense_id
            WHERE receipt = ?
            """,
            (receipt,),
        ).fetchone()
        if existing is not None:
            if existing["account_id"] != account_id:
                raise ConflictError("This alert is already recorded against another account.")
            if existing["amount_paise"] != amount_paise:
                raise ConflictError("This alert was already recorded with another amount.")
            return Expense(**dict(existing))

        expense = self._insert(connection, account_id, "Bank SMS debit", amount_paise)
        connection.execute(
            "INSERT INTO expense_sms_receipts (receipt, expense_id) VALUES (?, ?)",
            (receipt, expense.id),
        )
        return expense

    def _insert(
        self, connection: sqlite3.Connection, account_id: int, description: str, amount_paise: int
    ) -> Expense:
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
