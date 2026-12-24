"""FastAPI dependency wiring for expense operations."""

from typing import Annotated

from fastapi import Depends, Request

from app.modules.accounts import balances_for_transaction, confirmed_sms_match

from .repository import SQLiteExpenseRepository
from .service import ExpenseService


def get_expense_service(request: Request) -> ExpenseService:
    """Bind expense and account persistence to the application database."""
    return ExpenseService(
        SQLiteExpenseRepository(
            request.app.state.database_path, balances_for_transaction, confirmed_sms_match
        )
    )


ExpenseServiceDep = Annotated[ExpenseService, Depends(get_expense_service)]
