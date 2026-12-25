"""Load and validate YAML monthly spending quota defaults."""

from pathlib import Path

import yaml

from app.core.config import config_file

from .models import QuotaRule

VALID_SCOPES = frozenset({"overall", "bank", "credit_card"})


def load_quota_rules(path: Path | None = None) -> list[QuotaRule]:
    """Read and validate quotas.yaml from the active config directory."""
    source = path or config_file("quotas.yaml")
    if not source.is_file():
        raise ValueError(f"Quota config file not found: {source}")

    raw = yaml.safe_load(source.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("quotas"), list):
        raise ValueError("quotas.yaml must contain a top-level 'quotas' list.")

    rules: list[QuotaRule] = []
    seen_scopes: set[str] = set()
    for index, entry in enumerate(raw["quotas"]):
        if not isinstance(entry, dict):
            raise ValueError(f"Quota entry #{index + 1} must be a mapping.")
        scope = str(entry.get("scope", "")).strip().lower()
        if scope not in VALID_SCOPES:
            raise ValueError(f"Invalid quota scope '{scope}' in quotas.yaml.")
        if scope in seen_scopes:
            raise ValueError(f"Duplicate quota scope '{scope}' in quotas.yaml.")
        seen_scopes.add(scope)

        label = str(entry.get("label", scope.replace("_", " ").title())).strip()
        if not label or len(label) > 40:
            raise ValueError(f"Invalid quota label for scope '{scope}'.")

        limit_paise = entry.get("limit_paise", 0)
        if not isinstance(limit_paise, int) or isinstance(limit_paise, bool) or limit_paise < 0:
            raise ValueError(f"Invalid limit_paise for quota '{scope}'.")

        warn_pct = entry.get("warn_pct", 80)
        alert_pct = entry.get("alert_pct", 100)
        if (
            not isinstance(warn_pct, int)
            or isinstance(warn_pct, bool)
            or not isinstance(alert_pct, int)
            or isinstance(alert_pct, bool)
            or not (1 <= warn_pct <= alert_pct <= 200)
        ):
            raise ValueError(f"Invalid warn_pct/alert_pct for quota '{scope}'.")

        rules.append(
            QuotaRule(
                scope=scope,
                label=label,
                limit_paise=limit_paise,
                warn_pct=warn_pct,
                alert_pct=alert_pct,
            )
        )
    return rules
