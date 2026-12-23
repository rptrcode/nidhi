"""HTTP endpoints for the manual expense ledger."""

from fastapi import APIRouter, status

from .dependencies import ExpenseServiceDep
from .models import Expense
from .schemas import ExpenseCreate, ExpenseResponse

router = APIRouter(prefix="/api/transactions/expenses", tags=["transactions"])


@router.post("", response_model=ExpenseResponse, status_code=status.HTTP_201_CREATED)
def record_expense(payload: ExpenseCreate, service: ExpenseServiceDep) -> Expense:
    """Record an expense and debit its bank account."""
    return service.record(payload.account_id, payload.description, payload.amount_paise)


@router.get("", response_model=list[ExpenseResponse])
def list_expenses(service: ExpenseServiceDep) -> list[Expense]:
    """List recorded expenses."""
    return service.list_expenses()
