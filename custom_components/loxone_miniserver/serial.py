"""The one serial normaliser (WP-B.4; ``foundation.md`` §1.2, R4 §2.2).

A Miniserver's serial is spelled differently per source [O R4 §2.2]: the
API-key probe's ``snr`` (the entry's unique id, stored **verbatim**), the
structure file's ``msInfo.serialNr`` (the MAC without colons), and a DHCP
advertisement's MAC (lowercase, maybe colon-separated). Only a *comparison*
is normalised, and only through :func:`normalise_serial`, so the DHCP match
and the takeover comparison (WP-C.2) can never disagree on what "the same
Miniserver" means. Nothing stored is ever rewritten with it.
"""

from __future__ import annotations


def normalise_serial(value: str) -> str:
    """Return *value* in the comparison form: lowercase, colons removed."""
    return value.replace(":", "").lower()


def same_serial(left: str | None, right: str | None) -> bool:
    """Return whether two serial spellings name the same Miniserver (an absent one matches nothing)."""
    if not left or not right:
        return False
    return normalise_serial(left) == normalise_serial(right)
