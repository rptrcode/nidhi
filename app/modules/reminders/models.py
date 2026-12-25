"""Reminder records owned by the reminders module."""

from dataclasses import dataclass


@dataclass(frozen=True)
class StatementReminder:
    """A credit-card statement payment reminder."""

    id: int
    bank: str
    account_suffix: str
    due_date: str
    total_amount_paise: int
    minimum_amount_paise: int
    receipt: str
    created: bool


@dataclass(frozen=True)
class RecurringBill:
    """One saved recurring bill, subscription, or renewal obligation."""

    id: int
    name: str
    bill_type: str
    amount_paise: int
    cadence: str
    next_due_date: str
    remind_days_before: int
    account_id: int | None
    category_id: int | None
    notes: str
    is_active: bool
    last_paid_at: str | None
    snoozed_until: str | None
    created_at: str


@dataclass(frozen=True)
class RecurringBillView:
    """A recurring bill enriched with server-calculated due status and display metadata."""

    id: int
    name: str
    bill_type: str
    amount_paise: int
    cadence: str
    next_due_date: str
    remind_days_before: int
    account_id: int | None
    category_id: int | None
    category_name: str | None
    category_color: str | None
    notes: str
    is_active: bool
    last_paid_at: str | None
    snoozed_until: str | None
    created_at: str
    days_until_due: int
    status: str  # "overdue", "due_soon", "upcoming", "completed"


@dataclass(frozen=True)
class MarkBillPaidResult:
    """Outcome of recording a bill payment as a committed expense and advancing its schedule."""

    bill: RecurringBillView
    expense_id: int
    paid_amount_paise: int
