"""HTTP routes for bank accounts."""

from typing import Annotated

from fastapi import APIRouter, Path, status

from .dependencies import AccountServiceDep
from .models import Account
from .schemas import (
    AccountCreate, AccountResponse, AccountSmsLink, AccountSmsMatch, AccountSmsMatchResponse,
)

router = APIRouter(prefix="/api/accounts", tags=["accounts"])


@router.post("", response_model=AccountResponse, status_code=status.HTTP_201_CREATED)
def create_account(payload: AccountCreate, service: AccountServiceDep) -> Account:
    """Create an INR bank account."""
    return service.create(payload.name, payload.opening_balance_paise, payload.sms_suffix)


@router.get("", response_model=list[AccountResponse])
def list_accounts(service: AccountServiceDep) -> list[Account]:
    """List saved bank accounts."""
    return service.list_accounts()


@router.post("/sms-match", response_model=AccountSmsMatchResponse)
def match_sms_account(payload: AccountSmsMatch, service: AccountServiceDep) -> AccountSmsMatchResponse:
    """Suggest the one saved account for the requested bank and suffix."""
    return AccountSmsMatchResponse(account_id=service.unique_sms_match(payload.suffix, payload.bank))


@router.post("/{account_id}/sms-link", response_model=AccountSmsMatchResponse)
def link_sms_account(
    account_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
    payload: AccountSmsLink,
    service: AccountServiceDep,
) -> AccountSmsMatchResponse:
    """Remember the selected account for this bank and suffix."""
    return AccountSmsMatchResponse(account_id=service.link_sms(account_id, payload.suffix, payload.bank))
