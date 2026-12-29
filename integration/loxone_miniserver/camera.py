"""The ``camera`` platform: the door intercom's video (WP-B.22, ``docs/spec/entities/camera.md``).

One camera per ``Intercom`` (generation 1) and ``IntercomV2``, named "Camera",
the most-requested missing feature (``camera.md`` §1). The source is resolved
per generation and **never assembled here**:

* v1: the encrypted ``securedDetails`` read (``camera.md`` §2 [D] p. 82) —
  parsed by the library's ``parse_secured_details``, its ``cloudDNS`` /
  ``remoteConnect`` placeholders resolved by ``SecuredDetails.resolve_stream_url``
  fed with a :class:`~aioloxone.StreamAddressParts` built from the session's
  :class:`~aioloxone.Target` and nothing else (:func:`stream_address_parts`).
  No host template, no data-centre domain literal, no second place to get the
  cloud host wrong; a URL whose placeholders cannot be resolved on this
  connection stays unresolved and the camera is unavailable (``LC-B.22-1``).
  The resolved URL is the intercom's own video endpoint, not a Miniserver
  route (on a ``remoteConnect`` URL the host is the Miniserver's cloud entry
  point by document); the connection-kind → parts mapping is [I], settled by
  the same check.
* v2: the device's own address — the trust member's ``details.trustAddress``
  (:func:`trust_address`, which outranks the state, ``camera.md`` §2), else
  the pushed ``address`` state — through ``IntercomV2.stream_url_from_address``.
  The path behind it is another client's knowledge [X] (library ``LC-A.10-6``),
  which is why it lives in that one library builder and why a control with
  neither the ``address`` state nor a trust address gets **no** camera at all
  (``camera.md`` §1).

**No ``CameraEntityFeature.STREAM`` and no ``stream_source``, ever** (§1, E-86):
a Loxone stream needs credentials and ``stream_source`` hands its URL to the
stream component and the frontend. The live view is instead a proxied MJPEG
camera view (:meth:`LoxoneIntercomCamera.handle_async_mjpeg_stream` on Home
Assistant's shared aiohttp session), and the still image (§4) is fetched in the
documented order and no further — **there is no ``/jpg/image.jpg`` fallback**:
an unresolvable source is ``None``, never a guessed path requested with real
credentials.

**Credentials live and die with the session** (§3, E-86): the parsed details
are held in memory on this entity only, dropped on every disconnect and
re-fetched on the next ``CONNECTED``. ``user``/``pass`` ride the outbound
request as an authorisation header — never a URL handed onward, never an
attribute, state, log line (including debug), event or fixture; the resolved
URL is not logged either. A 401 is surfaced once per session lifetime, never
as a per-retry stack trace.

Availability is honest (§3): disconnected, details not yet arrived, details
could not be fetched, or a source that cannot be resolved — one info line
naming which, re-named only when the reason changes. The only extra attribute
is ``device_state`` through the library's code table (§5, [D] p. 84 — an
``Intercom`` v1 carries no such stream, so it gets no attribute); ``address``
is redaction material and never an attribute (``camera.md`` §2). Two-way audio
is not declared: this is a proxied MJPEG view (§5, the follow-up is gated on
``LC-I.I1-2``, filed in ``LIVE-CHECKS.md``). ``PARALLEL_UPDATES`` is 0 —
read-only platform (``foundation.md`` §3).
"""

import asyncio
import contextlib
import ipaddress
import logging
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import aiohttp
from aioloxone import LoxoneError, Target
from aioloxone.controls.intercom import (
    Intercom,
    IntercomV2,
    SecuredDetails,
    StreamAddressParts,
    parse_secured_details,
)
from homeassistant.components.camera import Camera, CameraEntityDescription
from homeassistant.const import Platform
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_aiohttp_proxy_web, async_get_clientsession
from yarl import URL

from . import platform_setup, unique_ids
from .const import DOMAIN
from .entity import LoxoneEntity, LoxoneEntityDescription
from .entry import same_origin
from .registry import ControlSchema

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any

    from aiohttp import web
    from aioloxone import StateValue
    from aioloxone.structure import Control
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .entity import RawValue
    from .runtime import LoxoneConfigEntry

#: read-only platform: no per-entity work to serialise (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 0

_LOGGER = logging.getLogger(__name__)

