"""HTTP request and response contracts for manual expenses."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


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
