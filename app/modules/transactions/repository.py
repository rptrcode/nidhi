"""SQLite storage owned by the expense ledger."""

import sqlite3
from collections.abc import Callable
from pathlib import Path

from app.core.database import connect
from app.core.exceptions import NotFoundError
from app.modules.categories import category_exists, category_map

from . import queries, sms_repository
from .interfaces import AccountDebits
from .models import AccountTransaction, CardPayment, Expense, Income


def delete_account_records(connection: sqlite3.Connection, account_id: int) -> list[str]:
    """Delete ledger data for one account and return its SMS receipt IDs.

    The caller owns the SQLite transaction so account and ledger cleanup commit
    together. Receipt IDs let the Android client forget only the deleted
    account's device-side import markers.
    """
    receipts = connection.execute(
        """
        SELECT receipt FROM expense_sms_receipts
        JOIN expenses ON expenses.id = expense_sms_receipts.expense_id
        WHERE expenses.account_id = ?
        UNION ALL
        SELECT receipt FROM income_sms_receipts
        JOIN incomes ON incomes.id = income_sms_receipts.income_id
        WHERE incomes.account_id = ?
        """,
        (account_id, account_id),
    ).fetchall()
    connection.execute(
        "DELETE FROM expense_sms_receipts WHERE expense_id IN "
        "(SELECT id FROM expenses WHERE account_id = ?)", (account_id,),
    )
    connection.execute(
        "DELETE FROM income_sms_receipts WHERE income_id IN "
        "(SELECT id FROM incomes WHERE account_id = ?)", (account_id,),
    )
    connection.execute("DELETE FROM expenses WHERE account_id = ?", (account_id,))
    connection.execute("DELETE FROM incomes WHERE account_id = ?", (account_id,))
    connection.execute(
        "DELETE FROM card_payments WHERE source_account_id = ? OR card_account_id = ?",
        (account_id, account_id),
    )
    return [row["receipt"] for row in receipts]


def clear_category_references(connection: sqlite3.Connection, category_id: int) -> None:
    """Unlink a deleted custom category from expenses and incomes atomically."""
    connection.execute("UPDATE expenses SET category_id = NULL WHERE category_id = ?", (category_id,))
    connection.execute("UPDATE incomes SET category_id = NULL WHERE category_id = ?", (category_id,))


