"""SQLite persistence layer for NidhiWealth."""

from __future__ import annotations

import calendar
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator, Optional


ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = ROOT_DIR / "data" / "nidhi_wealth.db"

DEFAULT_TAGS: list[tuple[str, str, str]] = [
    ("Entertainment", "#8B5CF6", "film"),
    ("Education", "#3B82F6", "book-open"),
    ("Books", "#6366F1", "book"),
    ("Utility", "#F59E0B", "zap"),
    ("Electricity", "#EAB308", "zap"),
    ("Gas", "#F97316", "flame"),
    ("Fuel", "#EF4444", "fuel"),
    ("Car/Bike", "#0EA5E9", "car"),
    ("Groceries", "#10B981", "shopping-cart"),
    ("Dining", "#EC4899", "utensils"),
    ("Shopping", "#A855F7", "shopping-bag"),
    ("Health", "#14B8A6", "heart"),
    ("Travel", "#06B6D4", "map"),
    ("Rent", "#64748B", "home"),
    ("EMI/Loan", "#DC2626", "percent"),
    ("Investments", "#059669", "trending-up"),
    ("Salary", "#16A34A", "briefcase"),
    ("Refund/Cashback", "#22C55E", "gift"),
    ("Credit Card Bill", "#7C3AED", "credit-card"),
    ("ATM Withdrawal", "#475569", "banknote"),
    ("Transfer", "#6366F1", "repeat"),
    ("Other", "#94A3B8", "tag"),
]

DEFAULT_SETTINGS: dict[str, str] = {
    "user_name": "Welcome",
    "currency": "INR",
    "quota_credit_card": "0",
    "quota_bank": "0",
    "quota_cash": "0",
    "quota_wallet": "0",
}


