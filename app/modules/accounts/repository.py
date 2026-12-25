"""SQLite storage owned by the accounts module."""

import sqlite3
from collections.abc import Callable, Sequence
from pathlib import Path

from app.core.database import connect

from .models import Account


def initialize_schema(path: Path) -> None:
    """Create the accounts tables on fresh databases."""
    with connect(path) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
                balance_paise INTEGER NOT NULL,
                account_type TEXT NOT NULL DEFAULT 'bank' CHECK (account_type IN ('bank', 'credit_card')),
                credit_limit_paise INTEGER,
                payment_due_day INTEGER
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


class SQLiteAccountRepository:
    """Persist bank accounts in the application's SQLite database."""

    def __init__(
        self,
        path: Path,
        delete_hooks: Sequence[Callable[[sqlite3.Connection, int], list[str]]] | None = None,
    ) -> None:
        self._path = path
        self._delete_hooks = tuple(delete_hooks) if delete_hooks is not None else None

    def create(self, name: str, balance_paise: int, sms_suffix: str | None = None,
               account_type: str = "bank", credit_limit_paise: int | None = None,
               payment_due_day: int | None = None) -> Account:
        """Insert an account and return the saved record."""
        with connect(self._path) as connection:
            row = connection.execute(
                """
                INSERT INTO accounts (name, balance_paise, account_type, credit_limit_paise, payment_due_day)
                VALUES (?, ?, ?, ?, ?)
                RETURNING id, name, balance_paise, account_type, credit_limit_paise, payment_due_day
                """,
                (name, balance_paise, account_type, credit_limit_paise, payment_due_day),
            ).fetchone()
            if sms_suffix is not None:
                connection.execute(
                    "INSERT INTO account_sms_suffixes (account_id, suffix) VALUES (?, ?)",
                    (row["id"], sms_suffix),
                )
        return Account(**dict(row))

    def sms_matches(self, suffix: str, bank: str | None, account_type: str = "bank") -> list[int]:
        """Find up to two matches to distinguish unique and ambiguous links."""
        with connect(self._path) as connection:
            return _sms_matches(connection, suffix, bank, account_type)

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
                "SELECT id, name, balance_paise, account_type, credit_limit_paise, payment_due_day FROM accounts ORDER BY id"
            ).fetchall()
        return [Account(**dict(row)) for row in rows]

    def delete(self, account_id: int) -> list[str] | None:
        """Delete an account and invoke all registered cleanup hooks atomically."""
        if self._delete_hooks is None:
            raise RuntimeError("Account deletion requires configured cleanup hooks")
        with connect(self._path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            if connection.execute("SELECT 1 FROM accounts WHERE id = ?", (account_id,)).fetchone() is None:
                return None
            deleted_sms_receipts: list[str] = []
            for hook in self._delete_hooks:
                deleted_sms_receipts.extend(hook(connection, account_id))
            connection.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
            return deleted_sms_receipts


class SQLiteAccountBalances:
    """Update account balances on a caller-owned SQLite connection."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def debit(self, account_id: int, amount_paise: int) -> bool:
        """Apply a debit only when the balance covers it."""
        cursor = self._connection.execute(
            """
            UPDATE accounts
            SET balance_paise = CASE WHEN account_type = 'credit_card'
                THEN balance_paise + ? ELSE balance_paise - ? END
            WHERE id = ? AND (account_type = 'credit_card' OR balance_paise >= ?)
              AND (account_type <> 'credit_card' OR balance_paise + ? <= credit_limit_paise)
            """,
            (amount_paise, amount_paise, account_id, amount_paise, amount_paise),
        )
        return cursor.rowcount == 1

    def credit(self, account_id: int, amount_paise: int) -> bool:
        """Credit a bank account while guarding SQLite's signed integer range."""
        cursor = self._connection.execute(
            """UPDATE accounts SET balance_paise = balance_paise + ?
               WHERE id = ? AND account_type = 'bank' AND balance_paise <= ?""",
            (amount_paise, account_id, 2**63 - 1 - amount_paise),
        )
        return cursor.rowcount == 1

    def reverse_debit(self, account_id: int, amount_paise: int) -> bool:
        """Refund a prior bank debit or reduce card outstanding safely."""
        cursor = self._connection.execute(
            """UPDATE accounts
               SET balance_paise = CASE WHEN account_type = 'credit_card'
                   THEN balance_paise - ? ELSE balance_paise + ? END
               WHERE id = ? AND (account_type <> 'credit_card' OR balance_paise >= ?)
                 AND (account_type = 'credit_card' OR balance_paise <= ?)""",
            (amount_paise, amount_paise, account_id, amount_paise, 2**63 - 1 - amount_paise),
        )
        return cursor.rowcount == 1

    def account_type(self, account_id: int) -> str | None:
        """Return the account type for a failed credit classification."""
        row = self._connection.execute(
            "SELECT account_type FROM accounts WHERE id = ?", (account_id,),
        ).fetchone()
        return row["account_type"] if row else None

    def exists(self, account_id: int) -> bool:
        """Check whether the account is present."""
        return self._connection.execute(
            "SELECT 1 FROM accounts WHERE id = ?", (account_id,)
        ).fetchone() is not None

    def pay_card(self, source_id: int, card_id: int, amount_paise: int) -> None:
        """Debit a funded bank account and reduce a card balance in one transaction."""
        from app.core.exceptions import ConflictError, NotFoundError
        source = self._connection.execute(
            "SELECT account_type, balance_paise FROM accounts WHERE id = ?", (source_id,)
        ).fetchone()
        card = self._connection.execute(
            "SELECT account_type, balance_paise FROM accounts WHERE id = ?", (card_id,)
        ).fetchone()
        if source is None or card is None:
            raise NotFoundError("Payment account not found")
        if source["account_type"] != "bank" or card["account_type"] != "credit_card":
            raise ConflictError("Choose a bank account and a credit card")
        if source["balance_paise"] < amount_paise:
            raise ConflictError("The bank account has insufficient funds for this payment")
        if card["balance_paise"] < amount_paise:
            raise ConflictError("Payment cannot exceed the card's current outstanding balance")
        self._connection.execute(
            "UPDATE accounts SET balance_paise = balance_paise - ? WHERE id = ?",
            (amount_paise, source_id),
        )
        self._connection.execute(
            "UPDATE accounts SET balance_paise = balance_paise - ? WHERE id = ?",
            (amount_paise, card_id),
        )


def _sms_matches(connection: sqlite3.Connection, suffix: str, bank: str | None,
                 account_type: str = "bank") -> list[int]:
    if bank is None:
        rows = connection.execute(
            "SELECT s.account_id FROM account_sms_suffixes AS s JOIN accounts AS a ON a.id = s.account_id "
            "WHERE s.suffix = ? AND a.account_type = ? LIMIT 2",
            (suffix, account_type),
        ).fetchall()
    else:
        rows = connection.execute(
            """
            SELECT s.account_id FROM account_sms_suffixes AS s
            JOIN accounts AS a ON a.id = s.account_id
            JOIN account_sms_banks AS b ON b.account_id = s.account_id
            WHERE s.suffix = ? AND b.bank = ? AND a.account_type = ? LIMIT 2
            """,
            (suffix, bank, account_type),
        ).fetchall()
        if not rows:
            # New card suffixes have no sender link yet. A unique suffix within the
            # parsed account kind remains safe to suggest, while collisions stay unselected.
            rows = connection.execute(
                "SELECT s.account_id FROM account_sms_suffixes AS s "
                "JOIN accounts AS a ON a.id = s.account_id "
                "WHERE s.suffix = ? AND a.account_type = ? "
                "AND NOT EXISTS (SELECT 1 FROM account_sms_banks AS b WHERE b.account_id = s.account_id) LIMIT 2",
                (suffix, account_type),
            ).fetchall()
    return [row["account_id"] for row in rows]


def confirmed_sms_match(
    connection: sqlite3.Connection, suffix: str, bank: str, account_type: str = "bank"
) -> int | None:
    """Resolve a confirmed link inside the caller’s write transaction."""
    matches = _sms_matches(connection, suffix, bank, account_type)
    return matches[0] if len(matches) == 1 else None
