"""Manual expense operations."""

from .interfaces import ExpenseRepository
from .models import Expense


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