def get_db_path() -> Path:
    env_path = os.environ.get("NIDHI_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


@contextmanager
def get_conn(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Optional[Path] = None) -> None:
    """Create tables and seed only default category tags & settings (empty financial state)."""
    with get_conn(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                account_type TEXT NOT NULL CHECK(account_type IN ('bank', 'credit_card', 'cash', 'wallet')),
                institution TEXT DEFAULT '',
                last4 TEXT DEFAULT '',
                balance REAL NOT NULL DEFAULT 0.0,
                credit_limit REAL NOT NULL DEFAULT 0.0,
                billing_day INTEGER,
                due_day INTEGER,
                monthly_quota REAL NOT NULL DEFAULT 0.0,
                color TEXT DEFAULT '#7C69EF',
                notes TEXT DEFAULT '',
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS vehicles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                vehicle_type TEXT NOT NULL DEFAULT 'car',
                reg_number TEXT DEFAULT '',
                fuel_type TEXT DEFAULT 'petrol',
                odometer_km REAL NOT NULL DEFAULT 0.0,
                insurance_due TEXT,
                puc_due TEXT,
                service_due TEXT,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS tags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                color TEXT DEFAULT '#7C69EF',
                icon TEXT DEFAULT 'tag'
            );

            CREATE TABLE IF NOT EXISTS bills (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                bill_type TEXT NOT NULL DEFAULT 'electricity',
                provider TEXT DEFAULT '',
                consumer_number TEXT DEFAULT '',
                amount REAL NOT NULL DEFAULT 0.0,
                due_date TEXT NOT NULL,
                recurrence TEXT NOT NULL DEFAULT 'monthly',
                default_account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                last_paid_date TEXT,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                reminder_type TEXT NOT NULL DEFAULT 'custom',
                due_date TEXT NOT NULL,
                amount REAL NOT NULL DEFAULT 0.0,
                account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
                bill_id INTEGER REFERENCES bills(id) ON DELETE SET NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tx_date TEXT NOT NULL,
                tx_type TEXT NOT NULL CHECK(tx_type IN ('expense', 'income', 'transfer')),
                amount REAL NOT NULL,
                account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
                to_account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
                merchant TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'Other',
                tags TEXT NOT NULL DEFAULT '[]',
                vehicle_id INTEGER REFERENCES vehicles(id) ON DELETE SET NULL,
                bill_id INTEGER REFERENCES bills(id) ON DELETE SET NULL,
                payment_mode TEXT NOT NULL DEFAULT 'Other',
                source TEXT NOT NULL DEFAULT 'manual',
                reference_id TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                raw_sms TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions(tx_date);
            CREATE INDEX IF NOT EXISTS idx_tx_account ON transactions(account_id);
            CREATE INDEX IF NOT EXISTS idx_tx_category ON transactions(category);
            CREATE INDEX IF NOT EXISTS idx_tx_vehicle ON transactions(vehicle_id);
            """
        )

        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (key, value),
            )
        for name, color, icon in DEFAULT_TAGS:
            conn.execute(
                "INSERT OR IGNORE INTO tags (name, color, icon) VALUES (?, ?, ?)",
                (name, color, icon),
            )


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _row_to_dict(row: Optional[sqlite3.Row]) -> Optional[dict[str, Any]]:
    if row is None:
        return None
    d = dict(row)
    if "tags" in d and isinstance(d["tags"], str):
        try:
            d["tags"] = json.loads(d["tags"])
        except json.JSONDecodeError:
            d["tags"] = []
    return d


# ---------------------------------------------------------------------------
# Settings & Quotas
# ---------------------------------------------------------------------------
def get_settings(db_path: Optional[Path] = None) -> dict[str, Any]:
    with get_conn(db_path) as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        raw = {r["key"]: r["value"] for r in rows}
    return {
        "user_name": raw.get("user_name", "Welcome"),
        "currency": raw.get("currency", "INR"),
        "quota_credit_card": float(raw.get("quota_credit_card", 0) or 0),
        "quota_bank": float(raw.get("quota_bank", 0) or 0),
        "quota_cash": float(raw.get("quota_cash", 0) or 0),
        "quota_wallet": float(raw.get("quota_wallet", 0) or 0),
    }


def update_settings(updates: dict[str, Any], db_path: Optional[Path] = None) -> dict[str, Any]:
    with get_conn(db_path) as conn:
        for k, v in updates.items():
            if v is not None:
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (k, str(v)),
                )
    return get_settings(db_path)


# ---------------------------------------------------------------------------
# Accounts (Banks, Credit Cards, Cash, Wallets)
# ---------------------------------------------------------------------------
def list_accounts(
    account_type: Optional[str] = None, db_path: Optional[Path] = None
) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        if account_type:
            rows = conn.execute(
                "SELECT * FROM accounts WHERE is_active = 1 AND account_type = ? ORDER BY id ASC",
                (account_type,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM accounts WHERE is_active = 1 ORDER BY account_type ASC, id ASC"
            ).fetchall()
    return [dict(r) for r in rows]


def get_account(account_id: int, db_path: Optional[Path] = None) -> Optional[dict[str, Any]]:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
    return dict(row) if row else None


def create_account(data: dict[str, Any], db_path: Optional[Path] = None) -> dict[str, Any]:
    now = _now_iso()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO accounts (
                name, account_type, institution, last4, balance, credit_limit,
                billing_day, due_day, monthly_quota, color, notes, is_active, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                data["name"].strip(),
                data["account_type"],
                data.get("institution", "").strip(),
                data.get("last4", "").strip(),
                float(data.get("balance", 0.0)),
                float(data.get("credit_limit", 0.0)),
                data.get("billing_day"),
                data.get("due_day"),
                float(data.get("monthly_quota", 0.0)),
                data.get("color", "#7C69EF"),
                data.get("notes", ""),
                now,
            ),
        )
        new_id = cur.lastrowid
        row = conn.execute("SELECT * FROM accounts WHERE id = ?", (new_id,)).fetchone()
    return dict(row)


def update_account(
    account_id: int, updates: dict[str, Any], db_path: Optional[Path] = None
) -> Optional[dict[str, Any]]:
    fields = {k: v for k, v in updates.items() if v is not None}
    if not fields:
        return get_account(account_id, db_path)
    cols = ", ".join(f"{k} = ?" for k in fields)
    vals = list(fields.values()) + [account_id]
    with get_conn(db_path) as conn:
        conn.execute(f"UPDATE accounts SET {cols} WHERE id = ?", vals)
        row = conn.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
    return dict(row) if row else None


def delete_account(account_id: int, db_path: Optional[Path] = None) -> bool:
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Transactions & Atomic Balance Updates
# ---------------------------------------------------------------------------
def _apply_balance_delta(
    conn: sqlite3.Connection,
    tx_type: str,
    amount: float,
    account_id: int,
    to_account_id: Optional[int],
    sign: int,
) -> None:
    """Apply (+1) or reverse (-1) account balance impact of a transaction.

    Convention:
    - bank / cash / wallet: balance = available positive funds
    - credit_card: balance = current usage / outstanding amount owed
    """
    src = conn.execute(
        "SELECT account_type FROM accounts WHERE id = ?", (account_id,)
    ).fetchone()
    if not src:
        raise ValueError(f"Account {account_id} not found")
    src_type = src["account_type"]

    if tx_type == "expense":
        delta = sign * amount if src_type == "credit_card" else -sign * amount
        conn.execute(
            "UPDATE accounts SET balance = ROUND(balance + ?, 2) WHERE id = ?",
            (delta, account_id),
        )
    elif tx_type == "income":
        delta = -sign * amount if src_type == "credit_card" else sign * amount
        conn.execute(
            "UPDATE accounts SET balance = ROUND(balance + ?, 2) WHERE id = ?",
            (delta, account_id),
        )
    elif tx_type == "transfer":
        src_delta = sign * amount if src_type == "credit_card" else -sign * amount
        conn.execute(
            "UPDATE accounts SET balance = ROUND(balance + ?, 2) WHERE id = ?",
            (src_delta, account_id),
        )
        if to_account_id:
            dst = conn.execute(
                "SELECT account_type FROM accounts WHERE id = ?", (to_account_id,)
            ).fetchone()
            if not dst:
                raise ValueError(f"Destination account {to_account_id} not found")
            dst_type = dst["account_type"]
            dst_delta = -sign * amount if dst_type == "credit_card" else sign * amount
            conn.execute(
                "UPDATE accounts SET balance = ROUND(balance + ?, 2) WHERE id = ?",
                (dst_delta, to_account_id),
            )


def create_transaction(data: dict[str, Any], db_path: Optional[Path] = None) -> dict[str, Any]:
    now = _now_iso()
    tags_list = data.get("tags") or []
    tags_json = json.dumps(tags_list)
    with get_conn(db_path) as conn:
        _apply_balance_delta(
            conn,
            data["tx_type"],
            float(data["amount"]),
            int(data["account_id"]),
            data.get("to_account_id"),
            sign=+1,
        )
        cur = conn.execute(
            """
            INSERT INTO transactions (
                tx_date, tx_type, amount, account_id, to_account_id,
                merchant, category, tags, vehicle_id, bill_id,
                payment_mode, source, reference_id, notes, raw_sms, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["tx_date"],
                data["tx_type"],
                round(float(data["amount"]), 2),
                int(data["account_id"]),
                data.get("to_account_id"),
                data["merchant"].strip(),
                data.get("category") or "Other",
                tags_json,
                data.get("vehicle_id"),
                data.get("bill_id"),
                data.get("payment_mode") or "Other",
                data.get("source") or "manual",
                data.get("reference_id") or "",
                data.get("notes") or "",
                data.get("raw_sms") or "",
                now,
            ),
        )
        tx_id = cur.lastrowid
        # Ensure category exists in tags table for convenience
        cat = (data.get("category") or "").strip()
        if cat:
            conn.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (cat,))
        for t in tags_list:
            if t and t.strip():
                conn.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (t.strip(),))

        row = conn.execute(
            """
            SELECT t.*, a.name AS account_name, a.account_type AS account_type,
                   ta.name AS to_account_name, v.name AS vehicle_name
            FROM transactions t
            JOIN accounts a ON a.id = t.account_id
            LEFT JOIN accounts ta ON ta.id = t.to_account_id
            LEFT JOIN vehicles v ON v.id = t.vehicle_id
            WHERE t.id = ?
            """,
            (tx_id,),
        ).fetchone()
    return _row_to_dict(row)  # type: ignore[return-value]


