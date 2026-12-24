"""HTTP request and response models for bank accounts."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


SmsSuffix = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}$")]
SmsBank = Literal["AXIS", "HDFC"]


class AccountSmsMatch(BaseModel):
    """Request a unique match by the masked suffix."""

    suffix: SmsSuffix
    bank: SmsBank | None = None


class AccountSmsLink(BaseModel):
    """Remember the bank and masked suffix confirmed by the owner."""

    model_config = ConfigDict(extra="forbid")

    suffix: SmsSuffix
    bank: SmsBank


class AccountSmsMatchResponse(BaseModel):
    """Return a suggestion only when exactly one saved account matches."""

    account_id: int | None


class AccountCreate(BaseModel):
    """Open an INR bank account with a name and optional balance in paise."""

    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    opening_balance_paise: Annotated[int, Field(strict=True, ge=0, le=2**63 - 1)] = 0
    sms_suffix: SmsSuffix | None = None


class AccountResponse(BaseModel):
    """Represent the saved bank account and current balance."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    balance_paise: int
    account_type: Literal["bank"] = "bank"
    currency: Literal["INR"] = "INR"
