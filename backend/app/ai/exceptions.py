"""Exceptions raised by the centralized AI module.

Feature modules should depend on these exceptions rather than on provider
specific error types so that the underlying provider can be swapped without
changing callers.
"""

from __future__ import annotations


class AIError(Exception):
    """Base class for every error raised by the AI module."""


class AIConfigurationError(AIError):
    """Raised when AI settings (for example an API key) are missing or invalid."""


class AIRequestError(AIError):
    """Raised when the AI provider request fails."""


class AITimeoutError(AIRequestError):
    """Raised when the AI provider does not respond before the timeout."""


class AIResponseError(AIError):
    """Raised when the provider returns an empty or malformed response."""


class AIStructuredOutputError(AIResponseError):
    """Raised when a structured response is not valid JSON or fails validation."""


__all__ = [
    "AIConfigurationError",
    "AIError",
    "AIRequestError",
    "AIResponseError",
    "AIStructuredOutputError",
    "AITimeoutError",
]
