"""SQLite persistence for statement reminders and recurring bills."""

import sqlite3
from pathlib import Path

from app.core.database import connect
from app.core.exceptions import NotFoundError

from .models import RecurringBill, StatementReminder


def initialize_schema(path: Path) -> None:
    """Create reminder storage without reaching into another module's tables."""
    with connect(path) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS statement_reminders (
                id INTEGER PRIMARY KEY,
                bank TEXT NOT NULL,
                account_suffix TEXT NOT NULL,
                due_date TEXT NOT NULL,
                total_amount_paise INTEGER NOT NULL CHECK(total_amount_paise > 0),
                minimum_amount_paise INTEGER NOT NULL CHECK(minimum_amount_paise >= 0),
                receipt TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS recurring_bills (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
                bill_type TEXT NOT NULL CHECK (
                    bill_type IN ('utility', 'subscription', 'insurance', 'rent', 'loan_emi', 'vehicle', 'other')
                ),
                amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
                cadence TEXT NOT NULL CHECK (
                    cadence IN ('monthly', 'quarterly', 'half_yearly', 'yearly', 'one_time')
                ),
                next_due_date TEXT NOT NULL CHECK (length(next_due_date) = 10),
                remind_days_before INTEGER NOT NULL DEFAULT 3 CHECK (remind_days_before BETWEEN 0 AND 90),
                account_id INTEGER CHECK (account_id IS NULL OR account_id > 0),
                category_id INTEGER CHECK (category_id IS NULL OR category_id > 0),
                notes TEXT NOT NULL DEFAULT '' CHECK (length(notes) <= 200),
                is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
                last_paid_at TEXT,
                snoozed_until TEXT CHECK (snoozed_until IS NULL OR length(snoozed_until) = 10),
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
            ) STRICT
        """)


def clear_bill_account_references(connection: sqlite3.Connection, account_id: int) -> list[str]:
    """Unlink a deleted account from recurring bills without deleting the bills."""
    connection.execute("UPDATE recurring_bills SET account_id = NULL WHERE account_id = ?", (account_id,))
    return []


def clear_bill_category_references(connection: sqlite3.Connection, category_id: int) -> None:
    """Unlink a deleted custom category from recurring bills."""
    connection.execute("UPDATE recurring_bills SET category_id = NULL WHERE category_id = ?", (category_id,))


class SQLiteReminderRepository:
    """Persist parsed card statement reminders and recurring bills."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def create_or_get(self, bank: str, suffix: str, due_date: str, total_paise: int,
                      minimum_paise: int, receipt: str) -> tuple[StatementReminder, bool]:
        with sqlite3.connect(self._path, timeout=10) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT * FROM statement_reminders WHERE receipt = ?", (receipt,),
            ).fetchone()
            if existing is not None:
                return self._model(existing, False), False
            cursor = connection.execute(
                """INSERT INTO statement_reminders
                   (bank, account_suffix, due_date, total_amount_paise, minimum_amount_paise, receipt)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (bank, suffix, due_date, total_paise, minimum_paise, receipt),
            )
            row = connection.execute(
                "SELECT * FROM statement_reminders WHERE id = ?", (cursor.lastrowid,),
            ).fetchone()
            return self._model(row, True), True

    def list_statements(self) -> list[StatementReminder]:
        with sqlite3.connect(self._path, timeout=10) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                "SELECT * FROM statement_reminders ORDER BY due_date, id DESC LIMIT 100",
            ).fetchall()
            return [self._model(row, False) for row in rows]

    def list_bills(self) -> list[RecurringBill]:
        with connect(self._path) as connection:
            rows = connection.execute(
                """
                SELECT id, name, bill_type, amount_paise, cadence, next_due_date,
                       remind_days_before, account_id, category_id, notes, is_active,
                       last_paid_at, snoozed_until, created_at
                FROM recurring_bills
                ORDER BY is_active DESC, next_due_date ASC, id DESC
                """
            ).fetchall()
        return [self._bill(row) for row in rows]

    def get_bill(self, bill_id: int) -> RecurringBill | None:
        with connect(self._path) as connection:
            row = connection.execute(
                """
                SELECT id, name, bill_type, amount_paise, cadence, next_due_date,
                       remind_days_before, account_id, category_id, notes, is_active,
                       last_paid_at, snoozed_until, created_at
                FROM recurring_bills WHERE id = ?
                """,
                (bill_id,),
            ).fetchone()
        return self._bill(row) if row is not None else None

    def create_bill(
        self,
        name: str,
        bill_type: str,
        amount_paise: int,
        cadence: str,
        next_due_date: str,
        remind_days_before: int,
        account_id: int | None,
        category_id: int | None,
        notes: str,
    ) -> RecurringBill:
        with connect(self._path) as connection:
            row = connection.execute(
                """
                INSERT INTO recurring_bills (
                    name, bill_type, amount_paise, cadence, next_due_date,
                    remind_days_before, account_id, category_id, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                RETURNING id, name, bill_type, amount_paise, cadence, next_due_date,
                          remind_days_before, account_id, category_id, notes, is_active,
                          last_paid_at, snoozed_until, created_at
                """,
                (name, bill_type, amount_paise, cadence, next_due_date,
                 remind_days_before, account_id, category_id, notes),
            ).fetchone()
        return self._bill(row)

    def update_bill(
        self,
        bill_id: int,
        name: str,
        bill_type: str,
        amount_paise: int,
        cadence: str,
        next_due_date: str,
        remind_days_before: int,
        account_id: int | None,
        category_id: int | None,
        notes: str,
        is_active: bool,
    ) -> RecurringBill:
        with connect(self._path) as connection:
            row = connection.execute(
                """
                UPDATE recurring_bills
                SET name = ?, bill_type = ?, amount_paise = ?, cadence = ?,
                    next_due_date = ?, remind_days_before = ?, account_id = ?,
                    category_id = ?, notes = ?, is_active = ?, snoozed_until = NULL
                WHERE id = ?
                RETURNING id, name, bill_type, amount_paise, cadence, next_due_date,
                          remind_days_before, account_id, category_id, notes, is_active,
                          last_paid_at, snoozed_until, created_at
                """,
                (name, bill_type, amount_paise, cadence, next_due_date, remind_days_before,
                 account_id, category_id, notes, 1 if is_active else 0, bill_id),
            ).fetchone()
        if row is None:
            raise NotFoundError("Recurring bill not found")
        return self._bill(row)

    def advance_bill_after_payment(
        self,
        bill_id: int,
        next_due_date: str,
        is_active: bool,
    ) -> RecurringBill:
        with connect(self._path) as connection:
            row = connection.execute(
                """
                UPDATE recurring_bills
                SET next_due_date = ?, is_active = ?, snoozed_until = NULL,
                    last_paid_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                WHERE id = ?
                RETURNING id, name, bill_type, amount_paise, cadence, next_due_date,
                          remind_days_before, account_id, category_id, notes, is_active,
                          last_paid_at, snoozed_until, created_at
                """,
                (next_due_date, 1 if is_active else 0, bill_id),
            ).fetchone()
        if row is None:
            raise NotFoundError("Recurring bill not found")
        return self._bill(row)

    def snooze_bill(self, bill_id: int, snoozed_until: str) -> RecurringBill:
        with connect(self._path) as connection:
            row = connection.execute(
                """
                UPDATE recurring_bills
                SET snoozed_until = ?
                WHERE id = ?
                RETURNING id, name, bill_type, amount_paise, cadence, next_due_date,
                          remind_days_before, account_id, category_id, notes, is_active,
                          last_paid_at, snoozed_until, created_at
                """,
                (snoozed_until, bill_id),
            ).fetchone()
        if row is None:
            raise NotFoundError("Recurring bill not found")
        return self._bill(row)

    def delete_bill(self, bill_id: int) -> None:
        with connect(self._path) as connection:
            cursor = connection.execute("DELETE FROM recurring_bills WHERE id = ?", (bill_id,))
        if cursor.rowcount == 0:
            raise NotFoundError("Recurring bill not found")

    @staticmethod
    def _model(row: sqlite3.Row, created: bool) -> StatementReminder:
        return StatementReminder(
            row["id"], row["bank"], row["account_suffix"], row["due_date"],
            row["total_amount_paise"], row["minimum_amount_paise"], row["receipt"], created,
        )

    @staticmethod
    def _bill(row: sqlite3.Row) -> RecurringBill:
        return RecurringBill(
            id=row["id"],
            name=row["name"],
            bill_type=row["bill_type"],
            amount_paise=row["amount_paise"],
            cadence=row["cadence"],
            next_due_date=row["next_due_date"],
            remind_days_before=row["remind_days_before"],
            account_id=row["account_id"],
            category_id=row["category_id"],
            notes=row["notes"],
            is_active=bool(row["is_active"]),
            last_paid_at=row["last_paid_at"],
            snoozed_until=row["snoozed_until"],
            created_at=row["created_at"],
        )
