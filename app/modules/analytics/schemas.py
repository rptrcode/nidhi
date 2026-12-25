"""HTTP request and response contracts for dashboard analytics and quotas."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

AnalyticsRange = Literal["1W", "1M", "3M", "6M"]
QuotaScope = Literal["overall", "bank", "credit_card"]


class TrendPointResponse(BaseModel):
    """One bucketed point in the spending/income trend series."""

    model_config = ConfigDict(from_attributes=True)

    label: str
    start_date: str
    end_date: str
    income_paise: int
    spending_paise: int


class CategoryBreakdownResponse(BaseModel):
    """Spending total for one category in the selected timeframe."""

    model_config = ConfigDict(from_attributes=True)

    category_id: int | None
    category_name: str
    category_color: str
    amount_paise: int
    transaction_count: int
    share_pct: int


class AnalyticsSummaryResponse(BaseModel):
    """Server-calculated summary, trend points, and category breakdown."""

    model_config = ConfigDict(from_attributes=True)

    range_key: AnalyticsRange
    start_date: str
    end_date: str
    income_paise: int
    spending_paise: int
    net_paise: int
    trend: list[TrendPointResponse]
    categories: list[CategoryBreakdownResponse]


class QuotaProgressResponse(BaseModel):
    """Monthly quota target and server-calculated current-month usage."""

    model_config = ConfigDict(from_attributes=True)

    scope: QuotaScope
    label: str
    limit_paise: int
    spent_paise: int
    percent_used: int
    status: Literal["unset", "ok", "warn", "exceeded"]
    warn_pct: int
    alert_pct: int


class QuotaUpdate(BaseModel):
    """Update the monthly INR limit (in paise) for one quota scope; 0 disables it."""

    model_config = ConfigDict(extra="forbid")

    limit_paise: Annotated[int, Field(strict=True, ge=0, le=2**63 - 1)]