#: The v2 state carrying the device's resolved IP [D Structure File v17 p. 84];
#: redaction material, read for the URL and never shown (``camera.md`` §2).
ADDRESS_STATE: Final = "address"

#: The v2 state behind the ``device_state`` attribute [D p. 84] (``camera.md`` §5).
DEVICE_STATE_STATE: Final = "deviceState"

#: The one camera attribute on top of the shared eight (§5); the library decodes it.
ATTR_DEVICE_STATE: Final = "device_state"

#: The documented URL placeholders (§2 [D] p. 82). Presence after substitution
#: means this connection could not resolve them — the request never goes out.
_PLACEHOLDERS: Final = ("cloudDNS", "remoteConnect")

#: Still-image and first-frame caps: a bounded read, never an open-ended one
#: (the bytes come from a third-party device). [I] sizes — no Loxone document
#: names them; 8 MiB is the library's own fetch cap for device files.
_MAX_STILL_BYTES: Final = 8 * 1024 * 1024
_IMAGE_TIMEOUT_SECONDS: Final = 10.0
_FIRST_FRAME_TIMEOUT_SECONDS: Final = 10.0
_FRAME_CHUNK_BYTES: Final = 64 * 1024

#: JPEG frame markers: the first whole frame of the MJPEG stream is the v2 still
#: (§4, [I] rendering choice — ``LC-R.5a-7`` asks for a documented endpoint).
_JPEG_START: Final = b"\xff\xd8"
_JPEG_END: Final = b"\xff\xd9"

#: The two answers the video device gives that the entity treats specially.
_HTTP_OK: Final = 200
_HTTP_UNAUTHORIZED: Final = 401

#: The 401's message (§3): no credential, no URL, no host — safe to log and to
#: hand into the proxy's error path.
_AUTH_REJECTED: Final = "the intercom rejected the stored credentials"

#: The §3 availability reasons, as one info line each (named here so a change
#: of reason is the only thing that logs — never a per-render line).
_REASON_DISCONNECTED: Final = "the connection to the Miniserver is down"
_REASON_PENDING: Final = "the intercom video details have not arrived yet"
_REASON_FETCH_FAILED: Final = "the intercom video details could not be fetched"
_REASON_UNRESOLVED: Final = "the video address carries a placeholder this connection cannot resolve"
_REASON_NO_ADDRESS: Final = "the intercom has not reported its address yet"


# --------------------------------------------------------------------- §2 address parts


def stream_address_parts(target: Target) -> StreamAddressParts:
    """Build the placeholder-resolution parts from the session's resolved target, and nothing else.

    The substitution this feeds is the library's and follows the document
    [D p. 82]: ``cloudDNS`` takes the resolved IP, ``remoteConnect`` the
    remote host **and** port. Which part one of *this* session's dials
    feeds is **[I]** — the mapping below is an assumption, not a documented
    rule, and ``LC-B.22-1`` asks a volunteer to record the connection kind
    Home Assistant used (local IP, hostname, CloudDNS, Remote Connect)
    against whether the stream resolved:

    * a cloud pass (``cloud_domain`` set) dialled the transport's own DynDNS
      host — taken to be the ``remoteConnect`` host and port;
    * a local pass dialled an IP — taken to be the resolved IP;
    * anything else (a hostname dial, or a Remote Connect target without an
      adopted domain) resolves nothing: guessing a host from it is what
      ``camera.md`` §2 forbids, and the camera stays unavailable behind the
      unresolvable placeholder instead.

    A resolved stream URL is the intercom's own video endpoint, never a
    Miniserver route — on a ``remoteConnect`` URL the host is the
    Miniserver's cloud entry point by document, and the request still names
    the video path the details carry. The library cannot build these parts
    for the integration today: ``Target.serial`` is always ``None``
    (session.py:777), so ``dyndns_hostname`` is uncallable from outside —
    filed as an out-of-scope finding (the parts builder belongs to the
    library).
    """
    if target.cloud_domain is not None:
        return StreamAddressParts(remote_host=target.host, remote_port=target.port)
    if _is_ip_address(target.host):
        return StreamAddressParts(resolved_ip=target.host)
    return StreamAddressParts()


