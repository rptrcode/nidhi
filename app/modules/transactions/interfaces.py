"""Storage and balance contracts used by the expense feature."""

from typing import Protocol

from .models import Expense


class ExpenseRepository(Protocol):
    """Save expenses and read the ledger."""

    def record(self, account_id: int, description: str, amount_paise: int) -> Expense: ...

    def record_sms(self, account_id: int, amount_paise: int, receipt: str) -> Expense: ...

    def auto_record_sms(
        self, suffix: str, bank: str, amount_paise: int, receipt: str
    ) -> Expense | None: ...

    def list_expenses(self) -> list[Expense]: ...


class AccountDebits(Protocol):
    """Apply the account side of an expense in the active transaction."""

    def debit(self, account_id: int, amount_paise: int) -> None: ...
