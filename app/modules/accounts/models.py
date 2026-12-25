"""Account records shared by the service and repository."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Account:
    """An INR bank or credit-card account and its current balance in paise."""

    id: int
    name: str
    balance_paise: int
    account_type: str = "bank"
    credit_limit_paise: int | None = None
    payment_due_day: int | None = None
