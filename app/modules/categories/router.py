"""HTTP endpoints for transaction categories."""

from typing import Annotated

from fastapi import APIRouter, Path, Response, status

from .dependencies import CategoryServiceDep
from .models import Category, CategorySuggestion
from .schemas import CategoryCreate, CategoryResponse, CategorySuggestInput, CategorySuggestResponse

router = APIRouter(prefix="/api/categories", tags=["categories"])


@router.get("", response_model=list[CategoryResponse])
def list_categories(service: CategoryServiceDep) -> list[Category]:
    """List all default and custom categories."""
    return service.list_categories()


@router.post("", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(payload: CategoryCreate, service: CategoryServiceDep) -> Category:
    """Create a custom category."""
    return service.create(payload.name, payload.color_hex, payload.icon)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    category_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
    service: CategoryServiceDep,
) -> Response:
    """Delete a custom category and unlink any tagged transactions."""
    service.delete(category_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/suggest", response_model=CategorySuggestResponse)
def suggest_category(
    payload: CategorySuggestInput,
    service: CategoryServiceDep,
) -> CategorySuggestion:
    """Suggest a category from YAML merchant keyword rules."""
    return service.suggest(payload.description, payload.transaction_type)
