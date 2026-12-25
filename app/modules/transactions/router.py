"""HTTP endpoints for the manual expense ledger."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, status

from .dependencies import ExpenseServiceDep
from .models import BankSmsPreview, CardPayment, Expense, Income
from .schemas import (
    AccountExpensePage,
    BankSmsCommit,
    BankSmsInput,
    BankSmsPreviewResponse,
    CapturedBankSmsAutoPost,
    CapturedBankSmsAutoResult,
    CapturedBankSmsCommit,
    CardPaymentCreate,
    CardPaymentResponse,
    ExpenseCreate,
    ExpenseResponse,
    IncomeCreate,
    IncomeResponse,
    SmsReceiptStatusInput,
    SmsReceiptStatusResponse,
    TransactionUpdate,
)

router = APIRouter(prefix="/api/transactions/expenses", tags=["transactions"])
payments_router = APIRouter(prefix="/api/transactions/card-payments", tags=["transactions"])
incomes_router = APIRouter(prefix="/api/transactions/incomes", tags=["transactions"])


@router.post("", response_model=ExpenseResponse, status_code=status.HTTP_201_CREATED)
def record_expense(payload: ExpenseCreate, service: ExpenseServiceDep) -> Expense:
    """Record an expense and debit its bank account."""
    return service.record(
        payload.account_id, payload.description, payload.amount_paise, payload.category_id, payload.tags
    )


@router.get("", response_model=list[ExpenseResponse])
def list_expenses(service: ExpenseServiceDep) -> list[Expense]:
    """List recorded expenses."""
    return service.list_expenses()


@router.put("/{expense_id}", response_model=ExpenseResponse)
def update_expense(
    expense_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
    payload: TransactionUpdate,
    service: ExpenseServiceDep,
) -> Expense:
    """Edit an expense and reconcile its balance atomically."""
    return service.update_expense(
        expense_id, payload.description, payload.amount_paise, payload.category_id, payload.tags
    )


@incomes_router.post("", response_model=IncomeResponse, status_code=status.HTTP_201_CREATED)
def record_income(payload: IncomeCreate, service: ExpenseServiceDep) -> Income:
    """Record income and credit a bank account atomically."""
    return service.record_income(
        payload.account_id, payload.description, payload.amount_paise, payload.category_id, payload.tags
    )


@incomes_router.get("", response_model=list[IncomeResponse])
def list_incomes(service: ExpenseServiceDep) -> list[Income]:
    """List saved income entries."""
    return service.list_incomes()


@incomes_router.put("/{income_id}", response_model=IncomeResponse)
def update_income(
    income_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
    payload: TransactionUpdate,
    service: ExpenseServiceDep,
) -> Income:
    """Edit an income and reconcile its bank balance atomically."""
    return service.update_income(
        income_id, payload.description, payload.amount_paise, payload.category_id, payload.tags
    )


@router.get("/by-account/{account_id}", response_model=AccountExpensePage)
def list_account_expenses(
    account_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
    service: ExpenseServiceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
) -> AccountExpensePage:
    """Return one bounded page of expenses for an account."""
    items, has_more = service.list_account_expenses(account_id, limit, offset)
    return AccountExpensePage(items=items, offset=offset, limit=limit, has_more=has_more)


@router.post("/sms/preview", response_model=BankSmsPreviewResponse)
def preview_sms(payload: BankSmsInput, service: ExpenseServiceDep) -> BankSmsPreview:
    """Preview a supported bank debit without writing records."""
    return service.preview_sms(payload.message)


@router.post("/sms", response_model=ExpenseResponse)
def record_sms(payload: BankSmsCommit, service: ExpenseServiceDep) -> Expense | Income:
    """Confirm a pasted bank debit against the chosen account."""
    return service.record_sms(payload.message, payload.account_id, payload.category_id, payload.tags)


@router.post("/sms/captured", response_model=ExpenseResponse)
def record_captured_sms(payload: CapturedBankSmsCommit, service: ExpenseServiceDep) -> Expense | Income:
    """Confirm a captured bank income, debit, or card purchase."""
    return service.record_captured_sms(
        payload.account_id,
        payload.amount_paise,
        payload.receipt,
        payload.account_type,
        payload.description,
        payload.transaction_type,
        payload.transaction_date.isoformat() if payload.transaction_date else None,
        payload.category_id,
        payload.tags,
    )


@router.post("/sms/receipts/status", response_model=SmsReceiptStatusResponse)
def sms_receipt_status(
    payload: SmsReceiptStatusInput, service: ExpenseServiceDep,
) -> SmsReceiptStatusResponse:
    """Check whether local import markers still have committed server receipts."""
    return SmsReceiptStatusResponse(
        recorded_receipts=sorted(service.sms_receipts(payload.receipts))
    )


@router.post("/sms/captured/auto", response_model=CapturedBankSmsAutoResult)
def auto_record_captured_sms(
    payload: CapturedBankSmsAutoPost, service: ExpenseServiceDep
) -> CapturedBankSmsAutoResult:
    """Attempt to post a captured debit using an owner-confirmed link."""
    expense = service.auto_record_sms(
        payload.suffix,
        payload.bank,
        payload.amount_paise,
        payload.receipt,
        payload.account_type,
        payload.description,
        payload.category_id,
        payload.tags,
    )
    return CapturedBankSmsAutoResult(
        expense=ExpenseResponse.model_validate(expense) if expense is not None else None
    )


@payments_router.post("", response_model=CardPaymentResponse, status_code=status.HTTP_201_CREATED)
def pay_card(payload: CardPaymentCreate, service: ExpenseServiceDep) -> CardPayment:
    """Pay a credit card from a bank account with atomic balance updates."""
    return service.pay_card(payload.source_account_id, payload.card_account_id, payload.amount_paise)
