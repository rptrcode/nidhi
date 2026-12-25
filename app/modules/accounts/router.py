"""HTTP routes for bank accounts."""

from typing import Annotated

from fastapi import APIRouter, Path, status

from .dependencies import AccountServiceDep
from .models import Account
from .schemas import (
    AccountCreate, AccountDeleteResponse, AccountResponse, AccountSmsLink, AccountSmsMatch, AccountSmsMatchResponse,
    AccountSmsMatchStatus, AccountSmsMatchStatusInput,
)

router = APIRouter(prefix="/api/accounts", tags=["accounts"])


@router.post("", response_model=AccountResponse, status_code=status.HTTP_201_CREATED)
def create_account(payload: AccountCreate, service: AccountServiceDep) -> Account:
    """Create an INR bank account."""
    return service.create(payload.name, payload.opening_balance_paise, payload.sms_suffix,
                          payload.account_type, payload.credit_limit_paise, payload.payment_due_day)


@router.get("", response_model=list[AccountResponse])
def list_accounts(service: AccountServiceDep) -> list[Account]:
    """List saved bank accounts."""
    return service.list_accounts()


@router.delete("/{account_id}", response_model=AccountDeleteResponse)
def delete_account(
    account_id: Annotated[int, Path(gt=0, le=2**63 - 1)], service: AccountServiceDep
) -> AccountDeleteResponse:
    """Delete an account and its associated transaction history."""
    return AccountDeleteResponse(deleted_sms_receipts=service.delete(account_id))


@router.post("/sms-match", response_model=AccountSmsMatchResponse)
def match_sms_account(payload: AccountSmsMatch, service: AccountServiceDep) -> AccountSmsMatchResponse:
    """Suggest the one saved account for the account type, bank, and suffix."""
    return AccountSmsMatchResponse(
        account_id=service.unique_sms_match(payload.suffix, payload.bank, payload.account_type)
    )


@router.post("/sms-match/status", response_model=AccountSmsMatchStatus)
def sms_match_status(payload: AccountSmsMatchStatusInput,
                     service: AccountServiceDep) -> AccountSmsMatchStatus:
    """Return a unique account suggestion or report ambiguity for review."""
    account_id, match_count = service.sms_match_status(payload.suffix, payload.bank, payload.account_type)
    return AccountSmsMatchStatus(account_id=account_id, match_count=match_count)


@router.post("/{account_id}/sms-link", response_model=AccountSmsMatchResponse)
def link_sms_account(
    account_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
    payload: AccountSmsLink,
    service: AccountServiceDep,
) -> AccountSmsMatchResponse:
    """Remember the selected account for this bank and suffix."""
    return AccountSmsMatchResponse(account_id=service.link_sms(account_id, payload.suffix, payload.bank))
