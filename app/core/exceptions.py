"""Shared domain exceptions that services can raise independently of HTTP."""


class NotFoundError(Exception):
    """A requested record does not exist."""


class ConflictError(Exception):
    """The operation conflicts with existing record state."""


class BackupError(Exception):
    """A local finance snapshot could not be created or restored."""


class AuthenticationError(Exception):
    """The provided credentials or session are invalid."""


class SignInThrottledError(Exception):
    """The owner sign-in limit has been reached."""
