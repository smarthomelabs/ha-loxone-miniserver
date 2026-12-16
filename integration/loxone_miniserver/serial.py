"""Compare Miniserver serials across different spellings."""

from __future__ import annotations


def normalise_serial(value: str) -> str:
    """Return *value* in the comparison form: lowercase, colons removed."""
    return value.replace(":", "").lower()


def same_serial(left: str | None, right: str | None) -> bool:
    """Return whether two serial spellings name the same Miniserver (an absent one matches nothing)."""
    if not left or not right:
        return False
    return normalise_serial(left) == normalise_serial(right)
