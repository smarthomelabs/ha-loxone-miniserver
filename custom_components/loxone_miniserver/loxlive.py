"""The LoxLIVE discovery seam of the user step (WP-B.4).

The user form is prefilled from a LoxLIVE broadcast answer when one arrives
(R4 §2.2: a ``0x00`` to UDP 255.255.255.255:7070, the answer on 7071; whether
current firmware still answers is the library's ``LC-A.15-1``, carried from
``F#20``). The broadcast and the reply parse are protocol code and belong to
the library: ``aioloxone.discovery`` (WP-A.15) documents
``async discover(timeout) -> DiscoveredMiniserver | None`` with ``ip``,
``port`` and ``mac``, and one reply parser, ``parse_discovery_response``.

**Seam.** The flow calls :func:`async_discover` through this module and
nothing else, so tests replace that one function and nothing of Home
Assistant. While the library pinned here has no ``aioloxone.discovery`` the
default answers "nothing found", and the form simply opens empty. Once
WP-A.15 is on the pinned ``main``, the follow-up is one line in the body
below: ``return await aioloxone.discovery.discover(timeout)`` — with the
name A.15 actually exports (its prompt says ``discover``, WP-B.4's prompt
``async_discover``; check ``aioloxone.discovery.__all__`` at the pin).
"""

from __future__ import annotations

from typing import Final, Protocol

#: How long the user step waits for a LoxLIVE answer before it shows the form.
DISCOVERY_TIMEOUT: Final = 2.0


class DiscoveredMiniserver(Protocol):
    """What a LoxLIVE answer carries (the shape of WP-A.15's ``DiscoveredMiniserver``).

    Every member is personal data (an address and the MAC): never logged.
    """

    @property
    def ip(self) -> str:
        """The address the Miniserver answered from."""

    @property
    def port(self) -> int:
        """The HTTP port it reports."""

    @property
    def mac(self) -> str:
        """Its MAC, which is its serial in another spelling (R4 §2.2)."""


async def async_discover(timeout: float) -> DiscoveredMiniserver | None:  # noqa: ARG001, ASYNC109 - the library's signature
    """Return the first Miniserver that answers a LoxLIVE broadcast, or ``None``.

    Today: always ``None`` (the pinned library has no ``aioloxone.discovery``
    yet; module docstring).
    """
    return None
