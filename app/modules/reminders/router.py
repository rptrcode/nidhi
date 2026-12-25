"""HTTP endpoints for statement reminders and recurring bills."""

from typing import Annotated

from fastapi import APIRouter, Path, Response, status

from .dependencies import ReminderServiceDep
from .models import MarkBillPaidResult, RecurringBillView
from .schemas import (
    BillSnoozeInput,
    MarkBillPaidInput,
    MarkBillPaidResponse,
    RecurringBillCreate,
    RecurringBillResponse,
    RecurringBillUpdate,
    ReminderConfigResponse,
    StatementReminderInput,
    StatementReminderResponse,
    StatementReminderRow,
)

router = APIRouter(prefix="/api/reminders", tags=["reminders"])


@router.get("/statements", response_model=list[StatementReminderRow])
def list_statement_reminders(service: ReminderServiceDep) -> list[StatementReminderRow]:
    """List saved statement reminders for the Reminders screen."""
    return [StatementReminderRow(
        id=row.id, bank=row.bank, account_suffix=row.account_suffix, due_date=row.due_date,
        total_amount_paise=row.total_amount_paise, minimum_amount_paise=row.minimum_amount_paise,
    ) for row in service.list_statements()]


@router.post("/statements", response_model=StatementReminderResponse)
def create_statement_reminder(payload: StatementReminderInput,
                              service: ReminderServiceDep) -> StatementReminderResponse:
    """Create or return the reminder for a uniquely matched card statement."""
    reminder, account_id = service.record_statement(
        payload.bank, payload.account_suffix, payload.due_date.isoformat(),
        payload.total_amount_paise, payload.minimum_amount_paise, payload.receipt,
    )
    if reminder is None:
        return StatementReminderResponse(status="unmatched")
    return StatementReminderResponse(
        status="created" if reminder.created else "existing",
        reminder_id=reminder.id, matched_account_id=account_id,
    )


@router.get("/bills", response_model=list[RecurringBillResponse])
def list_recurring_bills(service: ReminderServiceDep) -> list[RecurringBillView]:
    """List all recurring bills, subscriptions, and renewals."""
    return service.list_bills()


@router.post("/bills", response_model=RecurringBillResponse, status_code=status.HTTP_201_CREATED)
def create_recurring_bill(
    payload: RecurringBillCreate,
    service: ReminderServiceDep,
) -> RecurringBillView:
    """Create a recurring bill, subscription, or renewal."""
    return service.create_bill(
        payload.name,
        payload.bill_type,
        payload.amount_paise,
        payload.cadence,
        payload.next_due_date.isoformat(),
        payload.remind_days_before,
        payload.account_id,
        payload.category_id,
        payload.notes,
    )


@router.put("/bills/{bill_id}", response_model=RecurringBillResponse)
def update_recurring_bill(
    bill_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
    payload: RecurringBillUpdate,
    service: ReminderServiceDep,
) -> RecurringBillView:
    """Update a recurring bill or renewal."""
    return service.update_bill(
        bill_id,
        payload.name,
        payload.bill_type,
        payload.amount_paise,
        payload.cadence,
        payload.next_due_date.isoformat(),
        payload.remind_days_before,
        payload.account_id,
        payload.category_id,
        payload.notes,
        payload.is_active,
    )


@router.post("/bills/{bill_id}/mark-paid", response_model=MarkBillPaidResponse)
def mark_recurring_bill_paid(
    bill_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
    payload: MarkBillPaidInput,
    service: ReminderServiceDep,
) -> MarkBillPaidResult:
    """Record a bill payment as a committed expense and advance its next due date."""
    return service.mark_bill_paid(bill_id, payload.account_id, payload.amount_paise)


@router.get("/config", response_model=ReminderConfigResponse)
def get_reminder_config(service: ReminderServiceDep) -> ReminderConfigResponse:
    """Return YAML-configured notification hour and calendar duration defaults."""
    hour, duration = service.reminder_config()
    return ReminderConfigResponse(
        default_notification_hour=hour,
        default_calendar_duration_minutes=duration,
    )


@router.post("/bills/{bill_id}/snooze", response_model=RecurringBillResponse)
def snooze_recurring_bill(
    bill_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
    payload: BillSnoozeInput,
    service: ReminderServiceDep,
) -> RecurringBillView:
    """Snooze a bill reminder until a chosen date while keeping it unpaid."""
    return service.snooze_bill(bill_id, payload.snooze_until.isoformat())


@router.delete("/bills/{bill_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recurring_bill(
    bill_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
    service: ReminderServiceDep,
) -> Response:
    """Delete a recurring bill."""
    service.delete_bill(bill_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
