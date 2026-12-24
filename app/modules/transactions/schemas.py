"""HTTP request and response contracts for manual expenses."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.accounts import SmsBank, SmsSuffix


class ExpenseCreate(BaseModel):
    """Record a positive amount in integer paise against a bank account."""

    model_config = ConfigDict(extra="forbid")

    account_id: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    amount_paise: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]


class ExpenseResponse(BaseModel):
    """Represent one committed expense."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    description: str
    amount_paise: int
    recorded_at: str


class BankSmsInput(BaseModel):
    """One pasted SMS, bounded before parsing."""

    model_config = ConfigDict(extra="forbid")

    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class BankSmsCommit(BankSmsInput):
    """Confirm the destination account for the reviewed debit."""

    account_id: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]


class BankSmsPreviewResponse(BaseModel):
    """Review fields derived by the server."""

    model_config = ConfigDict(from_attributes=True)

    amount_paise: int
    account_suffix: str


class CapturedBankSmsInput(BaseModel):
    """Structured bank debit captured on the device."""

    model_config = ConfigDict(extra="forbid")

    amount_paise: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
    receipt: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]


class CapturedBankSmsCommit(CapturedBankSmsInput):
    """Confirm a captured debit against an explicitly selected account."""

    account_id: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]


class CapturedBankSmsAutoPost(CapturedBankSmsInput):
    """Submit a captured debit for confirmed-link matching."""

    suffix: SmsSuffix
    bank: SmsBank | None = None


class CapturedBankSmsAutoResult(BaseModel):
    """Return the committed expense, or null when the alert needs review."""

    expense: ExpenseResponse | None
