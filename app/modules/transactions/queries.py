"""Read-only SQLite queries for expenses, incomes, and account activity."""

import sqlite3
from pathlib import Path

from app.core.database import connect
from app.modules.categories import CategoryInfo, category_map

from .models import AccountTransaction, Expense, Income


def encode_tags(tags: list[str] | None) -> str:
    """Normalize and deduplicate tags into a compact comma-separated string."""
    if not tags:
        return ""
    seen: set[str] = set()
    normalized: list[str] = []
    for raw in tags:
        cleaned = raw.strip().casefold()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            normalized.append(cleaned)
    return ",".join(normalized)


def decode_tags(raw: str | None) -> tuple[str, ...]:
    """Parse stored comma-separated tags into an immutable tuple."""
    if not raw:
        return ()
    return tuple(part for part in (item.strip() for item in raw.split(",")) if part)


def hydrate_expense(row: sqlite3.Row, categories: dict[int, CategoryInfo]) -> Expense:
    """Build an Expense model with category display fields from the public lookup."""
    cat = categories.get(row["category_id"]) if row["category_id"] is not None else None
    return Expense(
        id=row["id"],
        account_id=row["account_id"],
        description=row["description"],
        amount_paise=row["amount_paise"],
        recorded_at=row["recorded_at"],
        category_id=row["category_id"],
        category_name=cat.name if cat else None,
        category_color=cat.color_hex if cat else None,
        tags=decode_tags(row["tags"]),
    )


def hydrate_income(row: sqlite3.Row, categories: dict[int, CategoryInfo]) -> Income:
    """Build an Income model with category display fields from the public lookup."""
    cat = categories.get(row["category_id"]) if row["category_id"] is not None else None
    return Income(
        id=row["id"],
        account_id=row["account_id"],
        description=row["description"],
        amount_paise=row["amount_paise"],
        recorded_at=row["recorded_at"],
        category_id=row["category_id"],
        category_name=cat.name if cat else None,
        category_color=cat.color_hex if cat else None,
        tags=decode_tags(row["tags"]),
    )


def list_expenses(path: Path) -> list[Expense]:
    """Return saved expenses with newest entries first."""
    categories = category_map(path)
    with connect(path) as connection:
        rows = connection.execute(
            "SELECT id, account_id, description, amount_paise, recorded_at, category_id, tags "
            "FROM expenses ORDER BY id DESC"
        ).fetchall()
    return [hydrate_expense(row, categories) for row in rows]


def list_incomes(path: Path) -> list[Income]:
    """Return saved income records with newest entries first."""
    categories = category_map(path)
    with connect(path) as connection:
        rows = connection.execute(
            "SELECT id, account_id, description, amount_paise, recorded_at, category_id, tags "
            "FROM incomes ORDER BY id DESC",
        ).fetchall()
    return [hydrate_income(row, categories) for row in rows]


def list_account_activity(path: Path, account_id: int, limit: int, offset: int) -> tuple[list[AccountTransaction], bool]:
    """Read one account's newest expenses, incomes, and card payments in page order."""
    categories = category_map(path)
    with connect(path) as connection:
        rows = connection.execute(
            """
            SELECT * FROM (
                SELECT id, account_id, description, amount_paise, recorded_at,
                       'expense' AS transaction_type, category_id, tags
                FROM expenses WHERE account_id = ?
                UNION ALL
                SELECT id, account_id, description, amount_paise, recorded_at,
                       'income' AS transaction_type, category_id, tags
                FROM incomes WHERE account_id = ?
                UNION ALL
                SELECT id, source_account_id AS account_id, 'Card payment' AS description,
                       amount_paise, recorded_at, 'card_payment' AS transaction_type,
                       NULL AS category_id, '' AS tags
                FROM card_payments WHERE source_account_id = ?
                UNION ALL
                SELECT id, card_account_id AS account_id, 'Card payment' AS description,
                       amount_paise, recorded_at, 'card_payment' AS transaction_type,
                       NULL AS category_id, '' AS tags
                FROM card_payments WHERE card_account_id = ?
            ) ORDER BY recorded_at DESC, id DESC LIMIT ? OFFSET ?
            """,
            (account_id, account_id, account_id, account_id, limit + 1, offset),
        ).fetchall()
    has_more = len(rows) > limit
    items: list[AccountTransaction] = []
    for row in rows[:limit]:
        cat = categories.get(row["category_id"]) if row["category_id"] is not None else None
        items.append(
            AccountTransaction(
                id=row["id"],
                account_id=row["account_id"],
                description=row["description"],
                amount_paise=row["amount_paise"],
                recorded_at=row["recorded_at"],
                transaction_type=row["transaction_type"],
                category_id=row["category_id"],
                category_name=cat.name if cat else None,
                category_color=cat.color_hex if cat else None,
                tags=decode_tags(row["tags"]),
            )
        )
    return items, has_more
