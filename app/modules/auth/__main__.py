"""Provision or reset the owner password from the host terminal."""

from getpass import getpass

from app.core.database import database_path
from app.core.exceptions import AuthenticationError

from .dependencies import configure_auth


def main() -> None:
    """Set the owner password without passing it in command arguments."""
    password = getpass("Owner password: ")
    if password != getpass("Confirm password: "):
        raise SystemExit("Passwords differ.")
    try:
        configure_auth(database_path()).provision(password)
    except AuthenticationError as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
