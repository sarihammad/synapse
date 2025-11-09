"""Utility helpers for generating IDs."""
from __future__ import annotations

import uuid


def generate_uuid() -> uuid.UUID:
    """Generate a UUID4 value."""
    return uuid.uuid4()
