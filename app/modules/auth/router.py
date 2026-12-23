"""Owner session HTTP endpoints."""

from fastapi import APIRouter, Depends, Response

from .dependencies import AuthDep, BearerDep, require_owner
from .schemas import SessionResponse, SignIn
from .service import SESSION_SECONDS

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/sign-in")
def sign_in(payload: SignIn, auth: AuthDep, response: Response) -> SessionResponse:
    """Start an owner session."""
    response.headers["Cache-Control"] = "no-store"
    return SessionResponse(
        access_token=auth.sign_in(payload.password.get_secret_value()), expires_in=SESSION_SECONDS
    )


@router.post("/sign-out", status_code=204, dependencies=[Depends(require_owner)])
def sign_out(auth: AuthDep, token: BearerDep) -> None:
    """End the current owner session."""
    auth.sign_out(token)
