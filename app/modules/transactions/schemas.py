"""HTTP request and response contracts for manual expenses."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.accounts import SmsBank, SmsSuffix

CategoryIdField = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
TagItem = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30, pattern=r"^[^,]+$")]
TagList = Annotated[list[TagItem], Field(default_factory=list, max_length=10)]


class ExpenseCreate(BaseModel):
    """Record a positive amount in integer paise against a bank account."""

    model_config = ConfigDict(extra="forbid")

    account_id: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    amount_paise: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
    category_id: CategoryIdField | None = None
    tags: TagList = Field(default_factory=list)


class ExpenseResponse(BaseModel):
    """Represent one committed expense."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    description: str
    amount_paise: int
    recorded_at: str
    category_id: int | None = None
    category_name: str | None = None
    category_color: str | None = None
    tags: list[str] = Field(default_factory=list)


class IncomeCreate(BaseModel):
    """Record positive income into a bank account."""

    model_config = ConfigDict(extra="forbid")
    account_id: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    amount_paise: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
    category_id: CategoryIdField | None = None
    tags: TagList = Field(default_factory=list)


class TransactionUpdate(BaseModel):
    """Edit a saved ledger description, amount, category, and tags."""

    model_config = ConfigDict(extra="forbid")
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    amount_paise: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
    category_id: CategoryIdField | None = None
    tags: TagList = Field(default_factory=list)


class IncomeResponse(ExpenseResponse):
    """Represent one committed income using the shared ledger fields."""


class AccountTransactionResponse(BaseModel):
    """Represent one expense or card-payment row in account activity."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    description: str
    amount_paise: int
    recorded_at: str
    transaction_type: Literal["expense", "income", "card_payment"]
    category_id: int | None = None
    category_name: str | None = None
    category_color: str | None = None
    tags: list[str] = Field(default_factory=list)


class AccountExpensePage(BaseModel):
    """One page of account-scoped ledger activity."""

    items: list[AccountTransactionResponse]
    offset: int
    limit: int
    has_more: bool


class CardPaymentCreate(BaseModel):
    """Transfer a positive amount from a bank account to a credit card."""

    model_config = ConfigDict(extra="forbid")
    source_account_id: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
    card_account_id: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
    amount_paise: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]


class CardPaymentResponse(BaseModel):
    """Return a committed card payment transfer."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    source_account_id: int
    card_account_id: int
    amount_paise: int
    recorded_at: str


class BankSmsInput(BaseModel):
    """One pasted SMS, bounded before parsing."""

    model_config = ConfigDict(extra="forbid")

    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class BankSmsCommit(BankSmsInput):
    """Confirm the destination account for the reviewed debit."""

    account_id: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
    category_id: CategoryIdField | None = None
    tags: TagList = Field(default_factory=list)


class BankSmsPreviewResponse(BaseModel):
    """Review fields derived by the server."""

    model_config = ConfigDict(from_attributes=True)

    amount_paise: int
    account_suffix: str
    account_type: str
    bank: str | None = None
    suggested_account_id: int | None = None
    account_match_count: int
    transaction_type: Literal["expense", "income"] = "expense"
    description: str | None = None
    transaction_date: str | None = None
    suggested_category_id: int | None = None
    suggested_category_name: str | None = None


class CapturedBankSmsInput(BaseModel):
    """Structured bank income, debit, or credit-card purchase."""

    model_config = ConfigDict(extra="forbid")

    amount_paise: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
    receipt: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
    account_type: Literal["bank", "credit_card"] = "bank"
    transaction_type: Literal["expense", "income"] = "expense"
    transaction_date: date | None = None
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)] | None = None
    category_id: CategoryIdField | None = None
    tags: TagList = Field(default_factory=list)


class SmsReceiptStatusInput(BaseModel):
    """Check which locally remembered SMS receipts still exist on the server."""

    model_config = ConfigDict(extra="forbid")

    receipts: Annotated[
        list[Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]],
        Field(min_length=1, max_length=400),
    ]


class SmsReceiptStatusResponse(BaseModel):
    """Return receipt IDs still attached to committed ledger records."""

    recorded_receipts: list[str]


class CapturedBankSmsCommit(CapturedBankSmsInput):
    """Confirm a captured transaction against an explicitly selected account."""

    account_id: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]


class CapturedBankSmsAutoPost(CapturedBankSmsInput):
    """Submit a captured debit for confirmed-link matching."""

    transaction_type: Literal["expense"] = "expense"
    suffix: SmsSuffix
    bank: SmsBank | None = None


class CapturedBankSmsAutoResult(BaseModel):
    """Return the committed expense, or null when the alert needs review."""

    expense: ExpenseResponse | None
