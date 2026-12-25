"""FastAPI dependency wiring for expense operations."""

from typing import Annotated

from fastapi import Depends, Request

from app.modules.accounts import balances_for_transaction, confirmed_sms_match, sms_match_status
from app.modules.categories import suggest_category

from .repository import SQLiteExpenseRepository
from .service import ExpenseService


def get_expense_service(request: Request) -> ExpenseService:
    """Bind expense, account, and category helpers to the application database."""
    database_path = request.app.state.database_path
    return ExpenseService(
        SQLiteExpenseRepository(
            database_path, balances_for_transaction, confirmed_sms_match
        ),
        lambda suffix, bank, account_type: sms_match_status(database_path, suffix, bank, account_type),
        lambda description, transaction_type: suggest_category(database_path, description, transaction_type),
    )


ExpenseServiceDep = Annotated[ExpenseService, Depends(get_expense_service)]
