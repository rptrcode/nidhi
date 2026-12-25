"""Statement reminder and recurring bill use cases."""

import calendar
from collections.abc import Callable
from datetime import date

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.categories import CategoryInfo

from .config import load_reminder_config
from .interfaces import ReminderRepository
from .models import MarkBillPaidResult, RecurringBill, RecurringBillView, StatementReminder

RecordExpenseFn = Callable[[int, str, int, int | None, list[str] | None], int]


def advance_due_date(current_iso: str, cadence: str) -> tuple[str, bool]:
    """Advance a bill's due date by its cadence with end-of-month clamping."""
    if cadence == "one_time":
        return current_iso, False
    months_map = {
        "monthly": 1,
        "quarterly": 3,
        "half_yearly": 6,
        "yearly": 12,
    }
    months = months_map[cadence]
    current = date.fromisoformat(current_iso)
    total_months = (current.year * 12 + (current.month - 1)) + months
    next_year, zero_month = divmod(total_months, 12)
    next_month = zero_month + 1
    clamped_day = min(current.day, calendar.monthrange(next_year, next_month)[1])
    return date(next_year, next_month, clamped_day).isoformat(), True


class ReminderService:
    """Coordinate statement reminders, recurring bills, and one-click bill payments."""

    def __init__(
        self,
        repository: ReminderRepository,
        match_card: Callable[[str, str], tuple[int | None, int]],
        read_categories: Callable[[], dict[int, CategoryInfo]] = lambda: {},
        category_exists: Callable[[int], bool] = lambda _cid: True,
        record_expense: RecordExpenseFn | None = None,
        today_provider: Callable[[], date] = date.today,
    ) -> None:
        self._repository = repository
        self._match_card = match_card
        self._read_categories = read_categories
        self._category_exists = category_exists
        self._record_expense = record_expense
        self._today = today_provider

    def record_statement(self, bank: str, suffix: str, due_date: str, total_paise: int,
                         minimum_paise: int, receipt: str) -> tuple[StatementReminder | None, int | None]:
        account_id, count = self._match_card(suffix, bank)
        if count != 1 or account_id is None:
            return None, None
        if minimum_paise > total_paise:
            raise ConflictError("Statement minimum amount cannot exceed the total amount")
        reminder, created = self._repository.create_or_get(
            bank, suffix, due_date, total_paise, minimum_paise, receipt,
        )
        return StatementReminder(**{**reminder.__dict__, "created": created}), account_id

    def list_statements(self) -> list[StatementReminder]:
        """Return stored statement reminders in due-date order."""
        return self._repository.list_statements()

    def list_bills(self) -> list[RecurringBillView]:
        """Return all recurring bills hydrated with due status and category info."""
        categories = self._read_categories()
        today = self._today()
        return [self._to_view(bill, categories, today) for bill in self._repository.list_bills()]

    def create_bill(
        self,
        name: str,
        bill_type: str,
        amount_paise: int,
        cadence: str,
        next_due_date: str,
        remind_days_before: int | None,
        account_id: int | None,
        category_id: int | None,
        notes: str,
    ) -> RecurringBillView:
        if category_id is not None and not self._category_exists(category_id):
            raise NotFoundError("Category not found")
        lead_days = (
            remind_days_before
            if remind_days_before is not None
            else load_reminder_config().lead_days_for(bill_type)
        )
        created = self._repository.create_bill(
            name, bill_type, amount_paise, cadence, next_due_date,
            lead_days, account_id, category_id, notes,
        )
        return self._to_view(created, self._read_categories(), self._today())

    def update_bill(
        self,
        bill_id: int,
        name: str,
        bill_type: str,
        amount_paise: int,
        cadence: str,
        next_due_date: str,
        remind_days_before: int | None,
        account_id: int | None,
        category_id: int | None,
        notes: str,
        is_active: bool,
    ) -> RecurringBillView:
        if category_id is not None and not self._category_exists(category_id):
            raise NotFoundError("Category not found")
        lead_days = (
            remind_days_before
            if remind_days_before is not None
            else load_reminder_config().lead_days_for(bill_type)
        )
        updated = self._repository.update_bill(
            bill_id, name, bill_type, amount_paise, cadence, next_due_date,
            lead_days, account_id, category_id, notes, is_active,
        )
        return self._to_view(updated, self._read_categories(), self._today())

    def mark_bill_paid(
        self,
        bill_id: int,
        account_id: int,
        amount_paise: int | None = None,
    ) -> MarkBillPaidResult:
        """Record the bill payment as a committed expense and advance its schedule."""
        bill = self._repository.get_bill(bill_id)
        if bill is None:
            raise NotFoundError("Recurring bill not found")
        if not bill.is_active:
            raise ConflictError("This bill is already completed.")
        if self._record_expense is None:
            raise RuntimeError("Expense recording hook is not configured.")

        paid_amount = amount_paise if amount_paise is not None else bill.amount_paise
        expense_id = self._record_expense(
            account_id,
            bill.name,
            paid_amount,
            bill.category_id,
            [bill.bill_type, "bill"],
        )
        next_due, still_active = advance_due_date(bill.next_due_date, bill.cadence)
        updated = self._repository.advance_bill_after_payment(bill.id, next_due, still_active)
        view = self._to_view(updated, self._read_categories(), self._today())
        return MarkBillPaidResult(bill=view, expense_id=expense_id, paid_amount_paise=paid_amount)

    def snooze_bill(self, bill_id: int, snooze_until: str) -> RecurringBillView:
        """Snooze an active bill reminder until a date on or after today."""
        bill = self._repository.get_bill(bill_id)
        if bill is None:
            raise NotFoundError("Recurring bill not found")
        if not bill.is_active:
            raise ConflictError("Completed bills cannot be snoozed.")
        today = self._today()
        if date.fromisoformat(snooze_until) < today:
            raise ConflictError("Snooze date cannot be in the past.")
        updated = self._repository.snooze_bill(bill_id, snooze_until)
        return self._to_view(updated, self._read_categories(), today)

    def reminder_config(self) -> tuple[int, int]:
        """Return (default_notification_hour, default_calendar_duration_minutes)."""
        cfg = load_reminder_config()
        return cfg.default_notification_hour, cfg.default_calendar_duration_minutes

    def delete_bill(self, bill_id: int) -> None:
        self._repository.delete_bill(bill_id)

    @staticmethod
    def _to_view(
        bill: RecurringBill,
        categories: dict[int, CategoryInfo],
        today: date,
    ) -> RecurringBillView:
        cat = categories.get(bill.category_id) if bill.category_id is not None else None
        due = date.fromisoformat(bill.next_due_date)
        days_until = (due - today).days
        if not bill.is_active:
            status = "completed"
        elif days_until < 0:
            status = "overdue"
        elif days_until <= bill.remind_days_before:
            status = "due_soon"
        else:
            status = "upcoming"
        return RecurringBillView(
            id=bill.id,
            name=bill.name,
            bill_type=bill.bill_type,
            amount_paise=bill.amount_paise,
            cadence=bill.cadence,
            next_due_date=bill.next_due_date,
            remind_days_before=bill.remind_days_before,
            account_id=bill.account_id,
            category_id=bill.category_id,
            category_name=cat.name if cat else None,
            category_color=cat.color_hex if cat else None,
            notes=bill.notes,
            is_active=bill.is_active,
            last_paid_at=bill.last_paid_at,
            snoozed_until=bill.snoozed_until,
            created_at=bill.created_at,
            days_until_due=days_until,
            status=status,
        )
