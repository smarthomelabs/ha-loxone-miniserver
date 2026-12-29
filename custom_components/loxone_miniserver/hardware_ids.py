"""Hardware addresses inside Loxone ids, kept out of everything that is shared.

The last block of a Loxone uuid is ``ffff`` plus twelve hex digits, and on many
uuids those digits are the MAC address of the Miniserver the project was
created on, which is also its serial. A copied project therefore carries the
address of another box, and nothing in the uuid says which kind it is, so every
such block is treated as an address. The hub's own ids start with the serial
instead (``storage-layout.md`` §5).
"""

import hashlib
import re
from typing import Final

#: The hardware block of a Loxone uuid; what comes before it names the object.
UUID_HARDWARE_BLOCK: Final = r"(?<=-ffff)[0-9a-f]{12}(?![0-9a-f])"

_HARDWARE_ID: Final = re.compile(rf"{UUID_HARDWARE_BLOCK}|^[0-9a-f]{{12}}(?=-)", re.IGNORECASE)


def mask_hardware_ids(value: str) -> str:
    """Return *value* with every hardware address in it replaced by an ellipsis."""
    return _HARDWARE_ID.sub("…", value)


def opaque_id(value: str) -> str:
    """Return a short stable digest of *value* that does not depend on a hardware address in it.

    The address is masked **before** hashing: the rest of a uuid is not secret,
    so a digest over the whole of it could be searched for the few unknown
    digits of a serial.
    """
    return hashlib.sha256(mask_hardware_ids(value).encode()).hexdigest()[:16]
