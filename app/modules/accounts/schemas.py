"""HTTP request and response models for bank accounts."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


SmsSuffix = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}$")]
SmsBank = Literal["AXIS", "HDFC"]
SmsAccountType = Literal["bank", "credit_card"]


class AccountSmsMatch(BaseModel):
    """Request a unique match by the masked suffix."""

    suffix: SmsSuffix
    bank: SmsBank | None = None
    account_type: SmsAccountType = "bank"


class AccountSmsLink(BaseModel):
    """Remember the bank and masked suffix confirmed by the owner."""

    model_config = ConfigDict(extra="forbid")

    suffix: SmsSuffix
    bank: SmsBank


class AccountSmsMatchResponse(BaseModel):
    """Return a suggestion only when exactly one saved account matches."""

    account_id: int | None


class AccountSmsMatchStatus(BaseModel):
    """Return both uniqueness and count for review-first SMS matching."""

    account_id: int | None
    match_count: int


class AccountSmsMatchStatusInput(BaseModel):
    """Request account match status for a supported bank-alert suffix."""

    suffix: SmsSuffix
    bank: Literal["AXIS", "HDFC", "SBI"] | None = None
    account_type: SmsAccountType = "bank"


class AccountDeleteResponse(BaseModel):
    """Confirm deletion and identify SMS receipts removed with the account."""

    deleted_sms_receipts: list[str]


class AccountCreate(BaseModel):
    """Open an INR bank account with a name and optional balance in paise."""

    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    account_type: Literal["bank", "credit_card"] = "bank"
    opening_balance_paise: Annotated[int, Field(strict=True, ge=0, le=2**63 - 1)] = 0
    sms_suffix: SmsSuffix | None = None
    credit_limit_paise: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)] | None = None
    payment_due_day: Annotated[int, Field(strict=True, ge=1, le=31)] | None = None

    @model_validator(mode="after")
    def validate_card_fields(self):
        if self.account_type == "credit_card":
            if self.credit_limit_paise is None or self.payment_due_day is None:
                raise ValueError("Credit cards require a limit and due day")
            if self.opening_balance_paise > self.credit_limit_paise:
                raise ValueError("Credit-card outstanding cannot exceed its credit limit")
        elif self.credit_limit_paise is not None or self.payment_due_day is not None:
            raise ValueError("Credit-card settings are only valid for credit cards")
        return self


class AccountResponse(BaseModel):
    """Represent the saved bank account and current balance."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    balance_paise: int
    account_type: Literal["bank", "credit_card"] = "bank"
    credit_limit_paise: int | None = None
    payment_due_day: int | None = None
    currency: Literal["INR"] = "INR"
