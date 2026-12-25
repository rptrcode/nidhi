"""Server-owned dashboard analytics, trend bucketing, and monthly quota calculations."""

from collections.abc import Callable
from datetime import date, timedelta

from app.modules.accounts import Account
from app.modules.transactions import Expense, Income

from .interfaces import QuotaRepository
from .models import AnalyticsSummary, CategoryBreakdown, QuotaProgress, SpendingQuota, TrendPoint

UNCATEGORIZED_COLOR = "#94A3B8"


def _parse_iso_date(recorded_at: str) -> date | None:
    if len(recorded_at) < 10:
        return None
    try:
        return date.fromisoformat(recorded_at[:10])
    except ValueError:
        return None


def _build_buckets(range_key: str, today: date) -> list[tuple[str, date, date]]:
    if range_key == "1W":
        start = today - timedelta(days=6)
        return [
            ((start + timedelta(days=i)).strftime("%a"), start + timedelta(days=i), start + timedelta(days=i))
            for i in range(7)
        ]
    if range_key == "1M":
        start = today - timedelta(days=29)
        buckets: list[tuple[str, date, date]] = []
        cursor = start
        while cursor <= today:
            end = min(cursor + timedelta(days=2), today)
            buckets.append((end.strftime("%d %b"), cursor, end))
            cursor = end + timedelta(days=1)
        return buckets
    if range_key == "3M":
        start = today - timedelta(days=89)
        buckets = []
        cursor = start
        while cursor <= today:
            end = min(cursor + timedelta(days=6), today)
            buckets.append((end.strftime("%d %b"), cursor, end))
            cursor = end + timedelta(days=1)
        return buckets
    # 6M: 6 buckets of ~30 days ending today
    start = today - timedelta(days=179)
    buckets = []
    cursor = start
    while cursor <= today:
        end = min(cursor + timedelta(days=29), today)
        buckets.append((end.strftime("%b"), cursor, end))
        cursor = end + timedelta(days=1)
    return buckets


class AnalyticsService:
    """Compute dashboard summaries, trends, category totals, and quota usage."""

    def __init__(
        self,
        quota_repository: QuotaRepository,
        read_accounts: Callable[[], list[Account]],
        read_expenses: Callable[[], list[Expense]],
        read_incomes: Callable[[], list[Income]],
        today_provider: Callable[[], date] = date.today,
    ) -> None:
        self._quotas = quota_repository
        self._read_accounts = read_accounts
        self._read_expenses = read_expenses
        self._read_incomes = read_incomes
        self._today = today_provider

    def summary(self, range_key: str = "1M") -> AnalyticsSummary:
        """Return server-calculated totals, trend buckets, and category breakdown."""
        today = self._today()
        buckets = _build_buckets(range_key, today)
        start_date = buckets[0][1]
        end_date = buckets[-1][2]

        expenses = self._read_expenses()
        incomes = self._read_incomes()

        bucket_income = [0] * len(buckets)
        bucket_spending = [0] * len(buckets)
        category_totals: dict[tuple[int | None, str, str], list[int]] = {}
        total_income = 0
        total_spending = 0

        for inc in incomes:
            tx_date = _parse_iso_date(inc.recorded_at)
            if tx_date is None or tx_date < start_date or tx_date > end_date:
                continue
            total_income += inc.amount_paise
            for idx, (_label, b_start, b_end) in enumerate(buckets):
                if b_start <= tx_date <= b_end:
                    bucket_income[idx] += inc.amount_paise
                    break

        for exp in expenses:
            tx_date = _parse_iso_date(exp.recorded_at)
            if tx_date is None or tx_date < start_date or tx_date > end_date:
                continue
            total_spending += exp.amount_paise
            for idx, (_label, b_start, b_end) in enumerate(buckets):
                if b_start <= tx_date <= b_end:
                    bucket_spending[idx] += exp.amount_paise
                    break
            cat_key = (
                exp.category_id,
                exp.category_name or "Uncategorized",
                exp.category_color or UNCATEGORIZED_COLOR,
            )
            entry = category_totals.setdefault(cat_key, [0, 0])
            entry[0] += exp.amount_paise
            entry[1] += 1

        trend = tuple(
            TrendPoint(
                label=label,
                start_date=b_start.isoformat(),
                end_date=b_end.isoformat(),
                income_paise=bucket_income[idx],
                spending_paise=bucket_spending[idx],
            )
            for idx, (label, b_start, b_end) in enumerate(buckets)
        )

        categories = tuple(
            CategoryBreakdown(
                category_id=cat_id,
                category_name=cat_name,
                category_color=cat_color,
                amount_paise=amount,
                transaction_count=count,
                share_pct=round((amount * 100) / total_spending) if total_spending > 0 else 0,
            )
            for (cat_id, cat_name, cat_color), (amount, count) in sorted(
                category_totals.items(), key=lambda item: (-item[1][0], item[0][1].casefold())
            )
        )

        return AnalyticsSummary(
            range_key=range_key,
            start_date=start_date.isoformat(),
            end_date=end_date.isoformat(),
            income_paise=total_income,
            spending_paise=total_spending,
            net_paise=total_income - total_spending,
            trend=trend,
            categories=categories,
        )

    def list_quotas(self) -> list[QuotaProgress]:
        """Return monthly spending quotas with current-month server-calculated usage."""
        today = self._today()
        month_start = today.replace(day=1)
        account_types = {acc.id: acc.account_type for acc in self._read_accounts()}
        spent_by_scope = {"overall": 0, "bank": 0, "credit_card": 0}

        for exp in self._read_expenses():
            tx_date = _parse_iso_date(exp.recorded_at)
            if tx_date is None or tx_date < month_start or tx_date > today:
                continue
            spent_by_scope["overall"] += exp.amount_paise
            acc_type = account_types.get(exp.account_id)
            if acc_type in spent_by_scope:
                spent_by_scope[acc_type] += exp.amount_paise

        return [self._to_progress(q, spent_by_scope.get(q.scope, 0)) for q in self._quotas.list_quotas()]

    def update_quota(self, scope: str, limit_paise: int) -> QuotaProgress:
        """Persist a new monthly quota limit and return updated progress."""
        self._quotas.update_limit(scope, limit_paise)
        for item in self.list_quotas():
            if item.scope == scope:
                return item
        raise RuntimeError(f"Updated quota '{scope}' missing from quota list")

    @staticmethod
    def _to_progress(quota: SpendingQuota, spent_paise: int) -> QuotaProgress:
        if quota.limit_paise <= 0:
            return QuotaProgress(
                scope=quota.scope,
                label=quota.label,
                limit_paise=0,
                spent_paise=spent_paise,
                percent_used=0,
                status="unset",
                warn_pct=quota.warn_pct,
                alert_pct=quota.alert_pct,
            )
        pct = round((spent_paise * 100) / quota.limit_paise)
        if pct >= quota.alert_pct:
            status = "exceeded"
        elif pct >= quota.warn_pct:
            status = "warn"
        else:
            status = "ok"
        return QuotaProgress(
            scope=quota.scope,
            label=quota.label,
            limit_paise=quota.limit_paise,
            spent_paise=spent_paise,
            percent_used=pct,
            status=status,
            warn_pct=quota.warn_pct,
            alert_pct=quota.alert_pct,
        )
