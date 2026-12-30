"""Hardware addresses inside Loxone ids, kept out of everything that is shared.

The last block of a Loxone uuid is ``ffff`` plus twelve hex digits, and on many
uuids those digits are the MAC address of the Miniserver the project was
created on, which is also its serial. A copied project therefore carries the
address of another box, and nothing in the uuid says which kind it is, so every
such block is treated as an address. The hub's own ids start with the serial
instead (``storage-layout.md`` §5).
"""

import re
from typing import Final

#: The hardware block of a Loxone uuid, or an address that stands on its own, with or without colons.
HARDWARE_ID: Final = r"(?:(?<=-ffff)|(?<![0-9a-z]))(?:[0-9a-f]{12}|[0-9a-f]{2}(?::[0-9a-f]{2}){5})(?![0-9a-z])"

_HARDWARE_ID: Final = re.compile(HARDWARE_ID, re.IGNORECASE)


def mask_hardware_ids(value: str) -> str:
    """Return *value* with every hardware address in it replaced by an ellipsis."""
    return _HARDWARE_ID.sub("…", value)
