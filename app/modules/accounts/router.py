"""HTTP routes for bank accounts."""

from fastapi import APIRouter, status

from .dependencies import AccountServiceDep
from .models import Account
from .schemas import AccountCreate, AccountResponse

router = APIRouter(prefix="/api/accounts", tags=["accounts"])


@router.post("", response_model=AccountResponse, status_code=status.HTTP_201_CREATED)
def create_account(payload: AccountCreate, service: AccountServiceDep) -> Account:
    """Create an INR bank account."""
    return service.create(payload.name, payload.opening_balance_paise)


@router.get("", response_model=list[AccountResponse])
def list_accounts(service: AccountServiceDep) -> list[Account]:
    """List saved bank accounts."""
    return service.list_accounts()