def list_transactions(
    account_id: Optional[int] = None,
    account_type: Optional[str] = None,
    tx_type: Optional[str] = None,
    category: Optional[str] = None,
    tag: Optional[str] = None,
    vehicle_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 500,
    db_path: Optional[Path] = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []

    if account_id is not None:
        clauses.append("(t.account_id = ? OR t.to_account_id = ?)")
        params.extend([account_id, account_id])
    if account_type:
        clauses.append("a.account_type = ?")
        params.append(account_type)
    if tx_type:
        clauses.append("t.tx_type = ?")
        params.append(tx_type)
    if category:
        clauses.append("LOWER(t.category) = LOWER(?)")
        params.append(category)
    if tag:
        clauses.append("(LOWER(t.category) = LOWER(?) OR LOWER(t.tags) LIKE LOWER(?))")
        params.extend([tag, f'%"{tag}"%'])
    if vehicle_id is not None:
        clauses.append("t.vehicle_id = ?")
        params.append(vehicle_id)
    if start_date:
        clauses.append("t.tx_date >= ?")
        params.append(start_date)
    if end_date:
        clauses.append("t.tx_date <= ?")
        params.append(end_date)
    if search:
        like = f"%{search.strip()}%"
        clauses.append(
            "(t.merchant LIKE ? OR t.category LIKE ? OR t.tags LIKE ? OR t.notes LIKE ? OR a.name LIKE ?)"
        )
        params.extend([like, like, like, like, like])

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = f"""
        SELECT t.*, a.name AS account_name, a.account_type AS account_type,
               ta.name AS to_account_name, v.name AS vehicle_name
        FROM transactions t
        JOIN accounts a ON a.id = t.account_id
        LEFT JOIN accounts ta ON ta.id = t.to_account_id
        LEFT JOIN vehicles v ON v.id = t.vehicle_id
        {where_sql}
        ORDER BY t.tx_date DESC, t.id DESC
        LIMIT ?
    """
    params.append(limit)
    with get_conn(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
    return [_row_to_dict(r) for r in rows]  # type: ignore[misc]


def update_transaction(
    tx_id: int, updates: dict[str, Any], db_path: Optional[Path] = None
) -> Optional[dict[str, Any]]:
    with get_conn(db_path) as conn:
        old = conn.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,)).fetchone()
        if not old:
            return None
        old_d = dict(old)
        # Reverse previous balance impact
        _apply_balance_delta(
            conn,
            old_d["tx_type"],
            float(old_d["amount"]),
            int(old_d["account_id"]),
            old_d["to_account_id"],
            sign=-1,
        )
        merged = {
            "tx_date": updates.get("tx_date") or old_d["tx_date"],
            "tx_type": updates.get("tx_type") or old_d["tx_type"],
            "amount": round(float(updates["amount"]), 2)
            if updates.get("amount") is not None
            else float(old_d["amount"]),
            "account_id": int(updates["account_id"])
            if updates.get("account_id") is not None
            else int(old_d["account_id"]),
            "to_account_id": updates["to_account_id"]
            if "to_account_id" in updates
            else old_d["to_account_id"],
            "merchant": updates.get("merchant") or old_d["merchant"],
            "category": updates.get("category") or old_d["category"],
            "tags": json.dumps(updates["tags"])
            if updates.get("tags") is not None
            else old_d["tags"],
            "vehicle_id": updates["vehicle_id"]
            if "vehicle_id" in updates
            else old_d["vehicle_id"],
            "payment_mode": updates.get("payment_mode") or old_d["payment_mode"],
            "notes": updates["notes"] if updates.get("notes") is not None else old_d["notes"],
        }
        # Apply new balance impact
        _apply_balance_delta(
            conn,
            merged["tx_type"],
            merged["amount"],
            merged["account_id"],
            merged["to_account_id"],
            sign=+1,
        )
        conn.execute(
            """
            UPDATE transactions
            SET tx_date=?, tx_type=?, amount=?, account_id=?, to_account_id=?,
                merchant=?, category=?, tags=?, vehicle_id=?, payment_mode=?, notes=?
            WHERE id=?
            """,
            (
                merged["tx_date"],
                merged["tx_type"],
                merged["amount"],
                merged["account_id"],
                merged["to_account_id"],
                merged["merchant"],
                merged["category"],
                merged["tags"],
                merged["vehicle_id"],
                merged["payment_mode"],
                merged["notes"],
                tx_id,
            ),
        )
        row = conn.execute(
            """
            SELECT t.*, a.name AS account_name, a.account_type AS account_type,
                   ta.name AS to_account_name, v.name AS vehicle_name
            FROM transactions t
            JOIN accounts a ON a.id = t.account_id
            LEFT JOIN accounts ta ON ta.id = t.to_account_id
            LEFT JOIN vehicles v ON v.id = t.vehicle_id
            WHERE t.id = ?
            """,
            (tx_id,),
        ).fetchone()
    return _row_to_dict(row)


