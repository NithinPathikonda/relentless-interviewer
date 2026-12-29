"""Domain and application exceptions for the interview coach."""


class CoachError(Exception):
    """Base exception for all coach domain, storage, and runner errors."""

    def __init__(self, message: str) -> None:
        """Store a concise error message for CLI and service reporting."""
        super().__init__(message)
        self.message = message


class ValidationError(CoachError):
    """Raised when domain objects or user inputs violate validation rules."""

    def __init__(self, field: str, message: str) -> None:
        """Attach the offending field path to the validation message."""
        super().__init__(message)
        self.field = field

    def __str__(self) -> str:
        """Include the field path when formatted as text."""
        return f"{self.field}: {self.message}" if self.field else self.message


class NotFoundError(CoachError):
    """Raised when a requested weak spot or resource does not exist."""


class StorageError(CoachError):
    """Raised when persistence operations fail or encounter corrupted data."""


class RunnerError(CoachError):
    """Raised when the code runner cannot execute or parse a test suite."""


class AgentError(CoachError):
    """Raised when the interviewer cannot start or answer."""
