"""HTTP request and response contracts for categories."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

CategoryName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
ColorHex = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^#[0-9A-Fa-f]{6}$")]
CategoryIcon = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[a-z0-9_-]{1,32}$")]


class CategoryCreate(BaseModel):
    """Create a custom transaction category."""

    model_config = ConfigDict(extra="forbid")

    name: CategoryName
    color_hex: ColorHex = "#6366F1"
    icon: CategoryIcon = "tag"


class CategoryResponse(BaseModel):
    """Represent one saved category."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    color_hex: str
    icon: str
    is_default: bool
    created_at: str


class CategorySuggestInput(BaseModel):
    """Ask the server to suggest a category for a transaction description."""

    model_config = ConfigDict(extra="forbid")

    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
    transaction_type: Literal["expense", "income"] = "expense"


class CategorySuggestResponse(BaseModel):
    """Server-selected category suggestion, or null fields when uncertain."""

    model_config = ConfigDict(from_attributes=True)

    category_id: int | None = None
    category_name: str | None = None
    category_color: str | None = None
