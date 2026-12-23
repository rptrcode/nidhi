"""Owner sign-in HTTP contracts."""

from typing import Literal

from pydantic import BaseModel, SecretStr


class SignIn(BaseModel):
    """Owner credentials."""

    password: SecretStr


class SessionResponse(BaseModel):
    """Bearer token and remaining session lifetime."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
