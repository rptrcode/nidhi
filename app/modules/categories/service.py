"""Category management and YAML-driven merchant keyword suggestion."""

from pathlib import Path

from .config import load_category_rules
from .interfaces import CategoryRepository
from .models import Category, CategorySuggestion
from .repository import SQLiteCategoryRepository


def match_rule_name(description: str, transaction_type: str = "expense") -> str | None:
    """Return the first matching YAML category name, or None when uncertain."""
    cleaned = " ".join(description.split()).casefold()
    if not cleaned:
        return None
    rules = load_category_rules()
    for rule in rules:
        if any(keyword in cleaned for keyword in rule.keywords):
            return rule.name
    if transaction_type == "income":
        return None
    return None


def suggest_category(path: Path, description: str, transaction_type: str = "expense") -> CategorySuggestion:
    """Suggest a saved category from YAML keyword rules, or return an empty suggestion."""
    matched_name = match_rule_name(description, transaction_type)
    if matched_name is None:
        return CategorySuggestion(None, None, None)
    found = SQLiteCategoryRepository(path).find_by_name(matched_name)
    if found is None:
        return CategorySuggestion(None, None, None)
    return CategorySuggestion(found.id, found.name, found.color_hex)


class CategoryService:
    """Coordinate category listing, custom creation, deletion, and suggestions."""

    def __init__(self, repository: CategoryRepository) -> None:
        self._repository = repository

    def list_categories(self) -> list[Category]:
        """Return all saved categories."""
        return self._repository.list_categories()

    def create(self, name: str, color_hex: str, icon: str) -> Category:
        """Create a custom category."""
        return self._repository.create(name, color_hex, icon)

    def delete(self, category_id: int) -> None:
        """Delete a custom category."""
        self._repository.delete(category_id)

    def suggest(self, description: str, transaction_type: str = "expense") -> CategorySuggestion:
        """Suggest a category for a transaction or SMS description."""
        matched_name = match_rule_name(description, transaction_type)
        if matched_name is None:
            return CategorySuggestion(None, None, None)
        found = self._repository.find_by_name(matched_name)
        if found is None:
            return CategorySuggestion(None, None, None)
        return CategorySuggestion(found.id, found.name, found.color_hex)
