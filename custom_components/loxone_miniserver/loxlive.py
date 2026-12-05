"""The LoxLIVE discovery seam of the user step (WP-B.4, wired at audit M9).

The user form is prefilled from a LoxLIVE broadcast answer when one arrives
(R4 §2.2: a ``0x00`` to UDP 255.255.255.255:7070, the answer on 7071; whether
current firmware still answers is the library's ``LC-A.15-1``, carried from
``F#20``). The broadcast, the socket thread and the reply parse are protocol
code and live in the library: ``aioloxone.discovery.discover`` (WP-A.15, on
the pin since 0.1.0).

**Seam.** The flow calls :func:`async_discover` through this module and
nothing else, so tests replace that one function and nothing of Home
Assistant; the body below is the library call and nothing more. The socket
work runs in a worker thread inside the library, so the flow's event loop
never blocks on the receive. Nothing here logs an address: every member of
the answer is personal data.
"""

from __future__ import annotations

from typing import Final

from aioloxone.discovery import DiscoveredMiniserver, discover

#: How long the user step waits for a LoxLIVE answer before it shows the form.
DISCOVERY_TIMEOUT: Final = 2.0

__all__ = ["DISCOVERY_TIMEOUT", "DiscoveredMiniserver", "async_discover"]


async def async_discover(timeout: float) -> DiscoveredMiniserver | None:  # noqa: ASYNC109 - the library's discover(timeout) signature
    """Return the first Miniserver that answers a LoxLIVE broadcast, or ``None``.

    The timeout parameter is the library's own signature; the blocking socket
    work runs in a worker thread inside it (library ``discovery.md``).
    """
    return await discover(timeout)
