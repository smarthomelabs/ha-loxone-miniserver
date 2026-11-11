"""Registry rows for the energy blocks, on the ``sensor`` platform (WP-B.5 stub; WP-B.12 fills it).

The blocks: ``Meter``, ``EnergyManager``, ``EnergyManager2``, ``PowerUnit``, ``Wallbox``.

Not a platform module: ``sensor.py`` imports ``SCHEMAS``
from here, so WP-B.12 never edits another package's platform file (prompts README §2).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .registry import ControlSchema

SCHEMAS: tuple[ControlSchema, ...] = ()
