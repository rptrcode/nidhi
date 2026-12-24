"""Bank account operations."""

from app.core.exceptions import ConflictError, NotFoundError

from .interfaces import AccountBalanceRepository, AccountRepository
from .models import Account


class AccountService:
    """Create and list bank accounts using injected persistence."""

    def __init__(self, repository: AccountRepository) -> None:
        self._repository = repository

    def create(self, name: str, opening_balance_paise: int, sms_suffix: str | None = None) -> Account:
        """Open an account with the requested opening balance."""
        return self._repository.create(name, opening_balance_paise, sms_suffix)

    def unique_sms_match(self, suffix: str, bank: str | None) -> int | None:
        """Suggest an account only when the requested pair has a single match."""
        matches = self._repository.sms_matches(suffix, bank)
        return matches[0] if len(matches) == 1 else None

    def link_sms(self, account_id: int, suffix: str, bank: str) -> int:
        """Save an explicit link for one existing bank account."""
        if not self._repository.link_sms(account_id, suffix, bank):
            raise NotFoundError("Bank account not found")
        return account_id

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
