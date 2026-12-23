"""Bank account operations."""

from app.core.exceptions import ConflictError, NotFoundError

from .interfaces import AccountBalanceRepository, AccountRepository
from .models import Account


class AccountService:
    """Create and list bank accounts using injected persistence."""

    def __init__(self, repository: AccountRepository) -> None:
        self._repository = repository

    def create(self, name: str, opening_balance_paise: int) -> Account:
        """Open an account with the requested opening balance."""
        return self._repository.create(name, opening_balance_paise)

    def list_accounts(self) -> list[Account]:
        """Return saved accounts in creation order."""
        return self._repository.list_accounts()


class AccountBalanceService:
    """Apply balance changes through account-owned persistence."""

    def __init__(self, repository: AccountBalanceRepository) -> None:
        self._repository = repository

    def debit(self, account_id: int, amount_paise: int) -> None:
        """Debit an existing account with sufficient funds."""
        if self._repository.debit(account_id, amount_paise):
            return
        if not self._repository.exists(account_id):
            raise NotFoundError("Bank account not found")
        raise ConflictError("The bank account has insufficient funds for this expense")
