"""Custom error definitions."""
from __future__ import annotations


class SynapseError(Exception):
    """Base exception for domain-specific errors."""


class NotFoundError(SynapseError):
    """Raised when an entity is not found."""


class ValidationError(SynapseError):
    """Raised when validation fails."""


class DependencyUnavailableError(SynapseError):
    """Raised when an external dependency such as LLM or Redis is unavailable."""