def delete_transaction(tx_id: int, db_path: Optional[Path] = None) -> bool:
    with get_conn(db_path) as conn:
        old = conn.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,)).fetchone()
        if not old:
            return False
        _apply_balance_delta(
            conn,
            old["tx_type"],
            float(old["amount"]),
            int(old["account_id"]),
            old["to_account_id"],
            sign=-1,
        )
        conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
        return True


def transaction_exists(
    account_id: int,
    tx_date: str,
    amount: float,
    merchant: str,
    reference_id: str = "",
    db_path: Optional[Path] = None,
) -> bool:
    with get_conn(db_path) as conn:
        if reference_id:
            row = conn.execute(
                "SELECT 1 FROM transactions WHERE account_id = ? AND reference_id = ? AND reference_id != '' LIMIT 1",
                (account_id, reference_id),
            ).fetchone()
            if row:
                return True
        row = conn.execute(
            """
            SELECT 1 FROM transactions
            WHERE account_id = ? AND tx_date = ? AND ABS(amount - ?) < 0.01
              AND LOWER(merchant) = LOWER(?)
            LIMIT 1
            """,
            (account_id, tx_date, round(float(amount), 2), merchant.strip()),
        ).fetchone()
        return row is not None


# ---------------------------------------------------------------------------
# Bills (Electricity, Gas, Broadband, etc.)
# ---------------------------------------------------------------------------
def _advance_due_date(iso_date: str, recurrence: str) -> str:
    d = date.fromisoformat(iso_date)
    months_map = {"monthly": 1, "bimonthly": 2, "quarterly": 3, "yearly": 12}
    delta_m = months_map.get(recurrence, 0)
    if delta_m == 0:
        return iso_date
    total_m = (d.month - 1) + delta_m
    year = d.year + total_m // 12
    month = (total_m % 12) + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day).isoformat()


def list_bills(db_path: Optional[Path] = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT b.*, a.name AS default_account_name
            FROM bills b
            LEFT JOIN accounts a ON a.id = b.default_account_id
            ORDER BY CASE WHEN b.status = 'pending' THEN 0 ELSE 1 END, b.due_date ASC
            """
        ).fetchall()
    return [dict(r) for r in rows]


def create_bill(data: dict[str, Any], db_path: Optional[Path] = None) -> dict[str, Any]:
    now = _now_iso()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO bills (
                name, bill_type, provider, consumer_number, amount, due_date,
                recurrence, default_account_id, status, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)
            """,
            (
                data["name"].strip(),
                data.get("bill_type", "electricity"),
                data.get("provider", "").strip(),
                data.get("consumer_number", "").strip(),
                round(float(data.get("amount", 0.0)), 2),
                data["due_date"],
                data.get("recurrence", "monthly"),
                data.get("default_account_id"),
                data.get("notes", ""),
                now,
            ),
        )
        row = conn.execute("SELECT * FROM bills WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def update_bill(
    bill_id: int, updates: dict[str, Any], db_path: Optional[Path] = None
) -> Optional[dict[str, Any]]:
    fields = {k: v for k, v in updates.items() if v is not None}
    if not fields:
        with get_conn(db_path) as conn:
            row = conn.execute("SELECT * FROM bills WHERE id = ?", (bill_id,)).fetchone()
            return dict(row) if row else None
    cols = ", ".join(f"{k} = ?" for k in fields)
    vals = list(fields.values()) + [bill_id]
    with get_conn(db_path) as conn:
        conn.execute(f"UPDATE bills SET {cols} WHERE id = ?", vals)
        row = conn.execute("SELECT * FROM bills WHERE id = ?", (bill_id,)).fetchone()
    return dict(row) if row else None


