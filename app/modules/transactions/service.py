"""Manual expense operations."""

from hashlib import sha256

from .interfaces import CategorySuggester, ExpenseRepository, SmsAccountMatcher
from .models import AccountTransaction, BankSmsPreview, CardPayment, Expense, Income
from .sms import preview_bank_debit


class ExpenseService:
    """Coordinate expense recording and ledger reads."""

    def __init__(
        self,
        repository: ExpenseRepository,
        sms_matcher: SmsAccountMatcher | None = None,
        category_suggester: CategorySuggester | None = None,
    ) -> None:
        self._repository = repository
        self._sms_matcher = sms_matcher
        self._category_suggester = category_suggester

    def _suggest_category_id(self, text: str, transaction_type: str) -> int | None:
        if not self._category_suggester:
            return None
        return self._category_suggester(text, transaction_type).category_id

    def record(
        self,
        account_id: int,
        description: str,
        amount_paise: int,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Expense:
        """Record one expense against a bank account."""
        return self._repository.record(account_id, description, amount_paise, category_id, tags)

    def list_expenses(self) -> list[Expense]:
        """Return the saved expense ledger."""
        return self._repository.list_expenses()

    def record_income(
        self,
        account_id: int,
        description: str,
        amount_paise: int,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Income:
        """Credit a saved bank account and save an income entry."""
        return self._repository.record_income(account_id, description, amount_paise, category_id, tags)

    def list_incomes(self) -> list[Income]:
        """Return saved income entries."""
        return self._repository.list_incomes()

    def sms_receipts(self, receipts: list[str]) -> set[str]:
        """Return receipt IDs that remain attached to committed ledger records."""
        return self._repository.sms_receipts(receipts)

    def update_expense(
        self,
        expense_id: int,
        description: str,
        amount_paise: int,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Expense:
        """Edit an expense while reconciling the account balance."""
        return self._repository.update_expense(expense_id, description, amount_paise, category_id, tags)

    def update_income(
        self,
        income_id: int,
        description: str,
        amount_paise: int,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Income:
        """Edit income while reconciling the bank balance."""
        return self._repository.update_income(income_id, description, amount_paise, category_id, tags)

    def list_account_expenses(self, account_id: int, limit: int, offset: int) -> tuple[list[AccountTransaction], bool]:
        """Return a bounded page of activity for one account."""
        return self._repository.list_account_expenses(account_id, limit, offset)

    def pay_card(self, source_account_id: int, card_account_id: int, amount_paise: int) -> CardPayment:
        """Record a server-confirmed transfer to a credit card."""
        return self._repository.pay_card(source_account_id, card_account_id, amount_paise)

    def preview_sms(self, message: str) -> BankSmsPreview:
        """Preview a pasted debit without writing to the ledger."""
        normalized = " ".join(message.split())
        preview = preview_bank_debit(normalized)
        suggestion, match_count = self._sms_matcher(
            preview.account_suffix, preview.bank, preview.account_type
        ) if self._sms_matcher else (None, 0)
        cat_hint = self._category_suggester(
            preview.description or normalized, preview.transaction_type
        ) if self._category_suggester else None
        return BankSmsPreview(
            preview.amount_paise,
            preview.account_suffix,
            preview.account_type,
            preview.bank,
            suggestion,
            match_count,
            preview.transaction_type,
            preview.description,
            preview.transaction_date,
            cat_hint.category_id if cat_hint else None,
            cat_hint.category_name if cat_hint else None,
        )

    def record_sms(
        self,
        message: str,
        account_id: int,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Expense | Income:
        """Reparse a reviewed SMS and record an income or expense idempotently."""
        normalized = " ".join(message.split())
        preview = preview_bank_debit(normalized)
        receipt = sha256(normalized.casefold().encode("utf-8")).hexdigest()
        resolved_category = (
            category_id
            if category_id is not None
            else self._suggest_category_id(preview.description or normalized, preview.transaction_type)
        )
        if preview.transaction_type == "income":
            return self._repository.record_income_sms(
                account_id,
                preview.description or "Bank income",
                preview.amount_paise,
                receipt,
                preview.transaction_date,
                resolved_category,
                tags,
            )
        return self._repository.record_sms(
            account_id,
            preview.amount_paise,
            receipt,
            preview.description or (
                "Credit-card SMS purchase" if preview.account_type == "credit_card" else "Bank SMS debit"
            ),
            preview.account_type,
            preview.transaction_date,
            resolved_category,
            tags,
        )

    def record_captured_sms(
        self,
        account_id: int,
        amount_paise: int,
        receipt: str,
        account_type: str = "bank",
        description: str | None = None,
        transaction_type: str = "expense",
        transaction_date: str | None = None,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Expense | Income:
        """Record an owner-confirmed captured income, debit, or card purchase."""
        saved_description = description or (
            "Credit-card SMS purchase" if account_type == "credit_card" else "Bank SMS debit"
        )
        resolved_category = (
            category_id
            if category_id is not None
            else self._suggest_category_id(saved_description, transaction_type)
        )
        if transaction_type == "income":
            return self._repository.record_income_sms(
                account_id, saved_description, amount_paise, receipt, transaction_date, resolved_category, tags,
            )
        return self._repository.record_sms(
            account_id, amount_paise, receipt, saved_description, account_type, transaction_date,
            resolved_category, tags,
        )

    def auto_record_sms(
        self,
        suffix: str,
        bank: str | None,
        amount_paise: int,
        receipt: str,
        account_type: str = "bank",
        description: str | None = None,
        category_id: int | None = None,
        tags: list[str] | None = None,
    ) -> Expense | None:
        """Post only through a unique, owner-confirmed sender link."""
        if bank is None:
            return None
        resolved_category = (
            category_id
            if category_id is not None
            else (self._suggest_category_id(description, "expense") if description else None)
        )
        return self._repository.auto_record_sms(
            suffix, bank, amount_paise, receipt, account_type, description, resolved_category, tags,
        )
