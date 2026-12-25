"""Load and validate YAML reminder defaults."""

from dataclasses import dataclass
from pathlib import Path

import yaml

from app.core.config import config_file

VALID_BILL_TYPES = frozenset({"utility", "subscription", "insurance", "rent", "loan_emi", "vehicle", "other"})


@dataclass(frozen=True)
class ReminderConfig:
    """Default reminder lead days and scheduling preferences."""

    default_notification_hour: int
    default_calendar_duration_minutes: int
    lead_days_by_type: dict[str, int]

    def lead_days_for(self, bill_type: str) -> int:
        return self.lead_days_by_type.get(bill_type, 3)


def load_reminder_config(path: Path | None = None) -> ReminderConfig:
    """Read and validate reminders.yaml from the active config directory."""
    source = path or config_file("reminders.yaml")
    if not source.is_file():
        raise ValueError(f"Reminder config file not found: {source}")

    raw = yaml.safe_load(source.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("reminders.yaml must contain a YAML mapping.")

    hour = raw.get("default_notification_hour", 9)
    if not isinstance(hour, int) or isinstance(hour, bool) or not (0 <= hour <= 23):
        raise ValueError("default_notification_hour must be an integer between 0 and 23.")

    duration = raw.get("default_calendar_duration_minutes", 30)
    if not isinstance(duration, int) or isinstance(duration, bool) or not (5 <= duration <= 240):
        raise ValueError("default_calendar_duration_minutes must be an integer between 5 and 240.")

    raw_leads = raw.get("lead_days_by_type") or {}
    if not isinstance(raw_leads, dict):
        raise ValueError("lead_days_by_type must be a mapping.")

    leads: dict[str, int] = {}
    for bill_type, days in raw_leads.items():
        key = str(bill_type).strip().lower()
        if key not in VALID_BILL_TYPES:
            raise ValueError(f"Unknown bill type '{key}' in reminders.yaml.")
        if not isinstance(days, int) or isinstance(days, bool) or not (0 <= days <= 90):
            raise ValueError(f"Invalid lead days for '{key}' in reminders.yaml.")
        leads[key] = days

    return ReminderConfig(
        default_notification_hour=hour,
        default_calendar_duration_minutes=duration,
        lead_days_by_type=leads,
    )
