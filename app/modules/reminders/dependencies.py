"""FastAPI dependency wiring for reminders and recurring bills."""

from typing import Annotated

from fastapi import Depends, Request

from app.modules.accounts import sms_match_status
from app.modules.categories import category_exists, category_map
from app.modules.transactions import record_expense

from .repository import SQLiteReminderRepository
from .service import ReminderService


def get_reminder_service(request: Request) -> ReminderService:
    """Bind reminder storage and cross-module actions to public module contracts."""
    path = request.app.state.database_path
    return ReminderService(
        SQLiteReminderRepository(path),
        lambda suffix, bank: sms_match_status(path, suffix, bank, "credit_card"),
        read_categories=lambda: category_map(path),
        category_exists=lambda cid: category_exists(path, cid),
        record_expense=lambda account_id, description, amount_paise, category_id, tags: record_expense(
            path, account_id, description, amount_paise, category_id, tags
        ).id,
    )


ReminderServiceDep = Annotated[ReminderService, Depends(get_reminder_service)]