def delete_bill(bill_id: int, db_path: Optional[Path] = None) -> bool:
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM bills WHERE id = ?", (bill_id,))
        return cur.rowcount > 0


def pay_bill(
    bill_id: int,
    account_id: int,
    amount: Optional[float] = None,
    paid_date: Optional[str] = None,
    notes: str = "",
    db_path: Optional[Path] = None,
) -> dict[str, Any]:
    with get_conn(db_path) as conn:
        bill = conn.execute("SELECT * FROM bills WHERE id = ?", (bill_id,)).fetchone()
        if not bill:
            raise ValueError("Bill not found")
        bill_d = dict(bill)

    pay_amt = round(float(amount if amount is not None else bill_d["amount"]), 2)
    if pay_amt <= 0:
        raise ValueError("Bill payment amount must be positive")
    tx_date = paid_date or date.today().isoformat()

    cat_map = {
        "electricity": "Electricity",
        "gas": "Gas",
        "water": "Utility",
        "broadband": "Utility",
        "mobile": "Utility",
        "dth": "Entertainment",
        "insurance": "Utility",
        "rent": "Rent",
    }
    category = cat_map.get(bill_d["bill_type"], "Utility")
    tags = list({category, "Utility"})

    tx = create_transaction(
        {
            "tx_date": tx_date,
            "tx_type": "expense",
            "amount": pay_amt,
            "account_id": account_id,
            "merchant": f"{bill_d['name']}" + (f" ({bill_d['provider']})" if bill_d["provider"] else ""),
            "category": category,
            "tags": tags,
            "bill_id": bill_id,
            "payment_mode": "BillPay",
            "source": "bill_pay",
            "notes": notes or f"Bill payment - Consumer #{bill_d['consumer_number']}".strip(),
        },
        db_path=db_path,
    )

    with get_conn(db_path) as conn:
        if bill_d["recurrence"] == "once":
            conn.execute(
                "UPDATE bills SET status = 'paid', last_paid_date = ?, amount = ? WHERE id = ?",
                (tx_date, pay_amt, bill_id),
            )
        else:
            next_due = _advance_due_date(bill_d["due_date"], bill_d["recurrence"])
            conn.execute(
                "UPDATE bills SET status = 'pending', due_date = ?, last_paid_date = ?, amount = ? WHERE id = ?",
                (next_due, tx_date, pay_amt, bill_id),
            )
        updated_bill = dict(conn.execute("SELECT * FROM bills WHERE id = ?", (bill_id,)).fetchone())

    return {"bill": updated_bill, "transaction": tx}


# ---------------------------------------------------------------------------
# Vehicles (Car / Bike Management)
# ---------------------------------------------------------------------------
def list_vehicles(db_path: Optional[Path] = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT v.*,
                   COALESCE(SUM(CASE WHEN t.tx_type = 'expense' THEN t.amount ELSE 0 END), 0) AS total_spend,
                   COUNT(t.id) AS tx_count
            FROM vehicles v
            LEFT JOIN transactions t ON t.vehicle_id = v.id
            GROUP BY v.id
            ORDER BY v.id ASC
            """
        ).fetchall()
    return [dict(r) for r in rows]


def create_vehicle(data: dict[str, Any], db_path: Optional[Path] = None) -> dict[str, Any]:
    now = _now_iso()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO vehicles (
                name, vehicle_type, reg_number, fuel_type, odometer_km,
                insurance_due, puc_due, service_due, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["name"].strip(),
                data.get("vehicle_type", "car"),
                data.get("reg_number", "").strip().upper(),
                data.get("fuel_type", "petrol"),
                float(data.get("odometer_km", 0.0)),
                data.get("insurance_due") or None,
                data.get("puc_due") or None,
                data.get("service_due") or None,
                data.get("notes", ""),
                now,
            ),
        )
        row = conn.execute("SELECT * FROM vehicles WHERE id = ?", (cur.lastrowid,)).fetchone()
    d = dict(row)
    d["total_spend"] = 0.0
    d["tx_count"] = 0
    return d


def update_vehicle(
    vehicle_id: int, updates: dict[str, Any], db_path: Optional[Path] = None
) -> Optional[dict[str, Any]]:
    fields = {k: v for k, v in updates.items() if v is not None}
    if not fields:
        with get_conn(db_path) as conn:
            row = conn.execute("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,)).fetchone()
            return dict(row) if row else None
    cols = ", ".join(f"{k} = ?" for k in fields)
    vals = list(fields.values()) + [vehicle_id]
    with get_conn(db_path) as conn:
        conn.execute(f"UPDATE vehicles SET {cols} WHERE id = ?", vals)
        row = conn.execute("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,)).fetchone()
    return dict(row) if row else None


def delete_vehicle(vehicle_id: int, db_path: Optional[Path] = None) -> bool:
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM vehicles WHERE id = ?", (vehicle_id,))
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Reminders & Tags
# ---------------------------------------------------------------------------
def list_custom_reminders(db_path: Optional[Path] = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM reminders ORDER BY CASE WHEN status='pending' THEN 0 ELSE 1 END, due_date ASC"
        ).fetchall()
    return [dict(r) for r in rows]


def create_reminder(data: dict[str, Any], db_path: Optional[Path] = None) -> dict[str, Any]:
    now = _now_iso()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO reminders (
                title, reminder_type, due_date, amount, account_id, bill_id, status, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?)
            """,
            (
                data["title"].strip(),
                data.get("reminder_type", "custom"),
                data["due_date"],
                round(float(data.get("amount", 0.0)), 2),
                data.get("account_id"),
                data.get("bill_id"),
                data.get("notes", ""),
                now,
            ),
        )
        row = conn.execute("SELECT * FROM reminders WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def update_reminder(
    reminder_id: int, updates: dict[str, Any], db_path: Optional[Path] = None
) -> Optional[dict[str, Any]]:
    fields = {k: v for k, v in updates.items() if v is not None}
    if not fields:
        with get_conn(db_path) as conn:
            row = conn.execute("SELECT * FROM reminders WHERE id = ?", (reminder_id,)).fetchone()
            return dict(row) if row else None
    cols = ", ".join(f"{k} = ?" for k in fields)
    vals = list(fields.values()) + [reminder_id]
    with get_conn(db_path) as conn:
        conn.execute(f"UPDATE reminders SET {cols} WHERE id = ?", vals)
        row = conn.execute("SELECT * FROM reminders WHERE id = ?", (reminder_id,)).fetchone()
    return dict(row) if row else None


