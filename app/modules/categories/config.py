"""Load and validate YAML category defaults and merchant keyword rules."""

import re
from pathlib import Path

import yaml

from app.core.config import config_file

from .models import CategoryRule

COLOR_HEX_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")
ICON_PATTERN = re.compile(r"^[a-z0-9_-]{1,32}$")


def load_category_rules(path: Path | None = None) -> list[CategoryRule]:
    """Read and validate categories.yaml from the active config directory."""
    source = path or config_file("categories.yaml")
    if not source.is_file():
        raise ValueError(f"Category config file not found: {source}")

    raw = yaml.safe_load(source.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("categories"), list):
        raise ValueError("categories.yaml must contain a top-level 'categories' list.")

    rules: list[CategoryRule] = []
    seen_names: set[str] = set()
    for index, entry in enumerate(raw["categories"]):
        if not isinstance(entry, dict):
            raise ValueError(f"Category entry #{index + 1} must be a mapping.")
        name = str(entry.get("name", "")).strip()
        if not name or len(name) > 40:
            raise ValueError(f"Category entry #{index + 1} has an invalid name.")
        key = name.casefold()
        if key in seen_names:
            raise ValueError(f"Duplicate category name in categories.yaml: {name}")
        seen_names.add(key)

        color_hex = str(entry.get("color_hex", "#6366F1")).strip()
        if not COLOR_HEX_PATTERN.match(color_hex):
            raise ValueError(f"Invalid color_hex for category '{name}': {color_hex}")

        icon = str(entry.get("icon", "tag")).strip().lower()
        if not ICON_PATTERN.match(icon):
            raise ValueError(f"Invalid icon for category '{name}': {icon}")

        raw_keywords = entry.get("keywords") or []
        if not isinstance(raw_keywords, list):
            raise ValueError(f"Keywords for category '{name}' must be a list.")
        keywords = tuple(
            cleaned
            for item in raw_keywords
            if (cleaned := str(item).strip().casefold())
        )
        rules.append(CategoryRule(name=name, color_hex=color_hex.upper(), icon=icon, keywords=keywords))
    return rules
