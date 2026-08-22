"""Application-wide exception hierarchy — keep third-party exceptions from leaking into business logic."""


class UserbotError(Exception):
    """Base class for all application-raised errors."""


class AuthenticationError(UserbotError):
    """Raised for login / credential / token failures."""


class SessionNotFoundError(UserbotError):
    """Raised when a Telegram session cannot be located."""


class FloodWaitLocalError(UserbotError):
    """Raised when the internal rate limiter (not Telegram itself) blocks an action."""

    def __init__(self, retry_after_seconds: float):
        self.retry_after_seconds = retry_after_seconds
        super().__init__(f"Rate limited — retry after {retry_after_seconds:.1f}s")


class InsufficientDiamondsError(UserbotError):
    """Raised when a wallet doesn't have enough balance for an operation."""


class PaymentVerificationError(UserbotError):
    """Raised when a payment provider callback fails verification."""


class PluginError(UserbotError):
    """Raised for plugin load/enable/disable failures."""


class PermissionDeniedError(UserbotError):
    """Raised when a user attempts an action outside their permission set."""
