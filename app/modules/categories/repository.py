"""SQLite storage owned by the categories feature."""

import sqlite3
from collections.abc import Callable
from pathlib import Path

from app.core.database import connect
from app.core.exceptions import ConflictError, NotFoundError

from .config import load_category_rules
from .models import Category, CategoryInfo

CategoryDeleteHook = Callable[[sqlite3.Connection, int], None]


def _to_category(row: sqlite3.Row) -> Category:
    return Category(
        id=row["id"],
        name=row["name"],
        color_hex=row["color_hex"],
        icon=row["icon"],
        is_default=bool(row["is_default"]),
        created_at=row["created_at"],
    )


def initialize_schema(path: Path) -> None:
    """Create the categories table and seed defaults from categories.yaml."""
    rules = load_category_rules()
    with connect(path) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE COLLATE NOCASE CHECK (length(name) BETWEEN 1 AND 40),
                color_hex TEXT NOT NULL CHECK (length(color_hex) = 7),
                icon TEXT NOT NULL CHECK (length(icon) BETWEEN 1 AND 32),
                is_default INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
            ) STRICT
        """)
        for rule in rules:
            connection.execute(
                """
                INSERT INTO categories (name, color_hex, icon, is_default)
                VALUES (?, ?, ?, 1)
                ON CONFLICT(name) DO UPDATE SET
                    color_hex = excluded.color_hex,
                    icon = excluded.icon,
                    is_default = 1
                WHERE categories.is_default = 1
                """,
                (rule.name, rule.color_hex, rule.icon),
            )


def category_map(path: Path) -> dict[int, CategoryInfo]:
    """Return all saved categories keyed by ID for cross-module hydration."""
    try:
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT id, name, color_hex, icon FROM categories"
            ).fetchall()
    except sqlite3.OperationalError:
        return {}
    return {
        row["id"]: CategoryInfo(
            id=row["id"], name=row["name"], color_hex=row["color_hex"], icon=row["icon"]
        )
        for row in rows
    }


def category_exists(path: Path, category_id: int) -> bool:
    """Return whether a category ID exists in SQLite."""
    with connect(path) as connection:
        row = connection.execute(
            "SELECT 1 FROM categories WHERE id = ?", (category_id,)
        ).fetchone()
    return row is not None


class SQLiteCategoryRepository:
    """Persist and query categories in SQLite."""

    def __init__(
        self,
        path: Path,
        delete_hooks: tuple[CategoryDeleteHook, ...] = (),
    ) -> None:
        self._path = path
        self._delete_hooks = delete_hooks

    def list_categories(self) -> list[Category]:
        """Return all categories ordered alphabetically."""
        with connect(self._path) as connection:
            rows = connection.execute(
                "SELECT id, name, color_hex, icon, is_default, created_at "
                "FROM categories ORDER BY name COLLATE NOCASE ASC"
            ).fetchall()
        return [_to_category(row) for row in rows]

    def create(self, name: str, color_hex: str, icon: str) -> Category:
        """Create a custom category or raise ConflictError on duplicate name."""
        try:
            with connect(self._path) as connection:
                row = connection.execute(
                    """
                    INSERT INTO categories (name, color_hex, icon, is_default)
                    VALUES (?, ?, ?, 0)
                    RETURNING id, name, color_hex, icon, is_default, created_at
                    """,
                    (name, color_hex.upper(), icon.lower()),
                ).fetchone()
        except sqlite3.IntegrityError as error:
            raise ConflictError(f"Category '{name}' already exists.") from error
        return _to_category(row)

    def delete(self, category_id: int) -> None:
        """Delete a custom category and clear references via registered hooks."""
        with connect(self._path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT is_default FROM categories WHERE id = ?", (category_id,)
            ).fetchone()
            if row is None:
                raise NotFoundError("Category not found")
            if row["is_default"]:
                raise ConflictError("Default categories cannot be deleted.")
            for hook in self._delete_hooks:
                hook(connection, category_id)
            connection.execute("DELETE FROM categories WHERE id = ?", (category_id,))

    def find_by_name(self, name: str) -> Category | None:
        """Look up a category case-insensitively by name."""
        with connect(self._path) as connection:
            row = connection.execute(
                "SELECT id, name, color_hex, icon, is_default, created_at "
                "FROM categories WHERE name = ? COLLATE NOCASE",
                (name,),
            ).fetchone()
        return _to_category(row) if row is not None else None
