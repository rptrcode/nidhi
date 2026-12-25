"""Validated HTTP contracts for statement reminders and recurring bills."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

BillType = Literal["utility", "subscription", "insurance", "rent", "loan_emi", "vehicle", "other"]
BillCadence = Literal["monthly", "quarterly", "half_yearly", "yearly", "one_time"]
BillStatus = Literal["overdue", "due_soon", "upcoming", "completed"]
PositiveId = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]


class StatementReminderInput(BaseModel):
    """Parsed statement details from an SMS alert."""

    bank: Literal["AXIS", "HDFC", "SBI"]
    account_suffix: Annotated[str, Field(pattern=r"^[0-9]{4}$")]
    due_date: date
    total_amount_paise: Annotated[int, Field(strict=True, gt=0)]
    minimum_amount_paise: Annotated[int, Field(strict=True, gt=0)]
    receipt: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]

    @model_validator(mode="after")
    def validate_amounts(self) -> "StatementReminderInput":
        if self.minimum_amount_paise > self.total_amount_paise:
            raise ValueError("Minimum amount cannot exceed total amount")
        return self


class StatementReminderResponse(BaseModel):
    """Result of matching and saving a statement reminder."""

    status: Literal["created", "existing", "unmatched"]
    reminder_id: int | None = None
    matched_account_id: int | None = None


class StatementReminderRow(BaseModel):
    """A saved statement reminder shown in Reminders."""

    id: int
    bank: str
    account_suffix: str
    due_date: date
    total_amount_paise: int
    minimum_amount_paise: int


class RecurringBillCreate(BaseModel):
    """Create a recurring bill, subscription, or renewal."""

    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    bill_type: BillType = "utility"
    amount_paise: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
    cadence: BillCadence = "monthly"
    next_due_date: date
    remind_days_before: Annotated[int, Field(strict=True, ge=0, le=90)] | None = None
    account_id: PositiveId | None = None
    category_id: PositiveId | None = None
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""


class RecurringBillUpdate(RecurringBillCreate):
    """Update an existing recurring bill."""

    is_active: bool = True


class RecurringBillResponse(BaseModel):
    """One saved recurring bill with server-computed due status."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    bill_type: BillType
    amount_paise: int
    cadence: BillCadence
    next_due_date: str
    remind_days_before: int
    account_id: int | None = None
    category_id: int | None = None
    category_name: str | None = None
    category_color: str | None = None
    notes: str = ""
    is_active: bool
    last_paid_at: str | None = None
    snoozed_until: str | None = None
    created_at: str
    days_until_due: int
    status: BillStatus


class BillSnoozeInput(BaseModel):
    """Snooze a bill reminder until a chosen ISO date while keeping it unpaid."""

    model_config = ConfigDict(extra="forbid")

    snooze_until: date


class ReminderConfigResponse(BaseModel):
    """Public reminder scheduling defaults loaded from config/reminders.yaml."""

    model_config = ConfigDict(from_attributes=True)

    default_notification_hour: int
    default_calendar_duration_minutes: int


class MarkBillPaidInput(BaseModel):
    """Confirm which account paid a bill, with optional override amount."""

    model_config = ConfigDict(extra="forbid")

    account_id: PositiveId
    amount_paise: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)] | None = None


class MarkBillPaidResponse(BaseModel):
    """Return the updated bill schedule and the committed expense ID."""

    model_config = ConfigDict(from_attributes=True)

    bill: RecurringBillResponse
    expense_id: int
    paid_amount_paise: int
