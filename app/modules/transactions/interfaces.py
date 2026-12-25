"""Storage and balance contracts used by the expense feature."""

from typing import Protocol

from app.modules.categories import CategorySuggestion

from .models import AccountTransaction, CardPayment, Expense, Income


class ExpenseRepository(Protocol):
    """Save expenses and read the ledger."""

    def record(
        self,
        account_id: int,
        description: str,
        amount_paise: int,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Expense: ...

    def record_income(
        self,
        account_id: int,
        description: str,
        amount_paise: int,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Income: ...

    def record_income_sms(
        self,
        account_id: int,
        description: str,
        amount_paise: int,
        receipt: str,
        transaction_date: str | None = None,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Income: ...

    def list_incomes(self) -> list[Income]: ...

    def sms_receipts(self, receipts: list[str]) -> set[str]: ...

    def update_expense(
        self,
        expense_id: int,
        description: str,
        amount_paise: int,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Expense: ...

    def update_income(
        self,
        income_id: int,
        description: str,
        amount_paise: int,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Income: ...

    def record_sms(
        self,
        account_id: int,
        amount_paise: int,
        receipt: str,
        description: str = "Bank SMS debit",
        expected_account_type: str = "bank",
        transaction_date: str | None = None,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Expense: ...

    def auto_record_sms(
        self,
        suffix: str,
        bank: str,
        amount_paise: int,
        receipt: str,
        account_type: str = "bank",
        description: str | None = None,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Expense | None: ...

    def list_expenses(self) -> list[Expense]: ...

    def list_account_expenses(self, account_id: int, limit: int, offset: int) -> tuple[list[AccountTransaction], bool]: ...

    def pay_card(self, source_account_id: int, card_account_id: int, amount_paise: int) -> CardPayment: ...


class AccountDebits(Protocol):
    """Apply account balance changes in the active transaction."""

    def debit(self, account_id: int, amount_paise: int) -> None: ...

    def credit(self, account_id: int, amount_paise: int) -> None: ...

    def reverse_debit(self, account_id: int, amount_paise: int) -> None: ...

    def account_type(self, account_id: int) -> str | None: ...

    def pay_card(self, source_id: int, card_id: int, amount_paise: int) -> None: ...


class SmsAccountMatcher(Protocol):
    """Find the unique saved account and report whether matching was ambiguous."""

    def __call__(self, suffix: str, bank: str | None, account_type: str) -> tuple[int | None, int]: ...


class CategorySuggester(Protocol):
    """Suggest a category from description text."""

    def __call__(self, description: str, transaction_type: str) -> CategorySuggestion: ...
