"""Persistence protocol for transaction categories."""

from typing import Protocol

from .models import Category


class CategoryRepository(Protocol):
    """Read and mutate saved categories."""

    def list_categories(self) -> list[Category]: ...

    def create(self, name: str, color_hex: str, icon: str) -> Category: ...

    def delete(self, category_id: int) -> None: ...

    def find_by_name(self, name: str) -> Category | None: ...
