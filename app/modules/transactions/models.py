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
