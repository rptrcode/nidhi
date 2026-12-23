"""HTTP request and response models for bank accounts."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class AccountCreate(BaseModel):
    """Open an INR bank account with a name and optional balance in paise."""

    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    opening_balance_paise: Annotated[int, Field(strict=True, ge=0, le=2**63 - 1)] = 0


class AccountResponse(BaseModel):
    """Represent the saved bank account and current balance."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    balance_paise: int
    account_type: Literal["bank"] = "bank"
    currency: Literal["INR"] = "INR"
