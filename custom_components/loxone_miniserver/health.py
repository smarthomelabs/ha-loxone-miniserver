"""Registry rows for the Miniserver health diagnostics (WP-B.5 stub; WP-B.29 fills it).

On the ``sensor`` and ``binary_sensor`` platforms.

Not a platform module: ``sensor.py`` and ``binary_sensor.py`` import ``SCHEMAS``
from here, so WP-B.29 never edits another package's platform file (prompts README §2).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .registry import ControlSchema

SCHEMAS: tuple[ControlSchema, ...] = ()
