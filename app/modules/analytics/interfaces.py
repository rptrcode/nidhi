"""Persistence protocol for monthly spending quotas."""

from typing import Protocol

from .models import SpendingQuota


class QuotaRepository(Protocol):
    """Read and update persisted monthly spending quotas."""

    def list_quotas(self) -> list[SpendingQuota]: ...

    def update_limit(self, scope: str, limit_paise: int) -> SpendingQuota: ...
