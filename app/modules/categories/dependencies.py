"""FastAPI dependency wiring for category operations."""

from typing import Annotated

from fastapi import Depends, Request

from .repository import SQLiteCategoryRepository
from .service import CategoryService


def get_category_service(request: Request) -> CategoryService:
    """Bind category persistence and deletion hooks to the active SQLite database."""
    hooks = getattr(request.app.state, "category_delete_hooks", ())
    return CategoryService(SQLiteCategoryRepository(request.app.state.database_path, hooks))


CategoryServiceDep = Annotated[CategoryService, Depends(get_category_service)]
