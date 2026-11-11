"""Registry rows for the unsupported-control sensors (WP-B.5 stub; WP-B.26 fills it).

On the ``sensor`` platform.

Not a platform module: ``sensor.py`` imports ``SCHEMAS``
from here, so WP-B.26 never edits another package's platform file (prompts README §2).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .registry import ControlSchema

SCHEMAS: tuple[ControlSchema, ...] = ()