def initialize_schema(path: Path) -> None:
    """Create the ledger without altering an existing accounts database."""
    with connect(path) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY,
                account_id INTEGER NOT NULL CHECK (account_id > 0),
                description TEXT NOT NULL CHECK (length(description) BETWEEN 1 AND 120),
                amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
                recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                category_id INTEGER CHECK (category_id IS NULL OR category_id > 0),
                tags TEXT NOT NULL DEFAULT ''
            ) STRICT
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS card_payments (
                id INTEGER PRIMARY KEY,
                source_account_id INTEGER NOT NULL,
                card_account_id INTEGER NOT NULL,
                amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
                recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                CHECK (source_account_id <> card_account_id)
            ) STRICT
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS expense_sms_receipts (
                receipt TEXT PRIMARY KEY NOT NULL,
                expense_id INTEGER NOT NULL UNIQUE REFERENCES expenses(id)
            ) STRICT
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS incomes (
                id INTEGER PRIMARY KEY,
                account_id INTEGER NOT NULL CHECK (account_id > 0),
                description TEXT NOT NULL CHECK (length(description) BETWEEN 1 AND 120),
                amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
                recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                category_id INTEGER CHECK (category_id IS NULL OR category_id > 0),
                tags TEXT NOT NULL DEFAULT ''
            ) STRICT
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS income_sms_receipts (
                receipt TEXT PRIMARY KEY NOT NULL,
                income_id INTEGER NOT NULL UNIQUE REFERENCES incomes(id) ON DELETE CASCADE
            ) STRICT
        """)


class SQLiteExpenseRepository:
    """Use one SQLite transaction for the debit and its ledger entry."""

    def __init__(
        self,
        path: Path,
        bind_account_debits: Callable[[sqlite3.Connection], AccountDebits],
        confirmed_sms_match: Callable[[sqlite3.Connection, str, str, str], int | None],
    ) -> None:
        self._path = path
        self._bind_account_debits = bind_account_debits
        self._confirmed_sms_match = confirmed_sms_match

    def _validate_category(self, category_id: int | None) -> None:
        if category_id is not None and not category_exists(self._path, category_id):
            raise NotFoundError("Category not found")

    def record(
        self,
        account_id: int,
        description: str,
        amount_paise: int,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Expense:
        """Debit the account and save the expense atomically."""
        self._validate_category(category_id)
        with connect(self._path) as connection:
            return self._insert(connection, account_id, description, amount_paise, None, category_id, tags)

    def record_income(
        self,
        account_id: int,
        description: str,
        amount_paise: int,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Income:
        """Credit a bank account and save income atomically."""
        self._validate_category(category_id)
        with connect(self._path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            return self._insert_income(connection, account_id, description, amount_paise, None, category_id, tags)

    def record_income_sms(
        self,
        account_id: int,
        description: str,
        amount_paise: int,
        receipt: str,
        transaction_date: str | None = None,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Income:
        """Save a reviewed income alert once and update its bank balance."""
        self._validate_category(category_id)
        return sms_repository.record_income_sms(
            self._path, self._insert_income, account_id, description, amount_paise,
            receipt, transaction_date, category_id, tags,
        )

    def _insert_income(
        self,
        connection: sqlite3.Connection,
        account_id: int,
        description: str,
        amount_paise: int,
        transaction_date: str | None = None,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Income:
        self._bind_account_debits(connection).credit(account_id, amount_paise)
        encoded_tags = queries.encode_tags(tags)
        if transaction_date:
            row = connection.execute(
                """INSERT INTO incomes (account_id, description, amount_paise, recorded_at, category_id, tags)
                   VALUES (?, ?, ?, ?, ?, ?)
                   RETURNING id, account_id, description, amount_paise, recorded_at, category_id, tags""",
                (account_id, description, amount_paise, f"{transaction_date}T12:00:00Z", category_id, encoded_tags),
            ).fetchone()
        else:
            row = connection.execute(
                """INSERT INTO incomes (account_id, description, amount_paise, category_id, tags)
                   VALUES (?, ?, ?, ?, ?)
                   RETURNING id, account_id, description, amount_paise, recorded_at, category_id, tags""",
                (account_id, description, amount_paise, category_id, encoded_tags),
            ).fetchone()
        return queries.hydrate_income(row, category_map(self._path))

    def update_expense(
        self,
        expense_id: int,
        description: str,
        amount_paise: int,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Expense:
        """Edit a purchase and reconcile its balance in one write transaction."""
        self._validate_category(category_id)
        encoded_tags = queries.encode_tags(tags)
        with connect(self._path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()
            if row is None:
                raise NotFoundError("Expense not found")
            balance = self._bind_account_debits(connection)
            difference = amount_paise - row["amount_paise"]
            if difference > 0:
                balance.debit(row["account_id"], difference)
            elif difference < 0:
                balance.reverse_debit(row["account_id"], -difference)
            updated = connection.execute(
                "UPDATE expenses SET description = ?, amount_paise = ?, category_id = ?, tags = ? WHERE id = ? "
                "RETURNING id, account_id, description, amount_paise, recorded_at, category_id, tags",
                (description, amount_paise, category_id, encoded_tags, expense_id),
            ).fetchone()
            return queries.hydrate_expense(updated, category_map(self._path))

    def update_income(
        self,
        income_id: int,
        description: str,
        amount_paise: int,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Income:
        """Edit income and reconcile its bank balance atomically."""
        self._validate_category(category_id)
        encoded_tags = queries.encode_tags(tags)
        with connect(self._path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT * FROM incomes WHERE id = ?", (income_id,)).fetchone()
            if row is None:
                raise NotFoundError("Income not found")
            balance = self._bind_account_debits(connection)
            difference = amount_paise - row["amount_paise"]
            if difference > 0:
                balance.credit(row["account_id"], difference)
            elif difference < 0:
                balance.debit(row["account_id"], -difference)
            updated = connection.execute(
                "UPDATE incomes SET description = ?, amount_paise = ?, category_id = ?, tags = ? WHERE id = ? "
                "RETURNING id, account_id, description, amount_paise, recorded_at, category_id, tags",
                (description, amount_paise, category_id, encoded_tags, income_id),
            ).fetchone()
            return queries.hydrate_income(updated, category_map(self._path))

    def record_sms(
        self,
        account_id: int,
        amount_paise: int,
        receipt: str,
        description: str = "Bank SMS debit",
        expected_account_type: str = "bank",
        transaction_date: str | None = None,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Expense:
        """Save a receipt, ledger entry, and debit together."""
        self._validate_category(category_id)
        return sms_repository.record_expense_sms(
            self._path, self._bind_account_debits, self._insert, account_id, amount_paise,
            receipt, description, expected_account_type, transaction_date, category_id, tags,
        )

    def auto_record_sms(
        self,
        suffix: str,
        bank: str,
        amount_paise: int,
        receipt: str,
        account_type: str = "bank",
        description: str | None = None,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Expense | None:
        """Resolve the current link and post under the same write lock."""
        self._validate_category(category_id)
        return sms_repository.auto_record_expense_sms(
            self._path, self._bind_account_debits, self._confirmed_sms_match, self._insert,
            suffix, bank, amount_paise, receipt, account_type, description, category_id, tags,
        )

    def _insert(
        self,
        connection: sqlite3.Connection,
        account_id: int,
        description: str,
        amount_paise: int,
        transaction_date: str | None = None,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Expense:
        self._bind_account_debits(connection).debit(account_id, amount_paise)
        encoded_tags = queries.encode_tags(tags)
        if transaction_date:
            row = connection.execute(
                """INSERT INTO expenses (account_id, description, amount_paise, recorded_at, category_id, tags)
                   VALUES (?, ?, ?, ?, ?, ?)
                   RETURNING id, account_id, description, amount_paise, recorded_at, category_id, tags""",
                (account_id, description, amount_paise, f"{transaction_date}T12:00:00Z", category_id, encoded_tags),
            ).fetchone()
        else:
            row = connection.execute(
                """INSERT INTO expenses (account_id, description, amount_paise, category_id, tags)
                   VALUES (?, ?, ?, ?, ?)
                   RETURNING id, account_id, description, amount_paise, recorded_at, category_id, tags""",
                (account_id, description, amount_paise, category_id, encoded_tags),
            ).fetchone()
        return queries.hydrate_expense(row, category_map(self._path))

    def list_expenses(self) -> list[Expense]:
        """Return saved expenses with newest entries first."""
        return queries.list_expenses(self._path)

    def list_incomes(self) -> list[Income]:
        """Return saved income records with newest entries first."""
        return queries.list_incomes(self._path)

    def sms_receipts(self, receipts: list[str]) -> set[str]:
        """Return submitted receipt IDs still attached to expense or income rows."""
        return sms_repository.existing_sms_receipts(self._path, receipts)

    def list_account_expenses(self, account_id: int, limit: int, offset: int) -> tuple[list[AccountTransaction], bool]:
        """Read one account's newest expenses, incomes, and card payments in page order."""
        return queries.list_account_activity(self._path, account_id, limit, offset)

    def pay_card(self, source_account_id: int, card_account_id: int, amount_paise: int) -> CardPayment:
        """Commit bank debit, card credit, and payment row atomically."""
        with connect(self._path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            balances = self._bind_account_debits(connection)
            balances.pay_card(source_account_id, card_account_id, amount_paise)
            row = connection.execute(
                "INSERT INTO card_payments (source_account_id, card_account_id, amount_paise) "
                "VALUES (?, ?, ?) RETURNING id, source_account_id, card_account_id, amount_paise, recorded_at",
                (source_account_id, card_account_id, amount_paise),
            ).fetchone()
            return CardPayment(**dict(row))
