"""FastAPI wiring for the accounts module."""

import sqlite3
from typing import Annotated

from fastapi import Depends, Request

from .repository import SQLiteAccountBalances, SQLiteAccountRepository
from .service import AccountBalanceService, AccountService


def get_account_service(request: Request) -> AccountService:
    """Wire the account service to the database selected at startup."""
    return AccountService(SQLiteAccountRepository(request.app.state.database_path))


AccountServiceDep = Annotated[AccountService, Depends(get_account_service)]


def balances_for_transaction(connection: sqlite3.Connection) -> AccountBalanceService:
    """Bind the accounts balance contract to a caller-owned SQLite transaction."""
    return AccountBalanceService(SQLiteAccountBalances(connection))
