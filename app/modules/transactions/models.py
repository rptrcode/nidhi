"""Records owned by the manual expense ledger."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Expense:
    """One saved INR expense."""

    id: int
    account_id: int
    description: str
    amount_paise: int
    recorded_at: str
    category_id: int | None = None
    category_name: str | None = None
    category_color: str | None = None
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class Income:
    """One saved bank-account income."""

    id: int
    account_id: int
    description: str
    amount_paise: int
    recorded_at: str
    category_id: int | None = None
    category_name: str | None = None
    category_color: str | None = None
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class BankSmsPreview:
    """Parsed fields and optional unique saved-account suggestion for an alert."""

    amount_paise: int
    account_suffix: str
    account_type: str = "bank"
    bank: str | None = None
    suggested_account_id: int | None = None
    account_match_count: int = 0
    transaction_type: str = "expense"
    description: str | None = None
    transaction_date: str | None = None
    suggested_category_id: int | None = None
    suggested_category_name: str | None = None


@dataclass(frozen=True)
class CardPayment:
    """One confirmed transfer from a bank account to a credit card."""

    id: int
    source_account_id: int
    card_account_id: int
    amount_paise: int
    recorded_at: str


@dataclass(frozen=True)
class AccountTransaction:
    """One ledger entry displayed in an account's activity history."""

    id: int
    account_id: int
    description: str
    amount_paise: int
    recorded_at: str
    transaction_type: str
    category_id: int | None = None
    category_name: str | None = None
    category_color: str | None = None
    tags: tuple[str, ...] = ()
