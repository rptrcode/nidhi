"""Wealth analytics, monthly quota tracking, and unified reminders for NidhiWealth."""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Optional

from backend import db


def _month_bounds(ref: date) -> tuple[date, date]:
    first = ref.replace(day=1)
    last = ref.replace(day=calendar.monthrange(ref.year, ref.month)[1])
    return first, last


def _shift_months(d: date, delta_months: int) -> date:
    total = (d.year * 12 + (d.month - 1)) + delta_months
    year = total // 12
    month = (total % 12) + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _period_bounds(period: str, today: date) -> tuple[date, date, date, date]:
    """Return (start, end, prev_start, prev_end) for week/month/qtr/year."""
    if period == "week":
        start = today - timedelta(days=today.weekday())
        end = start + timedelta(days=6)
        prev_start = start - timedelta(days=7)
        prev_end = start - timedelta(days=1)
    elif period == "qtr":
        q_start_month = ((today.month - 1) // 3) * 3 + 1
        start = date(today.year, q_start_month, 1)
        end_month = q_start_month + 2
        end = date(today.year, end_month, calendar.monthrange(today.year, end_month)[1])
        prev_start = _shift_months(start, -3)
        prev_end = start - timedelta(days=1)
    elif period == "year":
        start = date(today.year, 1, 1)
        end = date(today.year, 12, 31)
        prev_start = date(today.year - 1, 1, 1)
        prev_end = date(today.year - 1, 12, 31)
    else:  # month
        start, end = _month_bounds(today)
        prev_ref = _shift_months(start, -1)
        prev_start, prev_end = _month_bounds(prev_ref)
    return start, end, prev_start, prev_end


def _pct_change(current: float, previous: float) -> Optional[float]:
    if previous <= 0:
        return None
    return round(((current - previous) / previous) * 100.0, 1)


def _next_day_of_month(due_day: int, today: date) -> date:
    clamped = min(due_day, calendar.monthrange(today.year, today.month)[1])
    candidate = date(today.year, today.month, clamped)
    if candidate < today:
        nxt = _shift_months(today.replace(day=1), 1)
        clamped_n = min(due_day, calendar.monthrange(nxt.year, nxt.month)[1])
        candidate = date(nxt.year, nxt.month, clamped_n)
    return candidate


def get_monthly_quotas(
    ref_month: Optional[str] = None, db_path: Optional[Path] = None
) -> dict[str, Any]:
    """Compute monthly spend vs configured quota for credit_card, bank, cash, and wallet."""
    today = date.today()
    if ref_month and len(ref_month) == 7:
        y, m = int(ref_month[:4]), int(ref_month[5:7])
        ref_date = date(y, m, 1)
    else:
        ref_date = today.replace(day=1)

    m_start, m_end = _month_bounds(ref_date)
    settings = db.get_settings(db_path)

    spent_by_type = {"credit_card": 0.0, "bank": 0.0, "cash": 0.0, "wallet": 0.0}
    spent_by_account: dict[int, float] = {}

    with db.get_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT a.id AS account_id, a.account_type, COALESCE(SUM(t.amount), 0) AS spent
            FROM transactions t
            JOIN accounts a ON a.id = t.account_id
            WHERE t.tx_type = 'expense' AND t.tx_date >= ? AND t.tx_date <= ?
            GROUP BY a.id, a.account_type
            """,
            (m_start.isoformat(), m_end.isoformat()),
        ).fetchall()
        for r in rows:
            atype = r["account_type"]
            val = round(float(r["spent"]), 2)
            spent_by_type[atype] = round(spent_by_type.get(atype, 0.0) + val, 2)
            spent_by_account[int(r["account_id"])] = val

    days_total = (m_end - m_start).days + 1
    days_left = max(1, (m_end - today).days + 1) if m_start <= today <= m_end else days_total

    quotas_map = {
        "credit_card": float(settings["quota_credit_card"]),
        "bank": float(settings["quota_bank"]),
        "cash": float(settings["quota_cash"]),
        "wallet": float(settings["quota_wallet"]),
    }

    buckets: list[dict[str, Any]] = []
    labels = {
        "credit_card": "Credit Cards",
        "bank": "Bank Accounts",
        "cash": "Cash",
        "wallet": "Wallets",
    }
    for key in ("credit_card", "bank", "cash", "wallet"):
        limit_val = quotas_map[key]
        spent_val = spent_by_type[key]
        remaining = round(limit_val - spent_val, 2) if limit_val > 0 else 0.0
        pct = round((spent_val / limit_val) * 100.0, 1) if limit_val > 0 else 0.0
        if limit_val <= 0:
            status = "unset"
        elif pct >= 100:
            status = "exceeded"
        elif pct >= 80:
            status = "warning"
        else:
            status = "ok"
        buckets.append(
            {
                "key": key,
                "label": labels[key],
                "quota": limit_val,
                "spent": spent_val,
                "remaining": remaining,
                "percent": pct,
                "status": status,
                "daily_safe": round(max(0.0, remaining) / days_left, 2) if limit_val > 0 else 0.0,
            }
        )

    accounts = db.list_accounts(db_path=db_path)
    per_account = []
    for acc in accounts:
        if float(acc.get("monthly_quota") or 0) > 0:
            lim = float(acc["monthly_quota"])
            sp = spent_by_account.get(acc["id"], 0.0)
            pct = round((sp / lim) * 100.0, 1)
            per_account.append(
                {
                    "account_id": acc["id"],
                    "name": acc["name"],
                    "account_type": acc["account_type"],
                    "quota": lim,
                    "spent": sp,
                    "remaining": round(lim - sp, 2),
                    "percent": pct,
                    "status": "exceeded" if pct >= 100 else ("warning" if pct >= 80 else "ok"),
                }
            )

    return {
        "month": m_start.strftime("%Y-%m"),
        "days_left": days_left,
        "buckets": buckets,
        "per_account": per_account,
    }


def get_unified_reminders(db_path: Optional[Path] = None) -> list[dict[str, Any]]:
    """Combine auto-reminders (credit card dues, bills, vehicle renewals) with custom reminders."""
    today = date.today()
    items: list[dict[str, Any]] = []

    # 1. Pending utility bills (Electricity, Gas, etc.)
    for b in db.list_bills(db_path):
        if b["status"] != "pending":
            continue
        due = date.fromisoformat(b["due_date"])
        days_left = (due - today).days
        items.append(
            {
                "id": f"bill-{b['id']}",
                "source_type": "bill",
                "source_id": b["id"],
                "title": f"{b['name']} Bill" + (f" ({b['provider']})" if b["provider"] else ""),
                "category": b["bill_type"].title(),
                "due_date": b["due_date"],
                "days_left": days_left,
                "urgency": "overdue" if days_left < 0 else ("soon" if days_left <= 7 else "upcoming"),
                "amount": float(b["amount"]),
                "account_id": b["default_account_id"],
                "actionable": True,
                "notes": b["consumer_number"],
            }
        )

    # 2. Credit card payment dates
    for c in db.list_accounts("credit_card", db_path):
        if not c.get("due_day"):
            continue
        due = _next_day_of_month(int(c["due_day"]), today)
        days_left = (due - today).days
        outstanding = float(c["balance"])
        if outstanding > 0 or days_left <= 15:
            items.append(
                {
                    "id": f"card-{c['id']}",
                    "source_type": "credit_card",
                    "source_id": c["id"],
                    "title": f"{c['name']} Bill Payment",
                    "category": "Credit Card",
                    "due_date": due.isoformat(),
                    "days_left": days_left,
                    "urgency": "overdue" if days_left < 0 else ("soon" if days_left <= 7 else "upcoming"),
                    "amount": outstanding,
                    "account_id": c["id"],
                    "actionable": True,
                    "notes": f"Card ending {c['last4']}" if c.get("last4") else "",
                }
            )

    # 3. Vehicle renewals (Insurance, PUC, Service) within 45 days or overdue
    for v in db.list_vehicles(db_path):
        for field, label in (
            ("insurance_due", "Insurance Renewal"),
            ("puc_due", "PUC Certificate"),
            ("service_due", "Scheduled Service"),
        ):
            due_str = v.get(field)
            if not due_str:
                continue
            try:
                due = date.fromisoformat(due_str)
            except ValueError:
                continue
            days_left = (due - today).days
            if days_left <= 45:
                items.append(
                    {
                        "id": f"veh-{v['id']}-{field}",
                        "source_type": "vehicle",
                        "source_id": v["id"],
                        "title": f"{v['name']} — {label}",
                        "category": v["vehicle_type"].title(),
                        "due_date": due_str,
                        "days_left": days_left,
                        "urgency": "overdue" if days_left < 0 else ("soon" if days_left <= 10 else "upcoming"),
                        "amount": 0.0,
                        "account_id": None,
                        "actionable": False,
                        "notes": v.get("reg_number", ""),
                    }
                )

    # 4. Custom reminders
    for r in db.list_custom_reminders(db_path):
        if r["status"] == "done":
            continue
        due = date.fromisoformat(r["due_date"])
        days_left = (due - today).days
        items.append(
            {
                "id": f"rem-{r['id']}",
                "source_type": "custom",
                "source_id": r["id"],
                "title": r["title"],
                "category": r["reminder_type"].replace("_", " ").title(),
                "due_date": r["due_date"],
                "days_left": days_left,
                "urgency": "overdue" if days_left < 0 else ("soon" if days_left <= 7 else "upcoming"),
                "amount": float(r["amount"]),
                "account_id": r["account_id"],
                "actionable": True,
                "notes": r.get("notes", ""),
            }
        )

    items.sort(key=lambda x: (x["days_left"], x["title"]))
    return items


def get_wealth_summary(
    period: str = "month", db_path: Optional[Path] = None
) -> dict[str, Any]:
    """Build complete dashboard analytics for week / month / qtr / year."""
    today = date.today()
    start, end, prev_start, prev_end = _period_bounds(period, today)

    accounts = db.list_accounts(db_path=db_path)
    bank_total = round(sum(a["balance"] for a in accounts if a["account_type"] == "bank"), 2)
    cash_total = round(sum(a["balance"] for a in accounts if a["account_type"] == "cash"), 2)
    wallet_total = round(sum(a["balance"] for a in accounts if a["account_type"] == "wallet"), 2)
    cc_used = round(sum(a["balance"] for a in accounts if a["account_type"] == "credit_card"), 2)
    cc_limit = round(sum(a["credit_limit"] for a in accounts if a["account_type"] == "credit_card"), 2)
    total_assets = round(bank_total + cash_total + wallet_total, 2)
    net_worth = round(total_assets - cc_used, 2)

    with db.get_conn(db_path) as conn:
        cur_agg = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN tx_type = 'income' THEN amount ELSE 0 END), 0) AS inc,
                COALESCE(SUM(CASE WHEN tx_type = 'expense' THEN amount ELSE 0 END), 0) AS exp
            FROM transactions
            WHERE tx_date >= ? AND tx_date <= ?
            """,
            (start.isoformat(), end.isoformat()),
        ).fetchone()
        prev_agg = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN tx_type = 'income' THEN amount ELSE 0 END), 0) AS inc,
                COALESCE(SUM(CASE WHEN tx_type = 'expense' THEN amount ELSE 0 END), 0) AS exp
            FROM transactions
            WHERE tx_date >= ? AND tx_date <= ?
            """,
            (prev_start.isoformat(), prev_end.isoformat()),
        ).fetchone()

        cat_rows = conn.execute(
            """
            SELECT category, COALESCE(SUM(amount), 0) AS total, COUNT(*) AS count
            FROM transactions
            WHERE tx_type = 'expense' AND tx_date >= ? AND tx_date <= ?
            GROUP BY category
            ORDER BY total DESC
            LIMIT 8
            """,
            (start.isoformat(), end.isoformat()),
        ).fetchall()

        all_txs = conn.execute(
            """
            SELECT tx_date, tx_type, amount
            FROM transactions
            WHERE tx_type IN ('income', 'expense')
            ORDER BY tx_date ASC
            """
        ).fetchall()

    income = round(float(cur_agg["inc"]), 2)
    expense = round(float(cur_agg["exp"]), 2)
    prev_income = round(float(prev_agg["inc"]), 2)
    prev_expense = round(float(prev_agg["exp"]), 2)
    net_savings = round(income - expense, 2)
    savings_rate = round((net_savings / income) * 100.0, 1) if income > 0 else 0.0

    # Build period bar chart buckets (matches the sleek Analytics chart in app1.webp)
    bars: list[dict[str, Any]] = []
    tx_list = [dict(r) for r in all_txs]

    if period == "week":
        for i in range(7):
            d = start + timedelta(days=i)
            iso = d.isoformat()
            inc_v = sum(t["amount"] for t in tx_list if t["tx_date"] == iso and t["tx_type"] == "income")
            exp_v = sum(t["amount"] for t in tx_list if t["tx_date"] == iso and t["tx_type"] == "expense")
            bars.append(
                {
                    "label": d.strftime("%a"),
                    "income": round(inc_v, 2),
                    "expense": round(exp_v, 2),
                    "value": round(exp_v if exp_v > 0 else inc_v, 2),
                    "active": d == today,
                }
            )
    elif period == "month":
        # Show last 6 months with current month highlighted (just like Jan..Jun in app1.webp)
        for offset in range(-5, 1):
            m_ref = _shift_months(today.replace(day=1), offset)
            ms, me = _month_bounds(m_ref)
            ms_s, me_s = ms.isoformat(), me.isoformat()
            inc_v = sum(
                t["amount"] for t in tx_list if ms_s <= t["tx_date"] <= me_s and t["tx_type"] == "income"
            )
            exp_v = sum(
                t["amount"] for t in tx_list if ms_s <= t["tx_date"] <= me_s and t["tx_type"] == "expense"
            )
            bars.append(
                {
                    "label": m_ref.strftime("%b"),
                    "income": round(inc_v, 2),
                    "expense": round(exp_v, 2),
                    "value": round(exp_v, 2),
                    "active": offset == 0,
                }
            )
    elif period == "qtr":
        # Show 4 quarters ending at current quarter
        cur_q_start = date(today.year, ((today.month - 1) // 3) * 3 + 1, 1)
        for q_off in range(-3, 1):
            qs = _shift_months(cur_q_start, q_off * 3)
            qe_m = qs.month + 2
            qe = date(qs.year, qe_m, calendar.monthrange(qs.year, qe_m)[1])
            qs_s, qe_s = qs.isoformat(), qe.isoformat()
            inc_v = sum(
                t["amount"] for t in tx_list if qs_s <= t["tx_date"] <= qe_s and t["tx_type"] == "income"
            )
            exp_v = sum(
                t["amount"] for t in tx_list if qs_s <= t["tx_date"] <= qe_s and t["tx_type"] == "expense"
            )
            q_num = ((qs.month - 1) // 3) + 1
            bars.append(
                {
                    "label": f"Q{q_num} '{str(qs.year)[2:]}",
                    "income": round(inc_v, 2),
                    "expense": round(exp_v, 2),
                    "value": round(exp_v, 2),
                    "active": q_off == 0,
                }
            )
    else:  # year
        for m in range(1, 13):
            ms = date(today.year, m, 1)
            me = date(today.year, m, calendar.monthrange(today.year, m)[1])
            ms_s, me_s = ms.isoformat(), me.isoformat()
            inc_v = sum(
                t["amount"] for t in tx_list if ms_s <= t["tx_date"] <= me_s and t["tx_type"] == "income"
            )
            exp_v = sum(
                t["amount"] for t in tx_list if ms_s <= t["tx_date"] <= me_s and t["tx_type"] == "expense"
            )
            bars.append(
                {
                    "label": ms.strftime("%b"),
                    "income": round(inc_v, 2),
                    "expense": round(exp_v, 2),
                    "value": round(exp_v, 2),
                    "active": m == today.month,
                }
            )

    # Build Wealth / Net Worth curve (last 8 checkpoints working backward from current net_worth)
    wealth_series: list[dict[str, Any]] = []
    if period == "week":
        points = [today - timedelta(days=i) for i in range(6, -1, -1)]
        fmt = "%d %b"
    elif period == "year":
        points = [date(today.year, m, calendar.monthrange(today.year, m)[1]) for m in range(1, today.month + 1)]
        if len(points) < 2:
            points = [_shift_months(today.replace(day=1), -1), today]
        fmt = "%b"
    else:
        span_days = 28 if period == "month" else 84
        step = max(1, span_days // 7)
        points = [today - timedelta(days=step * i) for i in range(7, -1, -1)]
        fmt = "%d %b"

    for pt in points:
        pt_iso = pt.isoformat()
        # Net flow that happened strictly AFTER pt -> subtract from today's net worth
        after_flow = sum(
            (t["amount"] if t["tx_type"] == "income" else -t["amount"])
            for t in tx_list
            if t["tx_date"] > pt_iso
        )
        wealth_series.append(
            {
                "date": pt_iso,
                "label": pt.strftime(fmt),
                "net_worth": round(net_worth - after_flow, 2),
            }
        )

    categories = [
        {"category": r["category"], "total": round(float(r["total"]), 2), "count": int(r["count"])}
        for r in cat_rows
    ]

    quotas = get_monthly_quotas(db_path=db_path)
    reminders = get_unified_reminders(db_path=db_path)

    return {
        "period": period,
        "range": {"start": start.isoformat(), "end": end.isoformat()},
        "overview": {
            "net_worth": net_worth,
            "total_assets": total_assets,
            "bank_total": bank_total,
            "cash_total": cash_total,
            "wallet_total": wallet_total,
            "credit_card_used": cc_used,
            "credit_card_limit": cc_limit,
            "credit_utilization_pct": round((cc_used / cc_limit) * 100.0, 1) if cc_limit > 0 else 0.0,
            "income": income,
            "expense": expense,
            "net_savings": net_savings,
            "savings_rate": savings_rate,
            "income_delta_pct": _pct_change(income, prev_income),
            "expense_delta_pct": _pct_change(expense, prev_expense),
        },
        "analytics_bars": bars,
        "wealth_trend": wealth_series,
        "categories": categories,
        "quotas": quotas,
        "reminders_count": len(reminders),
        "urgent_reminders": reminders[:5],
    }
