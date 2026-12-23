"""Account records shared by the service and repository."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Account:
    """An INR bank account and its current balance in paise."""

    id: int
    name: str
    balance_paise: int
