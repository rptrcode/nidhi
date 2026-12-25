"""FastAPI wiring for the accounts module."""

import sqlite3
from typing import Annotated

from fastapi import Depends, Request

from .repository import SQLiteAccountBalances, SQLiteAccountRepository
from .service import AccountBalanceService, AccountService


def get_account_service(request: Request) -> AccountService:
    """Wire the account service to the database and delete hooks configured at startup."""
    delete_hooks = getattr(request.app.state, "account_delete_hooks", None)
    return AccountService(SQLiteAccountRepository(request.app.state.database_path, delete_hooks))


AccountServiceDep = Annotated[AccountService, Depends(get_account_service)]


def balances_for_transaction(connection: sqlite3.Connection) -> AccountBalanceService:
    """Bind the accounts balance contract to a caller-owned SQLite transaction."""
    return AccountBalanceService(SQLiteAccountBalances(connection))
