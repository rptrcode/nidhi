"""Domain records for dashboard analytics and monthly spending quotas."""

from dataclasses import dataclass


@dataclass(frozen=True)
class QuotaRule:
    """One YAML-configured default monthly spending quota."""

    scope: str
    label: str
    limit_paise: int
    warn_pct: int
    alert_pct: int


@dataclass(frozen=True)
class SpendingQuota:
    """One persisted monthly spending quota row."""

    scope: str
    label: str
    limit_paise: int
    warn_pct: int
    alert_pct: int
    updated_at: str


@dataclass(frozen=True)
class QuotaProgress:
    """Monthly quota with server-calculated current-month usage."""

    scope: str
    label: str
    limit_paise: int
    spent_paise: int
    percent_used: int
    status: str  # "unset", "ok", "warn", "exceeded"
    warn_pct: int
    alert_pct: int


@dataclass(frozen=True)
class TrendPoint:
    """One bucketed point in the spending/income trend series."""

    label: str
    start_date: str
    end_date: str
    income_paise: int
    spending_paise: int


@dataclass(frozen=True)
class CategoryBreakdown:
    """Aggregated spending for one category in the active timeframe."""

    category_id: int | None
    category_name: str
    category_color: str
    amount_paise: int
    transaction_count: int
    share_pct: int


@dataclass(frozen=True)
class AnalyticsSummary:
    """Server-calculated dashboard summary for a timeframe."""

    range_key: str
    start_date: str
    end_date: str
    income_paise: int
    spending_paise: int
    net_paise: int
    trend: tuple[TrendPoint, ...]
    categories: tuple[CategoryBreakdown, ...]
