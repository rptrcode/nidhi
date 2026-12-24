"""Manual expense operations."""

from hashlib import sha256

from .interfaces import ExpenseRepository
from .models import BankSmsPreview, Expense
from .sms import preview_bank_debit


class ExpenseService:
    """Coordinate expense recording and ledger reads."""

    def __init__(self, repository: ExpenseRepository) -> None:
        self._repository = repository

    def record(self, account_id: int, description: str, amount_paise: int) -> Expense:
        """Record one expense against a bank account."""
        return self._repository.record(account_id, description, amount_paise)

    def list_expenses(self) -> list[Expense]:
        """Return the saved expense ledger."""
        return self._repository.list_expenses()

    def preview_sms(self, message: str) -> BankSmsPreview:
        """Preview a pasted debit without writing to the ledger."""
        return preview_bank_debit(" ".join(message.split()))

    def record_sms(self, message: str, account_id: int) -> Expense:
        """Reparse the reviewed message and record it idempotently."""
        normalized = " ".join(message.split())
        preview = preview_bank_debit(normalized)
        receipt = sha256(normalized.casefold().encode("utf-8")).hexdigest()
        return self.record_captured_sms(account_id, preview.amount_paise, receipt)

    def record_captured_sms(self, account_id: int, amount_paise: int, receipt: str) -> Expense:
        """Record an owner-confirmed candidate using the shared idempotency receipt."""
        return self._repository.record_sms(account_id, amount_paise, receipt)

    def auto_record_sms(
        self, suffix: str, bank: str | None, amount_paise: int, receipt: str
    ) -> Expense | None:
        """Post only through a unique, owner-confirmed sender link."""
        if bank is None:
            return None
        return self._repository.auto_record_sms(suffix, bank, amount_paise, receipt)
