"""Persistence contract for the accounts service."""

from typing import Protocol

from .models import Account


class AccountRepository(Protocol):
    """Store and read bank accounts."""

    def create(self, name: str, balance_paise: int) -> Account: ...

    def list_accounts(self) -> list[Account]: ...


class AccountBalanceRepository(Protocol):
    """Access balances inside the caller's transaction."""

    def debit(self, account_id: int, amount_paise: int) -> bool: ...

    def exists(self, account_id: int) -> bool: ...
