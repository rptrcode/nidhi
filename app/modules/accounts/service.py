"""Bank account operations."""

from app.core.exceptions import ConflictError, NotFoundError

from .interfaces import AccountBalanceRepository, AccountRepository
from .models import Account


class AccountService:
    """Create and list bank accounts using injected persistence."""

    def __init__(self, repository: AccountRepository) -> None:
        self._repository = repository

    def create(self, name: str, opening_balance_paise: int, sms_suffix: str | None = None,
               account_type: str = "bank", credit_limit_paise: int | None = None,
               payment_due_day: int | None = None) -> Account:
        """Open an account with the requested opening balance."""
        if account_type == "credit_card" and (credit_limit_paise is None or payment_due_day is None):
            raise ConflictError("Credit cards require a credit limit and payment due day")
        if account_type == "bank" and (credit_limit_paise is not None or payment_due_day is not None):
            raise ConflictError("Credit-card settings are only valid for credit cards")
        return self._repository.create(name, opening_balance_paise, sms_suffix, account_type,
                                       credit_limit_paise, payment_due_day)

    def unique_sms_match(self, suffix: str, bank: str | None, account_type: str = "bank") -> int | None:
        """Suggest an account only when the requested pair has a single match."""
        account_id, _ = self.sms_match_status(suffix, bank, account_type)
        return account_id

    def sms_match_status(self, suffix: str, bank: str | None, account_type: str) -> tuple[int | None, int]:
        """Return the unique account ID, if any, and a capped ambiguity count."""
        matches = self._repository.sms_matches(suffix, bank, account_type)
        return (matches[0] if len(matches) == 1 else None, len(matches))

    def link_sms(self, account_id: int, suffix: str, bank: str) -> int:
        """Save an explicit link for one existing bank account."""
        if not self._repository.link_sms(account_id, suffix, bank):
            raise NotFoundError("Bank account not found")
        return account_id

    def list_accounts(self) -> list[Account]:
        """Return saved accounts in creation order."""
        return self._repository.list_accounts()

    def delete(self, account_id: int) -> list[str]:
        """Remove an account and return the deleted account's SMS receipts."""
        deleted_sms_receipts = self._repository.delete(account_id)
        if deleted_sms_receipts is None:
            raise NotFoundError("Account not found")
        return deleted_sms_receipts


class AccountBalanceService:
    """Apply balance changes through account-owned persistence."""

    def __init__(self, repository: AccountBalanceRepository) -> None:
        self._repository = repository

    def debit(self, account_id: int, amount_paise: int) -> None:
        """Debit bank funds or add a purchase to card outstanding."""
        if self._repository.debit(account_id, amount_paise):
            return
        if not self._repository.exists(account_id):
            raise NotFoundError("Bank account not found")
        raise ConflictError("Insufficient bank funds or the credit-card limit would be exceeded")

    def credit(self, account_id: int, amount_paise: int) -> None:
        """Add income to a bank account without permitting credit-card deposits."""
        if self._repository.credit(account_id, amount_paise):
            return
        account_type = self._repository.account_type(account_id)
        if account_type is None:
            raise NotFoundError("Bank account not found")
        if account_type != "bank":
            raise ConflictError("Income can only be added to a bank account")
        raise ConflictError("The bank balance would exceed the supported range")

    def reverse_debit(self, account_id: int, amount_paise: int) -> None:
        """Reverse a prior expense according to the account's own balance rules."""
        if self._repository.reverse_debit(account_id, amount_paise):
            return
        if not self._repository.exists(account_id):
            raise NotFoundError("Account not found")
        raise ConflictError("The account balance cannot be adjusted for this edit")

    def account_type(self, account_id: int) -> str | None:
        """Return the account type for cross-module validation."""
        return self._repository.account_type(account_id)

    def pay_card(self, source_id: int, card_id: int, amount_paise: int) -> None:
        """Apply the two balance sides of a card payment atomically."""
        self._repository.pay_card(source_id, card_id, amount_paise)
