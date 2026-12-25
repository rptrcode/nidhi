"""Public startup and HTTP integration for transactions."""

from pathlib import Path

from app.modules.accounts import balances_for_transaction, confirmed_sms_match

from .models import Expense, Income
from .queries import list_expenses, list_incomes
from .repository import SQLiteExpenseRepository, clear_category_references, delete_account_records, initialize_schema
from .router import incomes_router, payments_router, router


def record_expense(
    path: Path,
    account_id: int,
    description: str,
    amount_paise: int,
    category_id: int | None = None,
    tags: list[str] | None = None,
) -> Expense:
    """Record a committed expense atomically for cross-module workflows (e.g. bill mark-paid)."""
    return SQLiteExpenseRepository(path, balances_for_transaction, confirmed_sms_match).record(
        account_id, description, amount_paise, category_id, tags
    )


__all__ = [
    "Expense",
    "Income",
    "clear_category_references",
    "delete_account_records",
    "incomes_router",
    "initialize_schema",
    "list_expenses",
    "list_incomes",
    "payments_router",
    "record_expense",
    "router",
]
