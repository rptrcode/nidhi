"""FastAPI dependency wiring for analytics and monthly quotas."""

from typing import Annotated

from fastapi import Depends, Request

from app.modules.accounts import list_accounts
from app.modules.transactions import list_expenses, list_incomes

from .repository import SQLiteQuotaRepository
from .service import AnalyticsService


def get_analytics_service(request: Request) -> AnalyticsService:
    """Bind analytics calculations to the application SQLite database via public contracts."""
    database_path = request.app.state.database_path
    return AnalyticsService(
        SQLiteQuotaRepository(database_path),
        lambda: list_accounts(database_path),
        lambda: list_expenses(database_path),
        lambda: list_incomes(database_path),
    )


AnalyticsServiceDep = Annotated[AnalyticsService, Depends(get_analytics_service)]
