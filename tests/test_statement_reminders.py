"""Verify idempotent statement reminder storage and unique card matching."""

from pathlib import Path

from app.modules.reminders.repository import SQLiteReminderRepository, initialize_schema
from app.modules.reminders.service import ReminderService


def test_statement_reminder_is_saved_once_for_unique_card(tmp_path: Path) -> None:
    database = tmp_path / "reminders.db"
    initialize_schema(database)
    def match(suffix: str, bank: str) -> tuple[int | None, int]:
        assert suffix == "7131"
        assert bank == "AXIS"
        return 42, 1

    service = ReminderService(SQLiteReminderRepository(database), match)
    fields = ("AXIS", "7131", "2027-01-11", 1_842_454, 157_200, "a" * 64)
    first, account_id = service.record_statement(*fields)
    second, second_account_id = service.record_statement(*fields)

    assert first is not None and first.created is True
    assert second is not None and second.created is False
    assert first.id == second.id
    assert account_id == second_account_id == 42


def test_statement_without_unique_card_match_is_not_saved(tmp_path: Path) -> None:
    database = tmp_path / "unmatched.db"
    initialize_schema(database)
    service = ReminderService(SQLiteReminderRepository(database), lambda _suffix, _bank: (None, 2))

    reminder, account_id = service.record_statement(
        "AXIS", "9824", "2027-01-06", 388_792, 10_000, "b" * 64,
    )

    assert reminder is None
    assert account_id is None
