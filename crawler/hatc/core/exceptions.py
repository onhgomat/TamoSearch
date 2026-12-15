
class HATCError(Exception):
    """Base exception for the HATC crawler."""


class InvalidCandidateError(HATCError):
    """Raised when a URL candidate is invalid."""


class FrontierError(HATCError):
    """Raised when a frontier operation fails."""


class SchedulerError(HATCError):
    """Raised when scheduling fails."""
