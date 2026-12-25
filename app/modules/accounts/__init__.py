"""Public startup, HTTP, and balance integration for accounts."""

from pathlib import Path

from .dependencies import balances_for_transaction
from .models import Account
from .repository import SQLiteAccountRepository, confirmed_sms_match, initialize_schema
from .router import router
from .schemas import SmsBank, SmsSuffix
from .service import AccountService


def sms_match_status(path: Path, suffix: str, bank: str | None, account_type: str) -> tuple[int | None, int]:
    """Return a unique saved SMS match and the capped number of candidates."""
    return AccountService(SQLiteAccountRepository(path)).sms_match_status(suffix, bank, account_type)


def list_accounts(path: Path) -> list[Account]:
    """Return all saved accounts for cross-module read-only summaries."""
    return SQLiteAccountRepository(path).list_accounts()


__all__ = [
    "Account", "SmsBank", "SmsSuffix", "balances_for_transaction", "confirmed_sms_match",
    "initialize_schema", "list_accounts", "router", "sms_match_status",
]
