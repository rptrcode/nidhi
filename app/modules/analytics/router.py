"""HTTP endpoints for dashboard analytics and monthly spending quotas."""

from typing import Annotated

from fastapi import APIRouter, Query

from .dependencies import AnalyticsServiceDep
from .models import AnalyticsSummary, QuotaProgress
from .schemas import AnalyticsRange, AnalyticsSummaryResponse, QuotaProgressResponse, QuotaScope, QuotaUpdate

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/summary", response_model=AnalyticsSummaryResponse)
def analytics_summary(
    service: AnalyticsServiceDep,
    range_key: Annotated[AnalyticsRange, Query(alias="range")] = "1M",
) -> AnalyticsSummary:
    """Return server-calculated totals, trend buckets, and category breakdown."""
    return service.summary(range_key)


@router.get("/quotas", response_model=list[QuotaProgressResponse])
def list_quotas(service: AnalyticsServiceDep) -> list[QuotaProgress]:
    """Return monthly spending quotas with current-month server-calculated usage."""
    return service.list_quotas()


@router.put("/quotas/{scope}", response_model=QuotaProgressResponse)
def update_quota(
    scope: QuotaScope,
    payload: QuotaUpdate,
    service: AnalyticsServiceDep,
) -> QuotaProgress:
    """Update the monthly INR limit (in paise) for a spending quota scope."""
    return service.update_quota(scope, payload.limit_paise)