def delete_reminder(reminder_id: int, db_path: Optional[Path] = None) -> bool:
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
        return cur.rowcount > 0


def list_tags(db_path: Optional[Path] = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute("SELECT * FROM tags ORDER BY name ASC").fetchall()
    return [dict(r) for r in rows]


def create_tag(name: str, color: str = "#7C69EF", icon: str = "tag", db_path: Optional[Path] = None) -> dict[str, Any]:
    with get_conn(db_path) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO tags (name, color, icon) VALUES (?, ?, ?)",
            (name.strip(), color, icon),
        )
        row = conn.execute("SELECT * FROM tags WHERE name = ?", (name.strip(),)).fetchone()
    return dict(row)


def delete_tag(tag_id: int, db_path: Optional[Path] = None) -> bool:
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Full JSON Backup / Restore & Reset / Optional Demo Loader
# ---------------------------------------------------------------------------
def export_backup_json(db_path: Optional[Path] = None) -> dict[str, Any]:
    with get_conn(db_path) as conn:
        payload: dict[str, Any] = {
            "app": "NidhiWealth",
            "version": 1,
            "exported_at": _now_iso(),
            "settings": [dict(r) for r in conn.execute("SELECT * FROM settings").fetchall()],
            "tags": [dict(r) for r in conn.execute("SELECT * FROM tags ORDER BY id").fetchall()],
            "accounts": [dict(r) for r in conn.execute("SELECT * FROM accounts ORDER BY id").fetchall()],
            "vehicles": [dict(r) for r in conn.execute("SELECT * FROM vehicles ORDER BY id").fetchall()],
            "bills": [dict(r) for r in conn.execute("SELECT * FROM bills ORDER BY id").fetchall()],
            "reminders": [dict(r) for r in conn.execute("SELECT * FROM reminders ORDER BY id").fetchall()],
            "transactions": [
                _row_to_dict(r)
                for r in conn.execute("SELECT * FROM transactions ORDER BY id").fetchall()
            ],
        }
    return payload


