"""SQLite persistence for idempotent SMS receipt posting and lookup."""

import sqlite3
from collections.abc import Callable
from pathlib import Path

from app.core.database import connect
from app.core.exceptions import ConflictError
from app.modules.categories import category_map

from .interfaces import AccountDebits
from .models import Expense, Income
from .queries import hydrate_expense, hydrate_income

InsertExpense = Callable[[sqlite3.Connection, int, str, int, str | None, int | None, list[str] | None], Expense]
InsertIncome = Callable[[sqlite3.Connection, int, str, int, str | None, int | None, list[str] | None], Income]


def record_income_sms(
    path: Path,
    insert_income: InsertIncome,
    account_id: int,
    description: str,
    amount_paise: int,
    receipt: str,
    transaction_date: str | None = None,
    category_id: int | None = None,
    tags: list[str] | None = None,
) -> Income:
    """Save a reviewed income alert once and update its bank balance."""
    with connect(path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            """SELECT incomes.* FROM income_sms_receipts
               JOIN incomes ON incomes.id = income_sms_receipts.income_id
               WHERE receipt = ?""",
            (receipt,),
        ).fetchone()
        if existing is not None:
            if existing["account_id"] != account_id or existing["amount_paise"] != amount_paise:
                raise ConflictError("This alert was already recorded with different details.")
            return hydrate_income(existing, category_map(path))
        income = insert_income(connection, account_id, description, amount_paise, transaction_date, category_id, tags)
        connection.execute(
            "INSERT INTO income_sms_receipts (receipt, income_id) VALUES (?, ?)",
            (receipt, income.id),
        )
        return income


def record_expense_sms(
    path: Path,
    bind_account_debits: Callable[[sqlite3.Connection], AccountDebits],
    insert_expense: InsertExpense,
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
    with connect(path) as connection:
        # Lock before checking the receipt so concurrent retries cannot both debit.
        connection.execute("BEGIN IMMEDIATE")
        return _record_expense_sms(
            path, connection, bind_account_debits, insert_expense, account_id, amount_paise, receipt,
            description, expected_account_type, transaction_date, category_id, tags,
        )


def auto_record_expense_sms(
    path: Path,
    bind_account_debits: Callable[[sqlite3.Connection], AccountDebits],
    confirmed_sms_match: Callable[[sqlite3.Connection, str, str, str], int | None],
    insert_expense: InsertExpense,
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
    with connect(path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        account_id = confirmed_sms_match(connection, suffix, bank, account_type)
        if account_id is None:
            return None
        saved_description = description or (
            "Credit-card SMS purchase" if account_type == "credit_card" else "Bank SMS debit"
        )
        return _record_expense_sms(
            path, connection, bind_account_debits, insert_expense, account_id, amount_paise, receipt,
            saved_description, account_type, None, category_id, tags,
        )


def existing_sms_receipts(path: Path, receipts: list[str]) -> set[str]:
    """Return submitted receipt IDs still attached to expense or income rows."""
    if not receipts:
        return set()
    placeholders = ", ".join("?" for _ in receipts)
    query = (
        f"SELECT receipt FROM expense_sms_receipts WHERE receipt IN ({placeholders}) "
        f"UNION SELECT receipt FROM income_sms_receipts WHERE receipt IN ({placeholders})"
    )
    with connect(path) as connection:
        rows = connection.execute(query, (*receipts, *receipts)).fetchall()
    return {row["receipt"] for row in rows}


def _record_expense_sms(
    path: Path,
    connection: sqlite3.Connection,
    bind_account_debits: Callable[[sqlite3.Connection], AccountDebits],
    insert_expense: InsertExpense,
    account_id: int,
    amount_paise: int,
    receipt: str,
    description: str = "Bank SMS debit",
    expected_account_type: str = "bank",
    transaction_date: str | None = None,
    category_id: int | None = None,
    tags: list[str] | None = None,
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
        return hydrate_expense(existing, category_map(path))

    account_type = bind_account_debits(connection).account_type(account_id)
    if account_type != expected_account_type:
        raise ConflictError("Choose an account that matches the alert type.")
    expense = insert_expense(connection, account_id, description, amount_paise, transaction_date, category_id, tags)
    connection.execute(
        "INSERT INTO expense_sms_receipts (receipt, expense_id) VALUES (?, ?)",
        (receipt, expense.id),
    )
    return expense
