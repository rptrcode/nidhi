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

        connection.execute("""
            CREATE TABLE IF NOT EXISTS account_sms_suffixes (
                account_id INTEGER PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
                suffix TEXT NOT NULL CHECK (suffix GLOB '[0-9][0-9][0-9][0-9]')
            ) STRICT
        """)


        connection.execute("""
            CREATE TABLE IF NOT EXISTS account_sms_banks (
                account_id INTEGER PRIMARY KEY REFERENCES account_sms_suffixes(account_id) ON DELETE CASCADE,
                bank TEXT NOT NULL CHECK (bank IN ('AXIS', 'HDFC'))
            ) STRICT
        """)


def legacy_bank_schema(schema: list[tuple]) -> list[tuple]:
    """Return the schema for snapshots made before sender links."""
    return [entry for entry in schema if entry[2] != "account_sms_banks"]


def legacy_suffix_schema(schema: list[tuple]) -> list[tuple]:
    """Return the schema for snapshots made before account SMS suffixes."""
    return [entry for entry in schema if entry[2] != "account_sms_suffixes"]


class SQLiteAccountRepository:
    """Persist bank accounts in the application's SQLite database."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def create(self, name: str, balance_paise: int, sms_suffix: str | None = None) -> Account:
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
            if sms_suffix is not None:
                connection.execute(
                    "INSERT INTO account_sms_suffixes (account_id, suffix) VALUES (?, ?)",
                    (row["id"], sms_suffix),
                )
        return Account(**dict(row))

    def sms_matches(self, suffix: str, bank: str | None) -> list[int]:
        """Find up to two matches to distinguish unique and ambiguous links."""
        with connect(self._path) as connection:
            return _sms_matches(connection, suffix, bank)

    def link_sms(self, account_id: int, suffix: str, bank: str) -> bool:
        """Update the confirmed suffix and bank together."""
        with connect(self._path) as connection:
            linked = connection.execute(
                """
                INSERT INTO account_sms_suffixes (account_id, suffix)
                SELECT id, ? FROM accounts WHERE id = ?
                ON CONFLICT(account_id) DO UPDATE SET suffix = excluded.suffix
                RETURNING account_id
                """,
                (suffix, account_id),
            ).fetchone()
            if linked is None:
                return False
            connection.execute(
                """
                INSERT INTO account_sms_banks (account_id, bank) VALUES (?, ?)
                ON CONFLICT(account_id) DO UPDATE SET bank = excluded.bank
                """,
                (account_id, bank),
            )
            return True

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


def _sms_matches(connection: sqlite3.Connection, suffix: str, bank: str | None) -> list[int]:
    if bank is None:
        rows = connection.execute(
            "SELECT account_id FROM account_sms_suffixes WHERE suffix = ? LIMIT 2",
            (suffix,),
        ).fetchall()
    else:
        rows = connection.execute(
            """
            SELECT s.account_id FROM account_sms_suffixes AS s
            JOIN account_sms_banks AS b ON b.account_id = s.account_id
            WHERE s.suffix = ? AND b.bank = ? LIMIT 2
            """,
            (suffix, bank),
        ).fetchall()
    return [row["account_id"] for row in rows]


def confirmed_sms_match(connection: sqlite3.Connection, suffix: str, bank: str) -> int | None:
    """Resolve a confirmed link inside the caller’s write transaction."""
    matches = _sms_matches(connection, suffix, bank)
    return matches[0] if len(matches) == 1 else None
