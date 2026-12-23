"""Owner credentials stored outside the finance database."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Owner:
    """Salted password verifier and its provisioning generation."""

    salt: bytes
    verifier: bytes
