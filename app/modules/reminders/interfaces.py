"""Persistence contracts for statement reminders and recurring bills."""

from typing import Protocol

from .models import RecurringBill, StatementReminder


class ReminderRepository(Protocol):
    """Store idempotent statement reminders and recurring bills."""

    def create_or_get(self, bank: str, suffix: str, due_date: str, total_paise: int,
                      minimum_paise: int, receipt: str) -> tuple[StatementReminder, bool]: ...

    def list_statements(self) -> list[StatementReminder]: ...

    def list_bills(self) -> list[RecurringBill]: ...

    def get_bill(self, bill_id: int) -> RecurringBill | None: ...

    def create_bill(
        self,
        name: str,
        bill_type: str,
        amount_paise: int,
        cadence: str,
        next_due_date: str,
        remind_days_before: int,
        account_id: int | None,
        category_id: int | None,
        notes: str,
    ) -> RecurringBill: ...

    def update_bill(
        self,
        bill_id: int,
        name: str,
        bill_type: str,
        amount_paise: int,
        cadence: str,
        next_due_date: str,
        remind_days_before: int,
        account_id: int | None,
        category_id: int | None,
        notes: str,
        is_active: bool,
    ) -> RecurringBill: ...

    def advance_bill_after_payment(
        self,
        bill_id: int,
        next_due_date: str,
        is_active: bool,
    ) -> RecurringBill: ...

    def snooze_bill(self, bill_id: int, snoozed_until: str) -> RecurringBill: ...

    def delete_bill(self, bill_id: int) -> None: ...
