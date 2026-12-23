"""Single-owner sign-in and server-revocable sessions."""

import hashlib
import secrets
import time

from app.core.exceptions import AuthenticationError, SignInThrottledError

from .interfaces import AuthRepository
from .models import Owner

SESSION_SECONDS = 8 * 60 * 60


def password_verifier(password: str, salt: bytes) -> bytes:
    """Derive a verifier using the standard-library scrypt implementation."""
    return hashlib.scrypt(
        password.encode(), salt=salt, n=2**17, r=8, p=1, maxmem=256 * 1024**2
    )


def token_digest(token: str) -> bytes:
    """Store only a digest of the random bearer token."""
    return hashlib.sha256(token.encode()).digest()


class AuthService:
    """Provision the owner and enforce login and session rules."""

    def __init__(self, repository: AuthRepository) -> None:
        self.repository = repository

    def provision(self, password: str) -> None:
        """Set the owner's password and invalidate outstanding sessions."""
        if not 15 <= len(password) <= 128:
            raise AuthenticationError("Use a password of 15–128 characters")
        salt = secrets.token_bytes(16)
        self.repository.replace_owner(Owner(salt, password_verifier(password, salt)))

    def sign_in(self, password: str) -> str:
        """Verify the owner and return a new expiring bearer token."""
        now = int(time.time())
        if not self.repository.reserve_attempt(now):
            raise SignInThrottledError("Too many sign-in attempts. Try again in a minute.")
        owner = self.repository.owner()
        if owner is None or len(password) > 128 or not secrets.compare_digest(
            password_verifier(password, owner.salt), owner.verifier
        ):
            raise AuthenticationError("Invalid credentials")
        token = secrets.token_urlsafe(32)
        if not self.repository.issue(owner, token_digest(token), now + SESSION_SECONDS, now):
            raise AuthenticationError("Invalid credentials")
        return token

    def authorize(self, token: str) -> None:
        """Require a current session."""
        if len(token) != 43 or not self.repository.active(token_digest(token), int(time.time())):
            raise AuthenticationError("Valid owner session required")

    def sign_out(self, token: str) -> None:
        """Revoke the current bearer session."""
        self.repository.revoke(token_digest(token))
