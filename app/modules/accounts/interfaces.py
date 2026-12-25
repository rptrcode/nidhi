"""Persistence contract for the accounts service."""

from typing import Protocol

from .models import Account


class AccountRepository(Protocol):
    """Store and read bank accounts."""

    def create(self, name: str, balance_paise: int, sms_suffix: str | None = None,
               account_type: str = "bank", credit_limit_paise: int | None = None,
               payment_due_day: int | None = None) -> Account: ...

    def sms_matches(self, suffix: str, bank: str | None) -> list[int]: ...

    def link_sms(self, account_id: int, suffix: str, bank: str) -> bool: ...

    def list_accounts(self) -> list[Account]: ...

    def delete(self, account_id: int) -> list[str] | None: ...


class AccountBalanceRepository(Protocol):
    """Access balances inside the caller's transaction."""

    def debit(self, account_id: int, amount_paise: int) -> bool: ...

    def credit(self, account_id: int, amount_paise: int) -> bool: ...

    def reverse_debit(self, account_id: int, amount_paise: int) -> bool: ...

    def account_type(self, account_id: int) -> str | None: ...

    def exists(self, account_id: int) -> bool: ...

    def pay_card(self, source_id: int, card_id: int, amount_paise: int) -> None: ...
