"""Authentication dependencies and host configuration."""

from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request

from app.core.exceptions import AuthenticationError

from .repository import SQLiteAuthRepository
from .service import AuthService


def configure_auth(finance_path: Path) -> AuthService:
    """Open the sibling authentication database for this instance."""
    repository = SQLiteAuthRepository(finance_path.with_suffix(finance_path.suffix + ".auth.db"))
    repository.initialize()
    return AuthService(repository)


def get_auth(request: Request) -> AuthService:
    """Return the app's configured auth service."""
    return request.app.state.auth


def bearer_token(request: Request) -> str:
    """Read a bearer token exclusively from the Authorization header."""
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise AuthenticationError("Valid owner session required")
    return token


AuthDep = Annotated[AuthService, Depends(get_auth)]
BearerDep = Annotated[str, Depends(bearer_token)]


def require_owner(auth: AuthDep, token: BearerDep) -> None:
    """Protect routes that operate on owner records."""
    auth.authorize(token)
