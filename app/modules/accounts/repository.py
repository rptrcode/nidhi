"""SQLite storage owned by the accounts module."""

import sqlite3
from pathlib import Path

from app.core.database import connect

from .models import Account


def initialize_schema(path: Path) -> None:
    """Create the initial accounts table on fresh databases."""
    with connect(path) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
                balance_paise INTEGER NOT NULL
            ) STRICT
        """)


class SQLiteAccountRepository:
    """Persist bank accounts in the application's SQLite database."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def create(self, name: str, balance_paise: int) -> Account:
        """Insert an account and return the saved record."""
        with connect(self._path) as connection:
            row = connection.execute(
                """
                INSERT INTO accounts (name, balance_paise)
                VALUES (?, ?)
                RETURNING id, name, balance_paise
                """,
                (name, balance_paise),
            ).fetchone()
        return Account(**dict(row))

    def list_accounts(self) -> list[Account]:
        """Fetch saved accounts in creation order."""
        with connect(self._path) as connection:
            rows = connection.execute(
                "SELECT id, name, balance_paise FROM accounts ORDER BY id"
            ).fetchall()
        return [Account(**dict(row)) for row in rows]


class SQLiteAccountBalances:
    """Update account balances on a caller-owned SQLite connection."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def debit(self, account_id: int, amount_paise: int) -> bool:
        """Apply a debit only when the balance covers it."""
        cursor = self._connection.execute(
            """
            UPDATE accounts
            SET balance_paise = balance_paise - ?
            WHERE id = ? AND balance_paise >= ?
            """,
            (amount_paise, account_id, amount_paise),
        )
        return cursor.rowcount == 1

    def exists(self, account_id: int) -> bool:
        """Check whether the account is present."""
        return self._connection.execute(
            "SELECT 1 FROM accounts WHERE id = ?", (account_id,)
        ).fetchone() is not None