def _is_ip_address(host: str) -> bool:
    """Whether ``host`` is an IP literal (a dial that carries the resolved address itself)."""
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def resolved_stream_url(details: SecuredDetails | None, parts: StreamAddressParts) -> str | None:
    """Resolve the stream URL through the library and refuse what the parts could not fill.

    ``None`` is the empty reply: no information, not a failure
    (``parse_secured_details`` gives it only for a payload with nothing in
    it). A part this connection could not give leaves the library's
    substitution with an empty host — the URL is *no source*, never a
    request with real credentials to no host at all; the library replaces
    both placeholders unconditionally, so no placeholder *word* can survive
    to be checked for (review finding L1 removed that dead guard).
    """
    if details is None or not details.stream_url:
        return None
    url = details.resolve_stream_url(parts)
    try:
        address = URL(url)
    except ValueError:
        return None
    if address.scheme not in ("http", "https") or not address.host:
        return None
    return url


# ------------------------------------------------------------------------- §4 stills


async def _read_capped(response: aiohttp.ClientResponse) -> bytes | None:
    """Read a whole still body, refusing anything past the cap; empty is no image.

    Accumulate with ``readany``, not ``read(n)``: a fixed-size read hands back
    only what is already buffered, which for a real-size JPEG is its first
    network chunk — a truncated still served as if complete (review finding 1,
    reproduced at 2 MB). The cap is checked on every arrival, so an oversized
    body is refused at the moment it is crossed, never buffered whole.
    """
    buffer = bytearray()
    while True:
        chunk = await response.content.readany()
        if not chunk:
            break  # EOF: the body is complete
        buffer += chunk
        if len(buffer) > _MAX_STILL_BYTES:
            return None  # past the cap: no image, decided without reading the rest
    if not buffer:
        return None  # an empty answer is no image
    return bytes(buffer)


async def _async_first_frame(response: aiohttp.ClientResponse) -> bytes | None:
    """Return the first complete JPEG frame of an MJPEG response, bounded by size and time.

    §4 step 3 [I]: a rendering choice, not a Loxone claim — a stream that
    delivers no whole frame in time is "no image", and nothing is retried
    behind the dashboard's back.
    """
    buffer = bytearray()
    with contextlib.suppress(TimeoutError, aiohttp.ClientError):
        async with asyncio.timeout(_FIRST_FRAME_TIMEOUT_SECONDS):
            while len(buffer) <= _MAX_STILL_BYTES:
                # readany, not read(n): a stream chunk arrives when the intercom
                # writes it — waiting for a fixed size would sit past the frame.
                chunk = await response.content.readany()
                if not chunk:
                    break
                buffer += chunk
                start = buffer.find(_JPEG_START)
                if start < 0:
                    continue
                end = buffer.find(_JPEG_END, start + len(_JPEG_START))
                if end >= 0:
                    return bytes(buffer[start : end + len(_JPEG_END)])
    return None


