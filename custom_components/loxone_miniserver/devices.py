"""Device-registry shapes: the hub device (WP-B.3); WP-B.5 adds the control devices.

Every device info here is Home Assistant 2026.11's ``DeviceInfo`` **dataclass**,
built with keyword fields and read with attributes, never a dict literal
(``foundation.md`` §1.2). A field this module does not set reads ``UNDEFINED``
and never reaches the registry.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from aioloxone.structure import MiniserverType, software_version_string
from homeassistant.helpers.device_registry import DeviceInfo
from yarl import URL

from .const import CONF_HOST, CONF_PORT, CONF_SSL, DEFAULT_SSL, DOMAIN, MANUFACTURER

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aioloxone.structure import Structure
    from aioloxone.transport import ApiKeyInfo

    from .runtime import LoxoneConfigEntry

#: The hub model when the type code names no known generation — never blank, so
#: a taken-over user keeps a model on the device page (``foundation.md`` §1.2;
#: legacy devices stored this literal, ``storage-layout.md`` §2).
PLAIN_MODEL = "Miniserver"


def miniserver_url(data: Mapping[str, Any]) -> URL:
    """Return the Miniserver's own base address from an entry's ``data``.

    The scheme follows the entry's TLS choice (``CONF_SSL``), never the port:
    port 443 may be plain HTTP [O R4 §2.1, WP-B.4 evidence table]. The same URL
    is the session's dial address and the hub's ``configuration_url``.
    """
    scheme = "https" if data.get(CONF_SSL, DEFAULT_SSL) else "http"
    return URL.build(scheme=scheme, host=str(data[CONF_HOST]), port=int(data[CONF_PORT]))


def hub_model(generation: MiniserverType) -> str:
    """Return the hub's ``model`` from the generation the structure layer classified.

    ``aioloxone`` maps ``msInfo.miniserverType`` (codes ``0``-``4``) to the five
    documented names (library ``structure.md`` SR-3.2); its ``UNKNOWN`` member,
    for any other code, becomes the plain :data:`PLAIN_MODEL` label instead of
    the library's "Unknown type" text (``foundation.md`` §1.2). The table itself
    is the library's; whether the app shows the same labels is ``LC-R.5a-11``.
    """
    if generation is MiniserverType.UNKNOWN:
        return PLAIN_MODEL
    return generation.value


def hub_device_info(probe: ApiKeyInfo, structure: Structure, entry: LoxoneConfigEntry) -> DeviceInfo:
    """Return the hub device's ``DeviceInfo`` (``foundation.md`` §1.2, closed by WP-G.10).

    * identifier ``(loxone_miniserver, <serial>)`` with the probe's ``snr``
      **verbatim** — never ``msInfo.serialNr``, which is no identity source;
    * **no** ``connections``: no MAC, no IP (owner decision O1);
    * ``sw_version`` from the probe's ``version`` through the library's
      ``software_version_string`` — the probe is the only firmware source;
    * ``name`` from ``msInfo.msName`` (the entry title when the file has none);
    * ``configuration_url`` from the entry's host, port and TLS choice;
    * no ``suggested_area``: areas are set through ``foundation.md`` §1.4 only.
    """
    info = structure.ms_info
    return DeviceInfo(
        identifiers={(DOMAIN, probe.serial)},
        manufacturer=MANUFACTURER,
        model=hub_model(info.generation),
        name=info.ms_name if info.ms_name is not None else entry.title,
        serial_number=probe.serial,
        sw_version=software_version_string(probe.version),
        configuration_url=str(miniserver_url(entry.data)),
    )
