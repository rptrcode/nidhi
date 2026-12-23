"""Pydantic schemas for NidhiWealth FastAPI endpoints."""

from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


AccountType = Literal["bank", "credit_card", "cash", "wallet"]
TxType = Literal["expense", "income", "transfer"]
VehicleType = Literal["car", "bike", "scooter", "other"]
BillType = Literal[
    "electricity",
    "gas",
    "water",
    "broadband",
    "mobile",
    "dth",
    "insurance",
    "rent",
    "other",
]
RecurrenceType = Literal["monthly", "bimonthly", "quarterly", "yearly", "once"]
PeriodType = Literal["week", "month", "qtr", "year"]


class AccountCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    account_type: AccountType
    institution: str = ""
    last4: str = Field(default="", max_length=8)
    balance: float = 0.0
    credit_limit: float = 0.0
    billing_day: Optional[int] = Field(default=None, ge=1, le=31)
    due_day: Optional[int] = Field(default=None, ge=1, le=31)
    monthly_quota: float = 0.0
    color: str = "#7C69EF"
    notes: str = ""


class AccountUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    institution: Optional[str] = None
    last4: Optional[str] = Field(default=None, max_length=8)
    balance: Optional[float] = None
    credit_limit: Optional[float] = None
    billing_day: Optional[int] = Field(default=None, ge=1, le=31)
    due_day: Optional[int] = Field(default=None, ge=1, le=31)
    monthly_quota: Optional[float] = None
    color: Optional[str] = None
    notes: Optional[str] = None


class TransactionCreate(BaseModel):
    tx_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    tx_type: TxType
    amount: float = Field(..., gt=0)
    account_id: int
    to_account_id: Optional[int] = None
    merchant: str = Field(..., min_length=1, max_length=200)
    category: str = "Other"
    tags: list[str] = Field(default_factory=list)
    vehicle_id: Optional[int] = None
    bill_id: Optional[int] = None
    payment_mode: str = "Other"
    source: str = "manual"
    reference_id: str = ""
    notes: str = ""
    raw_sms: str = ""


class TransactionUpdate(BaseModel):
    tx_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    tx_type: Optional[TxType] = None
    amount: Optional[float] = Field(default=None, gt=0)
    account_id: Optional[int] = None
    to_account_id: Optional[int] = None
    merchant: Optional[str] = None
    category: Optional[str] = None
    tags: Optional[list[str]] = None
    vehicle_id: Optional[int] = None
    payment_mode: Optional[str] = None
    notes: Optional[str] = None


class BillCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    bill_type: BillType = "electricity"
    provider: str = ""
    consumer_number: str = ""
    amount: float = Field(default=0.0, ge=0)
    due_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    recurrence: RecurrenceType = "monthly"
    default_account_id: Optional[int] = None
    notes: str = ""


class BillUpdate(BaseModel):
    name: Optional[str] = None
    bill_type: Optional[BillType] = None
    provider: Optional[str] = None
    consumer_number: Optional[str] = None
    amount: Optional[float] = Field(default=None, ge=0)
    due_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    recurrence: Optional[RecurrenceType] = None
    default_account_id: Optional[int] = None
    status: Optional[Literal["pending", "paid"]] = None
    notes: Optional[str] = None


class BillPayRequest(BaseModel):
    account_id: int
    amount: Optional[float] = Field(default=None, gt=0)
    paid_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    notes: str = ""


class CardPayRequest(BaseModel):
    from_account_id: int
    amount: float = Field(..., gt=0)
    paid_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    notes: str = ""


class VehicleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    vehicle_type: VehicleType = "car"
    reg_number: str = ""
    fuel_type: str = "petrol"
    odometer_km: float = 0.0
    insurance_due: Optional[str] = None
    puc_due: Optional[str] = None
    service_due: Optional[str] = None
    notes: str = ""


class VehicleUpdate(BaseModel):
    name: Optional[str] = None
    vehicle_type: Optional[VehicleType] = None
    reg_number: Optional[str] = None
    fuel_type: Optional[str] = None
    odometer_km: Optional[float] = None
    insurance_due: Optional[str] = None
    puc_due: Optional[str] = None
    service_due: Optional[str] = None
    notes: Optional[str] = None


class ReminderCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=160)
    reminder_type: Literal["bill", "credit_card", "vehicle", "custom"] = "custom"
    due_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    amount: float = 0.0
    account_id: Optional[int] = None
    bill_id: Optional[int] = None
    notes: str = ""


class ReminderUpdate(BaseModel):
    title: Optional[str] = None
    due_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    amount: Optional[float] = None
    status: Optional[Literal["pending", "done", "snoozed"]] = None
    notes: Optional[str] = None


class TagCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    color: str = "#7C69EF"
    icon: str = "tag"


class QuotasUpdate(BaseModel):
    credit_card: Optional[float] = Field(default=None, ge=0)
    bank: Optional[float] = Field(default=None, ge=0)
    cash: Optional[float] = Field(default=None, ge=0)
    wallet: Optional[float] = Field(default=None, ge=0)


class SettingsUpdate(BaseModel):
    user_name: Optional[str] = None
    quota_credit_card: Optional[float] = Field(default=None, ge=0)
    quota_bank: Optional[float] = Field(default=None, ge=0)
    quota_cash: Optional[float] = Field(default=None, ge=0)
    quota_wallet: Optional[float] = Field(default=None, ge=0)


class SMSParseRequest(BaseModel):
    text: str = Field(..., min_length=1)
    sender: str = ""
    received_at: Optional[str] = None


class SMSCommitItem(BaseModel):
    tx_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    tx_type: TxType
    amount: float = Field(..., gt=0)
    account_id: int
    to_account_id: Optional[int] = None
    merchant: str = Field(..., min_length=1)
    category: str = "Other"
    tags: list[str] = Field(default_factory=list)
    vehicle_id: Optional[int] = None
    payment_mode: str = "UPI"
    reference_id: str = ""
    notes: str = ""
    raw_sms: str = ""


class SMSCommitRequest(BaseModel):
    items: list[SMSCommitItem]


class ImportCommitItem(BaseModel):
    tx_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    tx_type: TxType
    amount: float = Field(..., gt=0)
    merchant: str
    category: str = "Other"
    tags: list[str] = Field(default_factory=list)
    payment_mode: str = "Bank"
    reference_id: str = ""
    notes: str = ""


class ImportCommitRequest(BaseModel):
    account_id: int
    source: Literal["csv", "excel"] = "csv"
    items: list[ImportCommitItem]
    skip_duplicates: bool = True


class RestoreBackupRequest(BaseModel):
    data: dict[str, Any]
    replace: bool = True