def intercom_camera_attributes(_control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """Return the ``device_state`` decoded through the library's code table (§5); junk is unknown, never a guess.

    Only ``IntercomV2`` carries the stream [D p. 84], so a v1 ``Intercom`` gets
    no attribute — the same ruling as the doorbell (``event.md`` §4). The
    address, serial and any URL are redaction material and are never shown.
    """
    raw = values.get(DEVICE_STATE_STATE)
    if raw is None:
        return {}
    state = IntercomV2.device_state(raw)
    return {} if state is None else {ATTR_DEVICE_STATE: str(state)}


# ------------------------------------------------------------------------- predicates


def _advertises_video_source(control: Control) -> bool:
    """Match a v2 intercom with a source of its own: the ``address`` stream or a trust address (§1/§2)."""
    return ADDRESS_STATE in control.states or trust_address(control) is not None


def trust_address(control: Control) -> str | None:
    """Return a trust-member intercom's own address from its details, or None (§2).

    Structure File p. 84-85 [D]: ``trustAddress`` "must be used to connect to
    the intercom instead of the connected Miniserver"; camera.md §2 adds that
    "connecting to the local Miniserver instead would show the wrong camera or
    none at all". The library exposes no
    accessor for this detail (filed as an out-of-scope finding), so the
    integration reads it here: only a non-empty string is a trust address;
    anything else is absent, never a guess. The value is redaction material
    like ``address`` (§2): never an attribute, never a log line.
    """
    raw = control.details.get("trustAddress")
    if not isinstance(raw, str) or not raw.strip():
        return None
    return raw.strip()


def _v2_stream_url(address: str) -> str | None:
    """Allow a host, optional port and plain path segments before the fixed v2 stream path."""
    address = address.removesuffix("/")
    authority, *prefix = address.split("/")
    if not authority or any(char in authority for char in "?#@\\") or any(char.isspace() for char in authority):
        return None
    if any(part in {".", ".."} or not re.fullmatch(r"[A-Za-z0-9._~-]+", part) for part in prefix):
        return None
    try:
        url = IntercomV2.stream_url_from_address(address)
        return url if URL(url).host else None
    except ValueError:
        return None


def _camera_id(control: Control) -> str:
    """Build the registered new id ``<uuidAction>-camera`` (``storage-layout.md`` §3, pre-registered by B.5)."""
    return unique_ids.new_id(control.uuid_action, "-camera", control.type)


# ------------------------------------------------------------------------------ rows


@dataclass(frozen=True, kw_only=True)
class LoxoneIntercomCameraDescription(LoxoneEntityDescription, CameraEntityDescription):
    """An intercom camera: the source comes from the class, not from the description."""


# ----------------------------------------------------------------------------- entity


class LoxoneIntercomCamera(LoxoneEntity, Camera):
    """One proxied camera per intercom (§1).

    The video source is in-memory state that never leaves the process as an
    attribute or log line; Home Assistant only ever sees the entity's own
    proxy paths. ``stream_source`` stays the base's ``None`` and no feature is
    advertised (§1); the camera view is served by
    :meth:`handle_async_mjpeg_stream`.
    """

    entity_description: LoxoneIntercomCameraDescription

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Bind the camera; the details and the resolved URL start empty and stay in memory."""
        super().__init__(entry, control, description, device_control=device_control)
        Camera.__init__(self)
        self._is_v2 = isinstance(control, IntercomV2)
        #: The parsed secured details — credentials included, in memory only (§3).
        self._details: SecuredDetails | None = None
        #: The v1 stream URL after placeholder resolution; ``None`` = no source.
        self._stream_url: str | None = None
        self._fetch_failed = False
        self._task: asyncio.Task[None] | None = None
        #: The availability reason last logged; ``None`` = a live source (§3).
        self._reason: str | None = None
        #: The 401 is surfaced once per connection, not per retry (§3).
        self._auth_rejected = False

    # ------------------------------------------------------------------ reading

    def _video_source(self) -> str | None:
        """Return the URL this camera can open right now (never published, §2/§3)."""
        if not self._is_v2:
            return self._stream_url
        trust = trust_address(self.control)
        if trust is not None:
            return _v2_stream_url(trust)  # §2: the trust address outranks the address state
        raw = self.values.get(ADDRESS_STATE)
        if not isinstance(raw, str) or not raw.strip():
            return None  # 0.0 or "": no address is no source (v2 streams start as numbers)
        return _v2_stream_url(raw.strip())

    def _availability_reason(self) -> str | None:
        """Which §3 condition holds (``None``: the camera has a source)."""
        if not self.runtime.connected:
            return _REASON_DISCONNECTED
        if self._video_source() is not None:
            return None
        if self._is_v2:
            return _REASON_NO_ADDRESS
        if self._fetch_failed:
            return _REASON_FETCH_FAILED
        if self._details is None:
            return _REASON_PENDING
        return _REASON_UNRESOLVED

    @property
    def available(self) -> bool:
        """Connected, present, and a resolved video source (§1/§3) — nothing is assumed."""
        return super().available and self._availability_reason() is None

    @callback
    def _note_availability(self) -> None:
        """Log the §3 reason once when it changes — one line naming which of them (§3)."""
        reason = self._availability_reason()
        if reason == self._reason:
            return
        self._reason = reason
        if reason is None:
            _LOGGER.info("%s: the intercom video source is resolved", self.entity_id)
        else:
            _LOGGER.info("%s: the camera is unavailable: %s", self.entity_id, reason)

    def _surface_auth_rejection(self) -> None:
        """Surface a 401 once, without the credentials or the URL in the message (§3)."""
        if self._auth_rejected:
            return
        self._auth_rejected = True
        _LOGGER.warning("%s: %s", self.entity_id, _AUTH_REJECTED)

    # --------------------------------------------------------------- lifecycle

    async def async_added_to_hass(self) -> None:
        """Seed and subscribe through the base, then read the v1 details once."""
        await super().async_added_to_hass()
        if self._runtime.connected and not self._is_v2:
            self._schedule_fetch()
        self._note_availability()

    @callback
    def _on_connection(self, connected: bool) -> None:  # noqa: FBT001 - the dispatcher's positional payload
        """Details live and die with the session (§3): dropped on the loss, re-fetched on return."""
        if connected:
            if not self._is_v2:
                self._schedule_fetch()
        else:
            self._details = None
            self._stream_url = None
            self._fetch_failed = False
            self._auth_rejected = False
        super()._on_connection(connected)
        self._note_availability()

    @callback
    def _on_value(self, name: str, value: StateValue) -> None:
        """Store the report through the base, then re-name the reason if it changed (§3)."""
        super()._on_value(name, value)
        self._note_availability()

    def _schedule_fetch(self) -> None:
        """One in-flight details read per entity (the NFC history pattern)."""
        if self._task is not None and not self._task.done():
            return
        self._task = self._entry.async_create_background_task(
            self.hass,
            self._async_fetch_details(),
            name=f"{DOMAIN} intercom video details {self.control.uuid_action}",
        )

    async def _async_fetch_details(self) -> None:
        """Read ``securedDetails`` encrypted and resolve its URL against this session.

        A failure keeps no half state; a reply from a session that was
        replaced mid-flight is dropped — the fresh ``CONNECTED`` fetches again
        (§3: the details belong to one session only).
        """
        session = self._runtime.session
        try:
            raw = await session.secured_details(self.control.uuid_action)
            details = parse_secured_details(raw)
        except LoxoneError as err:
            # the library's message text is never logged here: only the class
            # distinguishes, and the reason line below names the situation.
            _LOGGER.debug("%s: the video details could not be fetched (%s)", self.entity_id, type(err).__name__)
            if session is not self._runtime.session:
                return
            self._details = None
            self._stream_url = None
            self._fetch_failed = True
        else:
            if session is not self._runtime.session or not self._runtime.connected:
                return  # a stale reply is dropped, never stored (§3)
            # an empty reply parses to None: no information, not a failure;
            # the session contract answers with an object or raises, so the
            # None case is the library's own "nothing in the payload" only.
            self._details = details
            self._fetch_failed = False
            try:
                parts = stream_address_parts(session.target)
            except LoxoneError:  # no resolved target yet: nothing to resolve against
                parts = StreamAddressParts()
            self._stream_url = resolved_stream_url(details, parts)
        self._note_availability()
        self.async_write_ha_state()

    async def async_will_remove_from_hass(self) -> None:
        """Stop a fetch still in flight and drop the credentials with the entity."""
        if self._task is not None:
            self._task.cancel()
        self._details = None
        self._stream_url = None
        await super().async_will_remove_from_hass()

    # ------------------------------------------------------------- §4 live view

    def _auth_header(self, url: str | URL) -> dict[str, str] | None:
        """Return the v1 video credentials as an outbound header — built per request, never stored (§3).

        ``encode_basic_auth`` into an ``Authorization`` header, not the
        deprecated ``BasicAuth``/``auth=`` pair aiohttp removes in 4.0: same
        wire shape, no shim in between.
        """
        details = self._details
        if details is None or not details.has_video_credentials:
            return None
        # aiohttp already authenticates a stream with embedded credentials.
        address = URL(url)
        if address.user is not None or address.password is not None:
            return None
        user, password = details.credential("video")
        return {"Authorization": aiohttp.encode_basic_auth(user, password)}

    async def _async_open_stream(self, url: str) -> aiohttp.ClientResponse:
        """Open the stream on Home Assistant's shared session; a 401 surfaces once and is no stream."""
        response = await async_get_clientsession(self.hass).get(
            url, allow_redirects=False, headers=self._auth_header(url)
        )
        if response.status == _HTTP_UNAUTHORIZED:
            response.close()
            self._surface_auth_rejection()
            raise aiohttp.ClientConnectionError(_AUTH_REJECTED)
        return response

    async def handle_async_mjpeg_stream(self, request: web.Request) -> web.StreamResponse | None:
        """Proxy the intercom's MJPEG stream so no URL and no credential leaves here (§4)."""
        url = self._video_source()
        if url is None:
            return None
        return await async_aiohttp_proxy_web(self.hass, request, self._async_open_stream(url))

    # -------------------------------------------------------------- §4 stills

    async def async_camera_image(  # noqa: PLR0911 - one return per §4 step
        self,
        width: int | None = None,  # noqa: ARG002 - core passes both; the intercom cannot scale a still
        height: int | None = None,  # noqa: ARG002 - core passes both; the intercom cannot scale a still
    ) -> bytes | None:
        """Return the still in the documented order and no further: stream-as-jpg, ``alertImage``, first frame.

        A failure is ``None`` — Home Assistant shows "no image" — never an
        exception, a repair issue or a line per dashboard render (§4). There is
        **no** ``/jpg/image.jpg`` fallback: a path no document names is never
        requested with the stored credentials.
        """
        url = self._video_source()
        if url is None:
            return None
        session = async_get_clientsession(self.hass)
        try:
            stream = await session.get(
                url,
                allow_redirects=False,
                headers=self._auth_header(url),
                timeout=aiohttp.ClientTimeout(total=_IMAGE_TIMEOUT_SECONDS),
            )
        except aiohttp.ClientError:
            return None  # an unreachable device is "no image", decided silently
        try:
            if stream.status == _HTTP_UNAUTHORIZED:
                self._surface_auth_rejection()
                return None
            if stream.status != _HTTP_OK:
                return await self._async_alert_image()
            if stream.content_type.startswith("image/"):
                return await _read_capped(stream)  # §4 step 1: read once, returned as-is
            # The stream URL answers as a stream (§2) — §4 keeps the documented
            # alertImage ahead of a first stream frame.
            alert = await self._async_alert_image()
            if alert is not None:
                return alert
            return await _async_first_frame(stream)
        except aiohttp.ClientError:
            return None
        finally:
            stream.close()

    async def _async_alert_image(self) -> bytes | None:  # noqa: PLR0911 - one return per refusal reason, all of them "no image"
        """Return the §4 step 2 still (v1 only): the ``alertImage`` from the secured details.

        The reply names it as a path; a relative one is resolved against the
        already resolved stream URL — that resolution is [I] (a captured
        ``alertImage`` value settles it in ``LC-B.22-1``) and it never applies
        to an unresolved host: a URL still carrying a placeholder is refused.
        """
        details = self._details
        if details is None or not details.alert_image:
            return None
        base = self._stream_url
        if base is None or any(placeholder in details.alert_image for placeholder in _PLACEHOLDERS):
            return None
        try:
            stream = URL(base)
            url = stream.join(URL(details.alert_image))
            if not same_origin(stream, url.with_user(None)):
                return None
        except ValueError:
            return None
        try:
            response = await async_get_clientsession(self.hass).get(
                url,
                allow_redirects=False,
                headers=self._auth_header(url),
                timeout=aiohttp.ClientTimeout(total=_IMAGE_TIMEOUT_SECONDS),
            )
        except aiohttp.ClientError:
            return None
        try:
            if response.status == _HTTP_UNAUTHORIZED:
                self._surface_auth_rejection()
                return None
            if response.status != _HTTP_OK:
                return None
            return await _read_capped(response)
        finally:
            response.close()


# ------------------------------------------------------------------------------ rows


SCHEMAS: tuple[ControlSchema, ...] = (
    ControlSchema(
        control_types=frozenset({Intercom.loxone_type}),
        platform=Platform.CAMERA,
        entity_cls=LoxoneIntercomCamera,
        description=LoxoneIntercomCameraDescription(
            key="camera",
            translation_key="camera",  # "Camera" (§1); the device name is composed by Home Assistant
            # no states of its own: the source is the secured-details read; jLocked rides by the base.
            state_keys=(),
            unique_id_fn=_camera_id,
            attrs_fn=intercom_camera_attributes,
        ),
    ),
    ControlSchema(
        control_types=frozenset({IntercomV2.loxone_type}),
        platform=Platform.CAMERA,
        entity_cls=LoxoneIntercomCamera,
        description=LoxoneIntercomCameraDescription(
            key="camera",
            translation_key="camera",
            # §2: the stream address is the address state; §5 adds the device-state table.
            state_keys=(ADDRESS_STATE, DEVICE_STATE_STATE),
            unique_id_fn=_camera_id,
            attrs_fn=intercom_camera_attributes,
        ),
        predicate=_advertises_video_source,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the registry."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.CAMERA)