def restore_backup_json(
    data: dict[str, Any], replace: bool = True, db_path: Optional[Path] = None
) -> dict[str, int]:
    counts: dict[str, int] = {}
    with get_conn(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = OFF;")
        if replace:
            for tbl in ("transactions", "reminders", "bills", "vehicles", "accounts", "tags", "settings"):
                conn.execute(f"DELETE FROM {tbl}")

        for s in data.get("settings", []):
            conn.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                (s["key"], str(s["value"])),
            )
        counts["settings"] = len(data.get("settings", []))

        for t in data.get("tags", []):
            conn.execute(
                "INSERT OR IGNORE INTO tags (id, name, color, icon) VALUES (?, ?, ?, ?)",
                (t.get("id"), t["name"], t.get("color", "#7C69EF"), t.get("icon", "tag")),
            )
        counts["tags"] = len(data.get("tags", []))

        for a in data.get("accounts", []):
            conn.execute(
                """
                INSERT OR REPLACE INTO accounts (
                    id, name, account_type, institution, last4, balance, credit_limit,
                    billing_day, due_day, monthly_quota, color, notes, is_active, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    a.get("id"),
                    a["name"],
                    a["account_type"],
                    a.get("institution", ""),
                    a.get("last4", ""),
                    float(a.get("balance", 0.0)),
                    float(a.get("credit_limit", 0.0)),
                    a.get("billing_day"),
                    a.get("due_day"),
                    float(a.get("monthly_quota", 0.0)),
                    a.get("color", "#7C69EF"),
                    a.get("notes", ""),
                    int(a.get("is_active", 1)),
                    a.get("created_at") or _now_iso(),
                ),
            )
        counts["accounts"] = len(data.get("accounts", []))

        for v in data.get("vehicles", []):
            conn.execute(
                """
                INSERT OR REPLACE INTO vehicles (
                    id, name, vehicle_type, reg_number, fuel_type, odometer_km,
                    insurance_due, puc_due, service_due, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    v.get("id"),
                    v["name"],
                    v.get("vehicle_type", "car"),
                    v.get("reg_number", ""),
                    v.get("fuel_type", "petrol"),
                    float(v.get("odometer_km", 0.0)),
                    v.get("insurance_due"),
                    v.get("puc_due"),
                    v.get("service_due"),
                    v.get("notes", ""),
                    v.get("created_at") or _now_iso(),
                ),
            )
        counts["vehicles"] = len(data.get("vehicles", []))

        for b in data.get("bills", []):
            conn.execute(
                """
                INSERT OR REPLACE INTO bills (
                    id, name, bill_type, provider, consumer_number, amount, due_date,
                    recurrence, default_account_id, status, last_paid_date, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    b.get("id"),
                    b["name"],
                    b.get("bill_type", "electricity"),
                    b.get("provider", ""),
                    b.get("consumer_number", ""),
                    float(b.get("amount", 0.0)),
                    b["due_date"],
                    b.get("recurrence", "monthly"),
                    b.get("default_account_id"),
                    b.get("status", "pending"),
                    b.get("last_paid_date"),
                    b.get("notes", ""),
                    b.get("created_at") or _now_iso(),
                ),
            )
        counts["bills"] = len(data.get("bills", []))

        for r in data.get("reminders", []):
            conn.execute(
                """
                INSERT OR REPLACE INTO reminders (
                    id, title, reminder_type, due_date, amount, account_id, bill_id, status, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    r.get("id"),
                    r["title"],
                    r.get("reminder_type", "custom"),
                    r["due_date"],
                    float(r.get("amount", 0.0)),
                    r.get("account_id"),
                    r.get("bill_id"),
                    r.get("status", "pending"),
                    r.get("notes", ""),
                    r.get("created_at") or _now_iso(),
                ),
            )
        counts["reminders"] = len(data.get("reminders", []))

        for tx in data.get("transactions", []):
            tags_val = tx.get("tags", [])
            tags_str = json.dumps(tags_val) if isinstance(tags_val, list) else str(tags_val)
            conn.execute(
                """
                INSERT OR REPLACE INTO transactions (
                    id, tx_date, tx_type, amount, account_id, to_account_id,
                    merchant, category, tags, vehicle_id, bill_id,
                    payment_mode, source, reference_id, notes, raw_sms, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tx.get("id"),
                    tx["tx_date"],
                    tx["tx_type"],
                    float(tx["amount"]),
                    int(tx["account_id"]),
                    tx.get("to_account_id"),
                    tx["merchant"],
                    tx.get("category", "Other"),
                    tags_str,
                    tx.get("vehicle_id"),
                    tx.get("bill_id"),
                    tx.get("payment_mode", "Other"),
                    tx.get("source", "manual"),
                    tx.get("reference_id", ""),
                    tx.get("notes", ""),
                    tx.get("raw_sms", ""),
                    tx.get("created_at") or _now_iso(),
                ),
            )
        counts["transactions"] = len(data.get("transactions", []))
        conn.execute("PRAGMA foreign_keys = ON;")

    # Ensure defaults exist if backup omitted them
    init_db(db_path)
    return counts


def reset_database(db_path: Optional[Path] = None) -> None:
    """Clear all user financial data while preserving default tags & baseline settings."""
    with get_conn(db_path) as conn:
        for tbl in ("transactions", "reminders", "bills", "vehicles", "accounts", "settings"):
            conn.execute(f"DELETE FROM {tbl}")
    init_db(db_path)


def load_demo_data(db_path: Optional[Path] = None) -> dict[str, int]:
    """Optional one-click Indian demo dataset (only invoked explicitly by user in Settings)."""
    reset_database(db_path)
    today = date.today()

    update_settings(
        {
            "user_name": "Aarav",
            "quota_credit_card": 40000,
            "quota_bank": 35000,
            "quota_cash": 8000,
            "quota_wallet": 10000,
        },
        db_path,
    )

    hdfc = create_account(
        {
            "name": "HDFC Savings",
            "account_type": "bank",
            "institution": "HDFC Bank",
            "last4": "4521",
            "balance": 245000,
            "color": "#4F6BED",
        },
        db_path,
    )
    sbi = create_account(
        {
            "name": "SBI Salary",
            "account_type": "bank",
            "institution": "State Bank of India",
            "last4": "8810",
            "balance": 112500,
            "color": "#2563EB",
        },
        db_path,
    )
    cc_regalia = create_account(
        {
            "name": "HDFC Millennia Card",
            "account_type": "credit_card",
            "institution": "HDFC Bank",
            "last4": "9012",
            "balance": 0,
            "credit_limit": 200000,
            "billing_day": 12,
            "due_day": 2,
            "color": "#7C69EF",
        },
        db_path,
    )
    cc_icici = create_account(
        {
            "name": "ICICI Amazon Pay Card",
            "account_type": "credit_card",
            "institution": "ICICI Bank",
            "last4": "3344",
            "balance": 0,
            "credit_limit": 150000,
            "billing_day": 18,
            "due_day": 6,
            "color": "#F59E0B",
        },
        db_path,
    )
    cash = create_account(
        {
            "name": "Cash in Hand",
            "account_type": "cash",
            "institution": "Cash",
            "balance": 9500,
            "color": "#10B981",
        },
        db_path,
    )
    amazon = create_account(
        {
            "name": "Amazon Pay",
            "account_type": "wallet",
            "institution": "Amazon",
            "balance": 3400,
            "color": "#FF9900",
        },
        db_path,
    )
    flipkart = create_account(
        {
            "name": "Flipkart SuperMoney",
            "account_type": "wallet",
            "institution": "Flipkart",
            "balance": 1850,
            "color": "#2874F0",
        },
        db_path,
    )

    car = create_vehicle(
        {
            "name": "Hyundai Creta SX",
            "vehicle_type": "car",
            "reg_number": "KA-01-MX-4829",
            "fuel_type": "petrol",
            "odometer_km": 24350,
            "insurance_due": (today + timedelta(days=24)).isoformat(),
            "puc_due": (today + timedelta(days=48)).isoformat(),
        },
        db_path,
    )
    bike = create_vehicle(
        {
            "name": "Royal Enfield Hunter 350",
            "vehicle_type": "bike",
            "reg_number": "KA-01-JN-7721",
            "fuel_type": "petrol",
            "odometer_km": 8120,
            "insurance_due": (today + timedelta(days=75)).isoformat(),
            "puc_due": (today + timedelta(days=12)).isoformat(),
        },
        db_path,
    )

    create_bill(
        {
            "name": "Home Electricity",
            "bill_type": "electricity",
            "provider": "BESCOM",
            "consumer_number": "1045982311",
            "amount": 2480,
            "due_date": (today + timedelta(days=4)).isoformat(),
            "recurrence": "monthly",
            "default_account_id": hdfc["id"],
        },
        db_path,
    )
    create_bill(
        {
            "name": "Piped Cooking Gas",
            "bill_type": "gas",
            "provider": "GAIL Gas",
            "consumer_number": "BP-9902314",
            "amount": 920,
            "due_date": (today + timedelta(days=9)).isoformat(),
            "recurrence": "bimonthly",
            "default_account_id": hdfc["id"],
        },
        db_path,
    )

    sample_txs = [
        (0, "income", 145000, sbi["id"], None, "Monthly Salary Credit", "Salary", ["Salary"], None, "NEFT"),
        (1, "expense", 3200, cc_regalia["id"], None, "IndianOil Petrol Pump", "Fuel", ["Fuel", "Car/Bike"], car["id"], "Card"),
        (2, "expense", 1850, cc_icici["id"], None, "Crossword & Kindle Books", "Books", ["Books", "Education"], None, "Card"),
        (3, "expense", 1490, cc_regalia["id"], None, "BookMyShow IMAX Tickets", "Entertainment", ["Entertainment"], None, "Card"),
        (4, "expense", 650, cash["id"], None, "Local Sabzi Mandi & Fruits", "Groceries", ["Groceries"], None, "Cash"),
        (5, "expense", 820, amazon["id"], None, "Amazon Pantry Essentials", "Groceries", ["Groceries"], None, "Wallet"),
        (7, "expense", 980, hdfc["id"], None, "HPCL Fuel Station", "Fuel", ["Fuel", "Car/Bike"], bike["id"], "UPI"),
        (9, "expense", 4200, cc_icici["id"], None, "Udemy & Coursera Annual", "Education", ["Education"], None, "Card"),
        (11, "expense", 2340, hdfc["id"], None, "BESCOM Electricity Bill", "Electricity", ["Electricity", "Utility"], None, "UPI"),
        (14, "expense", 1250, flipkart["id"], None, "Flipkart Electronics", "Shopping", ["Shopping"], None, "Wallet"),
        (18, "expense", 1600, cash["id"], None, "Bike Periodic Service", "Car/Bike", ["Car/Bike"], bike["id"], "Cash"),
        (25, "transfer", 5000, hdfc["id"], cash["id"], "HDFC ATM Withdrawal", "ATM Withdrawal", ["ATM Withdrawal"], None, "ATM"),
        (35, "income", 145000, sbi["id"], None, "Monthly Salary Credit", "Salary", ["Salary"], None, "NEFT"),
        (38, "expense", 18500, hdfc["id"], None, "Apartment Rent", "Rent", ["Rent"], None, "IMPS"),
        (42, "expense", 5400, cc_regalia["id"], None, "Car Wheel Alignment & Wash", "Car/Bike", ["Car/Bike"], car["id"], "Card"),
        (65, "income", 145000, sbi["id"], None, "Monthly Salary Credit", "Salary", ["Salary"], None, "NEFT"),
        (70, "expense", 21000, hdfc["id"], None, "Quarterly Investments SIP", "Investments", ["Investments"], None, "AutoDebit"),
    ]
    for days_ago, ttype, amt, acc_id, to_id, merch, cat, tags, veh_id, mode in sample_txs:
        create_transaction(
            {
                "tx_date": (today - timedelta(days=days_ago)).isoformat(),
                "tx_type": ttype,
                "amount": amt,
                "account_id": acc_id,
                "to_account_id": to_id,
                "merchant": merch,
                "category": cat,
                "tags": tags,
                "vehicle_id": veh_id,
                "payment_mode": mode,
                "source": "manual",
            },
            db_path,
        )

    return {"accounts": 7, "vehicles": 2, "bills": 2, "transactions": len(sample_txs)}
