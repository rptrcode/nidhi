"""Records owned by the categories feature."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Category:
    """One saved transaction category."""

    id: int
    name: str
    color_hex: str
    icon: str
    is_default: bool
    created_at: str


@dataclass(frozen=True)
class CategoryInfo:
    """Public summary of a category for cross-module hydration."""

    id: int
    name: str
    color_hex: str
    icon: str


@dataclass(frozen=True)
class CategoryRule:
    """One YAML-configured default category and its keyword matching rules."""

    name: str
    color_hex: str
    icon: str
    keywords: tuple[str, ...]


@dataclass(frozen=True)
class CategorySuggestion:
    """Server-side category suggestion for a transaction or SMS description."""

    category_id: int | None
    category_name: str | None
    category_color: str | None
