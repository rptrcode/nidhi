"""HTTP endpoints for the manual expense ledger."""

from fastapi import APIRouter, status

from .dependencies import ExpenseServiceDep
from .models import BankSmsPreview, Expense
from .schemas import (
    BankSmsCommit,
    BankSmsInput,
    BankSmsPreviewResponse,
    CapturedBankSmsAutoPost,
    CapturedBankSmsAutoResult,
    CapturedBankSmsCommit,
    ExpenseCreate,
    ExpenseResponse,
)

router = APIRouter(prefix="/api/transactions/expenses", tags=["transactions"])


@router.post("", response_model=ExpenseResponse, status_code=status.HTTP_201_CREATED)
def record_expense(payload: ExpenseCreate, service: ExpenseServiceDep) -> Expense:
    """Record an expense and debit its bank account."""
    return service.record(payload.account_id, payload.description, payload.amount_paise)


@router.get("", response_model=list[ExpenseResponse])
def list_expenses(service: ExpenseServiceDep) -> list[Expense]:
    """List recorded expenses."""
    return service.list_expenses()


@router.post("/sms/preview", response_model=BankSmsPreviewResponse)
def preview_sms(payload: BankSmsInput, service: ExpenseServiceDep) -> BankSmsPreview:
    """Preview a supported bank debit without writing records."""
    return service.preview_sms(payload.message)


@router.post("/sms", response_model=ExpenseResponse)
def record_sms(payload: BankSmsCommit, service: ExpenseServiceDep) -> Expense:
    """Confirm a pasted bank debit against the chosen account."""
    return service.record_sms(payload.message, payload.account_id)


@router.post("/sms/captured", response_model=ExpenseResponse)
def record_captured_sms(payload: CapturedBankSmsCommit, service: ExpenseServiceDep) -> Expense:
    """Confirm an incoming bank debit against the chosen account."""
    return service.record_captured_sms(payload.account_id, payload.amount_paise, payload.receipt)

@router.post("/sms/captured/auto", response_model=CapturedBankSmsAutoResult)
def auto_record_captured_sms(
    payload: CapturedBankSmsAutoPost, service: ExpenseServiceDep
) -> CapturedBankSmsAutoResult:
    """Attempt to post a captured debit using an owner-confirmed link."""
    expense = service.auto_record_sms(payload.suffix, payload.bank, payload.amount_paise, payload.receipt)
    return CapturedBankSmsAutoResult(
        expense=ExpenseResponse.model_validate(expense) if expense is not None else None
    )
