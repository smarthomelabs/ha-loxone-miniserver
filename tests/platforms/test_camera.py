"""The camera platform on the fake Miniserver (WP-B.22, ``docs/spec/entities/camera.md``).

Real ``hass``, real HTTP through ``hass_client``, the library's fake for the
Miniserver side, and one tiny local ``aiohttp`` app standing in for the
intercom's own video server (never a real camera, never a second fake
Miniserver): the kit's ``add_handler`` answers HTTP routes with an LL-wrapped
``Code 200`` text body only (library ``testing.md`` §5.4), so it cannot carry
MJPEG frames, image content types or the 401 this suite drives — the card's
"pending gate" on §8.4, reported with the package. The ``securedDetails``
reply itself does come through ``add_handler``.

* "Entrance Intercom" (``Intercom``): its ``securedDetails`` reply is served by
  the fake (encrypted path only, the kit invents no content), its
  ``streamUrl``/``alertImage`` point at the local video app, and the
  ``cloudDNS`` placeholder is resolved against the fake's own dialled target.
* "Gate Intercom" (``IntercomV2`` with the ``address`` state): its camera
  appears with the address and streams straight from the app.
* "Trust Intercom" and "Annex Intercom" (``IntercomV2`` whose details carry
  ``trustAddress``): §2 — a trust member is reached over its trust address,
  which outranks the address state; the Annex has no address state at all
  and still gets a camera.
* "Attic Intercom" (``IntercomV2`` **without** the ``address`` state, whose
  only ``trustAddress`` is empty): no camera at all (§1 — an unresolvable
  source builds no entity).

Every assertion after a push runs behind an observable flip or a sentinel on
the same socket, never ``async_block_till_done`` alone. The stream path, the
v1 auth variant and the placeholder shapes are the open live checks
``LC-B.22-1``/``LC-B.22-2``; these tests pin the contract that holds whichever
way they land. All credentials, ports and uuids here are synthetic.
"""

from __future__ import annotations

import asyncio
import base64
import logging
from contextlib import AbstractContextManager, nullcontext
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Final, cast
from unittest.mock import patch
from urllib.parse import urljoin

import pytest
from aiohttp import web
from aioloxone import ConnectionState, LoxoneConnectionError, Target
from aioloxone.controls.intercom import (
    IntercomV2,
    SecuredDetails,
    StreamAddressParts,
)
from aioloxone.structure import Control
from aioloxone.testing import FakeClient, Fault
from custom_components.loxone_miniserver import camera as camera_module
from custom_components.loxone_miniserver import entry as sessions
from custom_components.loxone_miniserver.camera import (
    ATTR_DEVICE_STATE,
    LoxoneIntercomCamera,
    resolved_stream_url,
    stream_address_parts,
)
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.components.camera import CameraEntityFeature, async_get_image
from homeassistant.components.camera import entity as camera_entity
from homeassistant.const import STATE_UNAVAILABLE, Platform
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry, snapshot_platform
from tests.conftest import FAKE_SERIAL
from tests.helpers import wait_for_connection, wait_until
from tests.probe import DATA, probe_reply

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable

    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from aioloxone.testing.server import JSONValue
    from aioloxone.transport import MiniserverClient
    from homeassistant.core import HomeAssistant, State
    from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
    from pytest_homeassistant.typing import ClientSessionGenerator
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"

#: Entrance Intercom (v1): the secured details drive the whole camera.
V1 = P + "e901"
#: Gate Intercom (v2): the camera follows the ``address`` state; ``deviceState`` is the attribute.
V2 = P + "e911"
V2_ADDRESS, V2_DEVICE_STATE = P + "e916", P + "e917"
#: Attic Intercom (v2 without an ``address`` stream; its only trustAddress is
#: empty): no camera at all (§1 — an unresolvable source builds no entity).
ATTIC = P + "e921"
#: Trust Intercom (v2 whose details carry ``trustAddress``, plus an address
#: stream): §2 — the trust member is reached over the trust address.
TRUST, TRUST_ADDRESS = P + "e927", P + "e929"
#: Annex Intercom (v2 with a ``trustAddress`` and no address stream): the §2 predicate case.
ANNEX = P + "e938"
#: The synthetic trust address the fixture details carry (TEST-NET, never dialled).
TRUST_HOST: Final = "192.0.2.50"

#: Synthetic credentials of the video device (never a real pair, AGENTS.md rule 2).
CAM_USER: Final = "camuser"
CAM_PASS: Final = "campass"  # noqa: S105 - synthetic fixture credential

#: Synthetic JPEG-shaped payloads: SOI and EOI markers with filler between.
FRAME_ONE: Final = b"\xff\xd8synthetic-intercom-frame-one\xff\xd9"
FRAME_TWO: Final = b"\xff\xd8synthetic-intercom-frame-two\xff\xd9"
STILL_JPG: Final = b"\xff\xd8synthetic-still-image\xff\xd9"
ALERT_JPG: Final = b"\xff\xd8synthetic-alert-image\xff\xd9"
#: A real-size (2 MB) synthetic JPEG: deliberately bigger than one network chunk —
#: a reader that returns only what is buffered truncates it (review finding 1).
BIG_STILL: Final = b"\xff\xd8" + b"x" * (2 * 1024 * 1024) + b"\xff\xd9"
#: A synthetic JPEG larger than the cap the cap test installs (1 KiB).
OVER_CAP_STILL: Final = b"\xff\xd8" + b"x" * 2048 + b"\xff\xd9"

_BASIC_PAIR: Final = "Basic " + base64.b64encode(f"{CAM_USER}:{CAM_PASS}".encode()).decode()


def _multipart_part(frame: bytes) -> bytes:
    """One ``multipart/x-mixed-replace`` part carrying a JPEG frame."""
    header = b"--frameboundary\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(frame)).encode() + b"\r\n\r\n"
    return header + frame + b"\r\n"


class _IntercomVideo:
    """The intercom's own video server: one local app, every documented answer shape.

    Records every request path and ``Authorization`` header it saw, so the
    tests can say what was requested with what — the negative assertions
    ("``/jpg/image.jpg`` is never requested", "the pair rides as a header")
    read from this ledger. Every route demands the synthetic pair as a header.
    """

    def __init__(self) -> None:
        self.port: int = 0
        self.paths: list[str] = []
        self.auth_headers: list[str | None] = []

    @property
    def host(self) -> str:
        """The host:port the tests push as the v2 ``address`` and splice into v1 URLs."""
        return f"127.0.0.1:{self.port}"

    def url(self, path: str) -> str:
        """The absolute URL of one of the app's routes."""
        return f"http://{self.host}{path}"

    def _record(self, request: web.Request) -> None:
        """Refuse a *wrong* pair; aiohttp wants the refusal raised, not returned.

        The ledger itself lives in the ``_ledger`` middleware. A v2 intercom
        has no credentials to send; whether its stream is readable unsigned is
        LC-B.22-2.
        """
        del request
        header = self.auth_headers[-1]  # the middleware appended this request's header first
        if header is not None and header != _BASIC_PAIR:
            raise web.HTTPUnauthorized

    async def mjpeg(self, request: web.Request) -> web.StreamResponse:
        """A finite MJPEG stream: two whole frames, then the end boundary."""
        self._record(request)
        response = web.StreamResponse(headers={"Content-Type": "multipart/x-mixed-replace;boundary=frameboundary"})
        await response.prepare(request)
        for frame in (FRAME_ONE, FRAME_TWO):
            await response.write(_multipart_part(frame))
        await response.write(b"--frameboundary--\r\n")
        await response.write_eof()
        return response

    async def mjpeg_split(self, request: web.Request) -> web.StreamResponse:
        """One frame delivered in two pieces on a stream that then stays open, like a
        live MJPEG feed: a fixed-size read would sit waiting past the frame for bytes
        that never come; only a read-what-arrived loop reassembles in time."""
        self._record(request)
        response = web.StreamResponse(headers={"Content-Type": "multipart/x-mixed-replace;boundary=frameboundary"})
        await response.prepare(request)
        part = _multipart_part(FRAME_ONE)
        cut = part.index(b"\xff\xd8") + 4  # the split lands inside the JPEG, between SOI and EOI
        await response.write(part[:cut])
        await asyncio.sleep(0.05)
        await response.write(part[cut:])
        for _ in range(100):  # the viewer holds the connection briefly; no EOF to lean on
            if request.transport is None or request.transport.is_closing():
                break
            await asyncio.sleep(0.05)
        return response

    async def mjpeg_slow_first_frame(self, request: web.Request) -> web.StreamResponse:
        """A stream whose first frame arrives only after the bounded wait is over."""
        self._record(request)
        response = web.StreamResponse(headers={"Content-Type": "multipart/x-mixed-replace;boundary=frameboundary"})
        await response.prepare(request)
        await asyncio.sleep(0.5)
        await response.write(_multipart_part(FRAME_ONE))
        await response.write_eof()
        return response

    async def still(self, request: web.Request) -> web.Response:
        """The v1 stream URL answering as a jpg image [D Structure File v17 p. 82]."""
        self._record(request)
        return web.Response(body=STILL_JPG, content_type="image/jpeg")

    async def big_still(self, request: web.Request) -> web.StreamResponse:
        """A real-size still (~2 MB) delivered chunk by chunk, like a JPEG over a LAN.

        Every chunk becomes its own arrival; only a reader that accumulates
        to EOF returns the whole body, not the first buffered read.
        """
        self._record(request)
        response = web.StreamResponse(headers={"Content-Type": "image/jpeg"})
        await response.prepare(request)
        for offset in range(0, len(BIG_STILL), 128 * 1024):
            await response.write(BIG_STILL[offset : offset + 128 * 1024])
            await asyncio.sleep(0)  # hand the loop over: the client sees the bytes in pieces
        await response.write_eof()
        return response

    async def over_cap_still(self, request: web.Request) -> web.Response:
        """A jpg answer larger than the (test-shortened) size cap: refused, not served."""
        self._record(request)
        return web.Response(body=OVER_CAP_STILL, content_type="image/jpeg")

    async def empty_still(self, request: web.Request) -> web.Response:
        """A 200 that answers as an image with no bytes: an empty answer is no image."""
        self._record(request)
        return web.Response(body=b"", content_type="image/jpeg")

    async def alert(self, request: web.Request) -> web.Response:
        """The ``alertImage`` still (§4 step 2)."""
        self._record(request)
        return web.Response(body=ALERT_JPG, content_type="image/jpeg")

    async def alert_denied(self, request: web.Request) -> web.Response:
        """An ``alertImage`` path that answers 401 even to the stored pair (§3 surfacing)."""
        self._record(request)
        raise web.HTTPUnauthorized

    async def mjpeg_eof(self, request: web.Request) -> web.StreamResponse:
        """A stream that opens and ends without ever delivering a byte: no frame is no image (§4 step 3)."""
        self._record(request)
        response = web.StreamResponse(headers={"Content-Type": "multipart/x-mixed-replace;boundary=frameboundary"})
        await response.prepare(request)
        await response.write_eof()
        return response

    async def mjpeg_junk_first(self, request: web.Request) -> web.StreamResponse:
        """Garbage arrives before the first frame: the reader must skip it, not choke on it (§4 step 3)."""
        self._record(request)
        response = web.StreamResponse(headers={"Content-Type": "multipart/x-mixed-replace;boundary=frameboundary"})
        await response.prepare(request)
        await response.write(b"#gateway-keepalive-no-jpeg#")
        await asyncio.sleep(0.05)  # a separate arrival: the first read decides "no frame yet" on the junk alone
        await response.write(_multipart_part(FRAME_ONE))
        await response.write_eof()
        return response

    async def mjpeg_flood(self, request: web.Request) -> web.StreamResponse:
        """A frameless flood past the (test-shortened) cap, with a frame offered only after it is crossed."""
        self._record(request)
        response = web.StreamResponse(headers={"Content-Type": "multipart/x-mixed-replace;boundary=frameboundary"})
        await response.prepare(request)
        await response.write(b"x" * 2048)
        await asyncio.sleep(0.05)  # a separate arrival: the cap is crossed with no frame in hand
        await response.write(_multipart_part(FRAME_ONE))
        await response.write_eof()
        return response

    async def truncated_still(self, request: web.Request) -> web.StreamResponse:
        """A jpg answer whose connection dies mid body: the reader sees a ``ClientError``, not a partial image."""
        self._record(request)
        response = web.StreamResponse(headers={"Content-Type": "image/jpeg"})
        await response.prepare(request)
        await response.write(STILL_JPG[: len(STILL_JPG) // 2])
        assert request.transport is not None
        request.transport.close()  # no EOF, no terminator: the client's read raises
        return response

    async def gone(self, request: web.Request) -> web.Response:
        """A stream path the device does not have: an answer, not a silence."""
        self._record(request)
        raise web.HTTPNotFound

    def app(self) -> web.Application:
        """Wire every route. The ``/split/…`` twin exists because the v2 builder appends
        its fixed ``/mjpg/video.mjpg`` to the address — the test aims it by pushing a
        prefixed address. A middleware keeps the ledger, so a request that matches no
        route (a guessed ``/jpg/image.jpg``, say) is recorded too before it 404s."""
        app = web.Application(middlewares=[self._ledger])
        app.add_routes(
            [
                web.get("/mjpg/video.mjpg", self.mjpeg),
                web.get("/split/mjpg/video.mjpg", self.mjpeg_split),
                web.get("/mjpg/slow.mjpg", self.mjpeg_slow_first_frame),
                web.get("/mjpg/eof.mjpg", self.mjpeg_eof),
                web.get("/mjpg/junk.mjpg", self.mjpeg_junk_first),
                web.get("/mjpg/flood.mjpg", self.mjpeg_flood),
                web.get("/jpg/still.jpg", self.still),
                web.get("/jpg/big.jpg", self.big_still),
                web.get("/jpg/over.jpg", self.over_cap_still),
                web.get("/jpg/empty.jpg", self.empty_still),
                web.get("/jpg/truncated.jpg", self.truncated_still),
                web.get("/alert.jpg", self.alert),
                web.get("/image.jpg", self.alert),
                web.get("/denied.jpg", self.alert_denied),
                web.get("/gone", self.gone),
            ]
        )
        return app

    @web.middleware
    async def _ledger(self, request: web.Request, handler: Any) -> web.StreamResponse:
        """Record path and authorisation header for every request, routed or not."""
        self.paths.append(request.path)
        self.auth_headers.append(request.headers.get("Authorization"))
        result = await handler(request)
        assert isinstance(result, web.StreamResponse)  # aiohttp's contract
        return result


@pytest.fixture
async def intercom_video(socket_enabled: None) -> AsyncIterator[_IntercomVideo]:
    """The local video device on an ephemeral 127.0.0.1 port (the socket guard stays closed elsewhere)."""
    served = _IntercomVideo()
    runner = web.AppRunner(served.app())
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    served.port = runner.addresses[0][1]
    yield served
    await runner.cleanup()


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.22 overlay: three intercoms, plain seeded states."""
    return loxone_fake_config_factory(loxapp3_with("B.22"))


def _serve_secured_details(
    harness: MiniserverHarness,
    *,
    stream_url: str = "",
    alert_image: str = "",
    user: str = CAM_USER,
    credential: str = CAM_PASS,
) -> None:
    """Answer the v1 intercom's encrypted ``securedDetails`` read with this videoInfo.

    The kit's secured-details route invents no content (library
    ``testing.md`` §2), so the reply is the test's through ``add_handler``.
    """
    video: dict[str, JSONValue] = {"streamUrl": stream_url, "user": user, "pass": credential}
    if alert_image:
        video["alertImage"] = alert_image
    payload: dict[str, JSONValue] = {"videoInfo": video}
    harness.fake.add_handler(
        f"jdev/sps/io/{V1}/securedDetails".lower(),
        lambda command, args, _fake: payload,
    )


async def _set_up(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Set the entry up with the camera platform."""
    entry.add_to_hass(hass)
    await setup_integration(hass, entry, platforms=[Platform.CAMERA])


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(Platform.CAMERA, DOMAIN, f"{uid}-camera")
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, uid: str) -> State:
    state = hass.states.get(_entity_id(hass, uid))
    assert state is not None, uid
    return state


def _camera(hass: HomeAssistant, uid: str) -> LoxoneIntercomCamera:
    """The live entity object, for the methods core does not expose as services."""
    entity = hass.data[str(Platform.CAMERA)].get_entity(_entity_id(hass, uid))
    assert isinstance(entity, LoxoneIntercomCamera)
    return entity


def _shows(hass: HomeAssistant, uid: str, state: str) -> Callable[[], bool]:
    """A ``wait_until`` predicate on the entity's own state — a flip is ordered on the socket."""
    return lambda: _state(hass, uid).state == state


def _attribute_shows(hass: HomeAssistant, uid: str, name: str, value: object) -> Callable[[], bool]:
    """A ``wait_until`` predicate on an attribute (visible only while available — itself a witness)."""
    return lambda: _state(hass, uid).attributes.get(name) == value


def _camera_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The camera platform's own log records only: the library's and aiohttp's stay out."""
    return [record.getMessage() for record in caplog.records if record.name == camera_module.__name__]


def _secured_reads(harness: MiniserverHarness) -> list[Any]:
    """The ``securedDetails`` commands that reached the fake: reads counted on the wire, not assumed."""
    return [sent for sent in harness.sent if sent.command.endswith("/securedDetails")]


async def _read_is_over(camera: LoxoneIntercomCamera) -> None:
    """The scheduled details read has finished — a still-pending one would absorb the next schedule (§3)."""
    await wait_until(lambda: camera._task is not None and camera._task.done())  # noqa: SLF001 - the wire decides


# --------------------------------------------------------------- §2 address parts


def test_the_local_target_resolves_the_resolved_ip_only() -> None:
    """A local pass dialled the Miniserver's IP: that is ``cloudDNS``; nothing feeds ``remoteConnect`` (§2)."""
    assert stream_address_parts(Target(host="203.0.113.7", port=19000)) == StreamAddressParts(resolved_ip="203.0.113.7")


def test_the_cloud_target_carries_the_adopted_host_and_port() -> None:
    """A cloud pass adopted the transport's DynDNS host: that host *is* the ``remoteConnect`` address (§2).

    The data-centre domain is inside the adopted host — the integration builds
    no hostname and carries no domain literal (``camera.md`` §2; the library's
    ``ctl-ic-007`` pins the same rule for its side).
    """
    parts = stream_address_parts(
        Target(host="203-0-113-7.504f94000001.dyndns.loxone.example", port=8443, cloud_domain="loxone.example")
    )
    assert parts == StreamAddressParts(remote_host="203-0-113-7.504f94000001.dyndns.loxone.example", remote_port=8443)


def test_a_hostname_dial_resolves_nothing() -> None:
    """A dialled hostname is neither a resolved IP nor an adopted DynDNS host: no parts, no guessing (§2)."""
    assert stream_address_parts(Target(host="miniserver.local", port=80)) == StreamAddressParts()


def test_placeholders_are_replaced_by_the_library_rule() -> None:
    """The substitution itself is the library's; these pin the shape §2 documents [D Structure File v17 p. 82]."""
    remote = SecuredDetails(stream_url="https://remoteConnect/J/x/mjpg/video.mjpg")
    parts = StreamAddressParts(remote_host="203-0-113-7.504f94000001.dyndns.loxone.example", remote_port=8443)
    assert remote.resolve_stream_url(parts) == (
        "https://203-0-113-7.504f94000001.dyndns.loxone.example:8443/J/x/mjpg/video.mjpg"
    )
    local = SecuredDetails(stream_url="http://cloudDNS/J/x/image.jpg")
    assert local.resolve_stream_url(StreamAddressParts(resolved_ip="192.0.2.9")) == ("http://192.0.2.9/J/x/image.jpg")


def test_unfilled_parts_are_no_source() -> None:
    """``resolved_stream_url`` refuses what the parts could not fill — a placeholder never gets a request.

    The library substitutes unconditionally, so an unfilled part leaves an
    empty host rather than a surviving word (review finding L1 removed the
    word guard); the empty reply parses to None and is refused here too.
    """
    assert resolved_stream_url(SecuredDetails(stream_url="http://cloudDNS/J/x"), StreamAddressParts()) is None
    assert (
        resolved_stream_url(
            SecuredDetails(stream_url="https://remoteConnect/J/x"),
            StreamAddressParts(resolved_ip="192.0.2.9"),
        )
        is None
    )
    assert resolved_stream_url(SecuredDetails(stream_url=""), StreamAddressParts(resolved_ip="192.0.2.9")) is None
    assert resolved_stream_url(None, StreamAddressParts(resolved_ip="192.0.2.9")) is None
    whole = SecuredDetails(stream_url="http://192.0.2.9:9000/mjpg/video.mjpg")
    assert resolved_stream_url(whole, StreamAddressParts()) == "http://192.0.2.9:9000/mjpg/video.mjpg"
    # and only something the shared aiohttp session can request is a source at all
    assert resolved_stream_url(SecuredDetails(stream_url="rtsp://192.0.2.9/mjpg"), StreamAddressParts()) is None
    assert resolved_stream_url(SecuredDetails(stream_url="http:///mjpg/video.mjpg"), StreamAddressParts()) is None


def test_the_trust_address_is_a_non_empty_string_or_nothing() -> None:
    """§2: only a non-empty string in ``details.trustAddress`` is a trust address; junk is absent, never a guess."""
    assert camera_module.trust_address(Control(uuid="u", details={"trustAddress": f" {TRUST_HOST} "})) == TRUST_HOST
    assert camera_module.trust_address(Control(uuid="u", details={"trustAddress": TRUST_HOST})) == TRUST_HOST
    assert camera_module.trust_address(Control(uuid="u", details={"trustAddress": ""})) is None
    assert camera_module.trust_address(Control(uuid="u", details={"trustAddress": "   "})) is None
    assert camera_module.trust_address(Control(uuid="u", details={"trustAddress": 0.0})) is None
    assert camera_module.trust_address(Control(uuid="u", details={"trustAddress": None})) is None
    assert camera_module.trust_address(Control(uuid="u", details={})) is None


# -------------------------------------------------------------------- §1 inventory


async def test_the_camera_inventory_follows_the_source(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """One camera per intercom with a resolvable source (§1), on the intercom's own device.

    The Attic v2 has no ``address`` state and only an empty ``trustAddress``,
    so its source is unresolvable from the structure alone and it gets **no**
    camera; the v1 camera is built and sits unavailable while its secured
    details are no answer (the kit's default encrypted reply carries no
    videoInfo — §3). The trust-member v2s get cameras from their details
    alone (§2): the Annex has no address state at all.
    """
    await _set_up(hass, mock_config_entry, setup_integration)

    registry = er.async_get(hass)
    assert registry.async_get_entity_id(Platform.CAMERA, DOMAIN, f"{V1}-camera") is not None
    assert registry.async_get_entity_id(Platform.CAMERA, DOMAIN, f"{V2}-camera") is not None
    assert registry.async_get_entity_id(Platform.CAMERA, DOMAIN, f"{ATTIC}-camera") is None
    assert registry.async_get_entity_id(Platform.CAMERA, DOMAIN, f"{TRUST}-camera") is not None
    assert registry.async_get_entity_id(Platform.CAMERA, DOMAIN, f"{ANNEX}-camera") is not None
    assert _state(hass, V1).state == STATE_UNAVAILABLE  # no video details in the reply
    assert _state(hass, V2).state == STATE_UNAVAILABLE  # the seeded 0.0 address is no source
    assert _state(hass, TRUST).state == "idle"  # the trust address is a source on its own (§2)
    assert _state(hass, ANNEX).state == "idle"

    registered = registry.async_get(_entity_id(hass, V1))
    assert registered is not None
    assert registered.device_id is not None
    device = dr.async_get(hass).async_get(registered.device_id)
    assert device is not None
    assert (DOMAIN, V1) in device.identifiers  # the camera rides the intercom's device, not a new one


# ----------------------------------------------------------------- §4 live view


async def test_the_v1_camera_streams_over_the_secured_url(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    hass_client: ClientSessionGenerator,
) -> None:
    """The proxied view carries the device's frames; the pair rides as a header, never in a URL (§3/§4).

    The reply carries a ``cloudDNS`` placeholder: the fake is dialled at
    127.0.0.1, so the resolved URL must reach the video app — the §2
    substitution proven end to end on the local parts.
    """
    _serve_secured_details(
        loxone_harness, stream_url=intercom_video.url("/mjpg/video.mjpg").replace("127.0.0.1", "cloudDNS")
    )
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))  # the details-landed sentinel: availability is source-driven

    client = await hass_client()
    response = await client.get(f"/api/camera_proxy_stream/{_entity_id(hass, V1)}")
    assert response.status == 200
    assert response.headers["content-type"].startswith("multipart/")
    body = await response.read()
    assert FRAME_ONE in body
    assert FRAME_TWO in body
    assert intercom_video.paths == ["/mjpg/video.mjpg"]
    assert intercom_video.auth_headers == [_BASIC_PAIR]  # the authorisation header, not user:pass@host


async def test_no_stream_feature_and_no_stream_source_ever(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """E-86: neither feature nor source — a credential-bearing URL never leaves to be handed on (§1)."""
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/jpg/still.jpg"))
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    entity = _camera(hass, V1)
    assert CameraEntityFeature.STREAM not in entity.supported_features
    assert entity.supported_features == CameraEntityFeature(0)
    assert await entity.stream_source() is None


# ------------------------------------------------------------------- §4 stills


async def test_the_v1_still_is_the_stream_read_once_when_it_answers_as_jpg(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    hass_client: ClientSessionGenerator,
) -> None:
    """§4 step 1 [D p. 82]: the stream URL is "either a mjpg stream or jpg images" — a jpg answer is the still."""
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/jpg/still.jpg"))
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    client = await hass_client()
    response = await client.get(f"/api/camera_proxy/{_entity_id(hass, V1)}")
    assert response.status == 200
    assert await response.read() == STILL_JPG
    assert intercom_video.paths == ["/jpg/still.jpg"]  # read once, by content, no second request


async def test_a_multi_chunk_still_is_returned_whole(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    hass_client: ClientSessionGenerator,
) -> None:
    """§4 step 1: a JPEG bigger than one network chunk arrives whole (review finding 1).

    ``StreamReader.read(n)`` hands back only what is already buffered — on a
    real still that is the first network chunk, a truncated image. The reader
    must accumulate to EOF.
    """
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/jpg/big.jpg"))
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    client = await hass_client()
    response = await client.get(f"/api/camera_proxy/{_entity_id(hass, V1)}")
    assert response.status == 200
    assert await response.read() == BIG_STILL


async def test_a_still_past_the_cap_gives_no_image(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The size cap refuses a body past it — the bytes come from a third-party device."""
    monkeypatch.setattr(camera_module, "_MAX_STILL_BYTES", 1024)
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/jpg/over.jpg"))
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    assert await _camera(hass, V1).async_camera_image() is None


async def test_an_empty_still_is_no_image(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """A 200 answering as an image with no bytes is *no image*, not a zero-byte JPEG."""
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/jpg/empty.jpg"))
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    assert await _camera(hass, V1).async_camera_image() is None


async def test_the_alert_image_comes_before_a_first_stream_frame(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    hass_client: ClientSessionGenerator,
) -> None:
    """§4 keeps the documented order: stream, then ``alertImage``, and only then a first frame."""
    _serve_secured_details(
        loxone_harness,
        stream_url=intercom_video.url("/mjpg/video.mjpg"),
        alert_image="/alert.jpg",
    )
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    client = await hass_client()
    response = await client.get(f"/api/camera_proxy/{_entity_id(hass, V1)}")
    assert await response.read() == ALERT_JPG
    # the stream answered as a stream, so the documented alertImage came next — a relative
    # path resolved against the resolved stream URL ([I], LC-B.22-1 records a capture).
    assert intercom_video.paths == ["/mjpg/video.mjpg", "/alert.jpg"]


async def test_the_v2_still_is_the_first_frame_of_its_stream(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    hass_client: ClientSessionGenerator,
) -> None:
    """§4 step 3 for v2 [I]: one whole frame, waited for and taken from the stream the entity can open."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(V2_ADDRESS, intercom_video.host)
    await wait_until(_shows(hass, V2, "idle"))

    client = await hass_client()
    response = await client.get(f"/api/camera_proxy/{_entity_id(hass, V2)}")
    assert await response.read() == FRAME_ONE  # exactly one frame, not the whole stream


async def test_the_first_frame_is_reassembled_across_reads(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A frame split across two socket reads is still one image: the reader buffers to the EOI marker.

    The v2 builder appends its fixed path to the address, so a prefixed
    address aims this camera at the app's split-delivery twin of that path.
    The twin then holds the connection open without an EOF, so only a reader
    that takes what arrives — not one waiting on a fixed size — sees the frame
    inside the bound (shortened here as in the bounded-wait test).
    """
    monkeypatch.setattr(camera_module, "_FIRST_FRAME_TIMEOUT_SECONDS", 0.5)
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(V2_ADDRESS, f"{intercom_video.host}/split")
    await wait_until(_shows(hass, V2, "idle"))

    assert await _camera(hass, V2).async_camera_image() == FRAME_ONE


async def test_the_first_frame_wait_is_bounded(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No whole frame inside the bound is "no image" (§4) — never a hang, never a retry behind the card.

    (The whole test package runs with real clocks; the bound itself is the
    module constant, shortened here the way ``test_entry.py`` shortens its
    revoke timeout.)
    """
    monkeypatch.setattr(camera_module, "_FIRST_FRAME_TIMEOUT_SECONDS", 0.05)
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/mjpg/slow.mjpg"))
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    assert await _camera(hass, V1).async_camera_image() is None


# ---------------------------------------------------------- §3 availability rules


async def test_the_v2_camera_follows_the_address_state(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """Unavailable until a *usable* address arrives; empty and whitespace are as good as none (§2/§3).

    Every flip is waited for as an observable state change — no assertion
    rides on ``async_block_till_done``.
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _state(hass, V2).state == STATE_UNAVAILABLE  # the seeded 0.0 is no address (a number, not a host)

    loxone_harness.push(V2_ADDRESS, "")
    loxone_harness.push(V2_ADDRESS, intercom_video.host)  # same socket, ordered: "" applies first
    await wait_until(_shows(hass, V2, "idle"))

    loxone_harness.push(V2_ADDRESS, "   ")
    await wait_until(_shows(hass, V2, STATE_UNAVAILABLE))  # whitespace strips to nothing

    loxone_harness.push(V2_ADDRESS, intercom_video.host)
    await wait_until(_shows(hass, V2, "idle"))


async def test_a_trust_member_streams_from_trust_address_even_when_the_address_is_pushed(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§2: the stream goes to the device's ``trustAddress``, never to the pushed local address.

    The video app's port is ephemeral, so only this control's trust address
    is aimed at it — the real details-reading helper still decides for every
    other control. The pushed address is a refused port: if it drove the URL
    the camera would never answer (the pre-fix behaviour the review names).
    """
    real = camera_module.trust_address
    monkeypatch.setattr(
        camera_module,
        "trust_address",
        lambda control: intercom_video.host if control.uuid_action == TRUST else real(control),
    )
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(TRUST_ADDRESS, "127.0.0.1:1")  # a local address that cannot answer
    # the camera is idle before the push already: wait for the pushed address itself
    await wait_until(lambda: _camera(hass, TRUST).values.get(camera_module.ADDRESS_STATE) == "127.0.0.1:1")
    await wait_until(_shows(hass, TRUST, "idle"))

    assert await _camera(hass, TRUST).async_camera_image() == FRAME_ONE
    assert intercom_video.paths == ["/mjpg/video.mjpg"]  # reached over the trust host, not the pushed address


async def test_a_trust_member_without_an_address_state_still_gets_a_camera(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """§1/§2: a trustAddress in the details is a source of its own — no address state needed."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert er.async_get(hass).async_get_entity_id(Platform.CAMERA, DOMAIN, f"{ANNEX}-camera") is not None
    # the source is the library's stream path on the trust address from the details (§2)
    assert _camera(hass, ANNEX)._video_source() == IntercomV2.stream_url_from_address(TRUST_HOST)  # noqa: SLF001


async def test_the_camera_shows_the_intercom_device_state(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """``device_state`` through the library's code table (§5 [D p. 84]): a junk code is unknown, never a guess."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(V2_ADDRESS, intercom_video.host)
    await wait_until(_shows(hass, V2, "idle"))

    loxone_harness.push(V2_DEVICE_STATE, 2.0)
    await wait_until(_attribute_shows(hass, V2, ATTR_DEVICE_STATE, "rebooting"))
    loxone_harness.push(V2_DEVICE_STATE, 7.0)  # a code the table does not name
    await wait_until(_attribute_shows(hass, V2, ATTR_DEVICE_STATE, "unknown"))


async def test_the_availability_reason_is_named_once(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """§3: one info line naming which condition holds, re-named only when the reason changes."""
    caplog.set_level(logging.INFO)
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/jpg/still.jpg"))
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    # Count per entity: the house holds several cameras and each names its own state.
    entrance = _entity_id(hass, V1)
    gate = _entity_id(hass, V2)
    lines = [line for line in _camera_lines(caplog) if line.startswith(f"{entrance}:")]
    pending = [line for line in lines if "the intercom video details have not arrived yet" in line]
    resolved = [line for line in lines if "the intercom video source is resolved" in line]
    assert len(pending) == 1
    assert len(resolved) == 1

    # A state change that changes no reason may not re-name anything: the v2 camera
    # reports its device state while it still waits for an address. Each push is
    # waited for as a sentinel on the entity's own stored value: the fixture seeds
    # deviceState with 0.0, so an "is not None" wait would pass before the push,
    # and only the delivered value orders the count after the callbacks it fires.
    gate_entity = _camera(hass, V2)
    loxone_harness.push(V2_DEVICE_STATE, 1.0)
    await wait_until(lambda: gate_entity.values.get(camera_module.DEVICE_STATE_STATE) == 1.0)
    loxone_harness.push(V2_DEVICE_STATE, 2.0)
    await wait_until(lambda: gate_entity.values.get(camera_module.DEVICE_STATE_STATE) == 2.0)
    lines = _camera_lines(caplog)
    assert (
        len([line for line in lines if line.startswith(f"{gate}:") and "has not reported its address yet" in line]) == 1
    )
    assert (
        len(
            [
                line
                for line in lines
                if line.startswith(f"{entrance}:") and "the intercom video source is resolved" in line
            ]
        )
        == 1
    )


async def test_a_refused_details_read_names_the_fetch_failure(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """§3: a secured-details read the device refuses is its own reason, named once.

    The fake answers the encrypted read with a value that is no object, so the
    session raises before any parser is involved; the camera must say
    "could not be fetched" - not the pending reason, and not a line per retry.
    """
    caplog.set_level(logging.INFO)
    loxone_harness.fake.add_handler(
        f"jdev/sps/io/{V1}/securedDetails".lower(),
        lambda command, args, _fake: "no-details-here",
    )
    await _set_up(hass, mock_config_entry, setup_integration)

    entrance = _entity_id(hass, V1)
    await wait_until(
        lambda: any(
            line.startswith(f"{entrance}:") and "could not be fetched" in line for line in _camera_lines(caplog)
        )
    )
    assert _state(hass, V1).state == STATE_UNAVAILABLE
    assert len([line for line in _camera_lines(caplog) if "could not be fetched" in line]) == 1
    assert await _camera(hass, V1).async_camera_image() is None  # an un-fetched source serves nothing


async def test_the_details_are_dropped_on_a_disconnect_and_refetched(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """E-86: the details live and die with the session — dropped on the loss, re-read on the return (§3)."""
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/jpg/still.jpg"))
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))
    runtime = mock_config_entry.runtime_data

    loxone_harness.inject(Fault.DROP_TCP)
    await wait_for_connection(runtime.session, ConnectionState.RECONNECTING)
    await wait_until(_shows(hass, V1, STATE_UNAVAILABLE))  # stale credentials are no source
    assert _camera(hass, V1)._details is None  # noqa: SLF001 - the drop itself is the defect's witness

    await wait_for_connection(runtime.session, ConnectionState.CONNECTED)
    await wait_until(_shows(hass, V1, "idle"))  # only after the fresh read
    reads = [sent for sent in loxone_harness.sent if sent.command.endswith("/securedDetails")]
    assert len(reads) == 2  # the re-fetch is observed on the wire, not assumed


async def test_a_dropped_alert_falls_back_to_the_first_frame(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """§4 step 2 refused (any reason) is *no alert*: the documented order just moves to step 3."""
    _serve_secured_details(
        loxone_harness,
        stream_url=intercom_video.url("/mjpg/video.mjpg"),
        alert_image="/gone",
    )
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    assert await _camera(hass, V1).async_camera_image() == FRAME_ONE
    assert intercom_video.paths == ["/mjpg/video.mjpg", "/gone"]  # alert tried once, refused, no second guess


async def test_a_camera_without_a_source_serves_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """No source means no image and no stream to proxy — not a request to a guessed address (§1/§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _state(hass, V2).state == STATE_UNAVAILABLE  # the seeded 0.0 address: no source

    camera = _camera(hass, V2)
    assert await camera.async_camera_image() is None
    assert await camera.handle_async_mjpeg_stream(cast("web.Request", None)) is None


async def test_an_unresolved_placeholder_names_the_camera_unavailable(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A stream URL whose remoteConnect placeholder this local session cannot fill is no source (§2/§3)."""
    caplog.set_level(logging.INFO)
    _serve_secured_details(loxone_harness, stream_url="http://remoteConnect/mjpg/video.mjpg")
    await _set_up(hass, mock_config_entry, setup_integration)

    await wait_until(lambda: any("cannot resolve" in line for line in _camera_lines(caplog)))
    assert _state(hass, V1).state == STATE_UNAVAILABLE
    assert await _camera(hass, V1).async_camera_image() is None


async def test_an_unreachable_video_device_is_simply_no_image(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A stream URL that refuses the connection is *no image*, decided without a word (§4)."""
    _serve_secured_details(loxone_harness, stream_url="http://127.0.0.1:1/mjpg/video.mjpg")
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))  # the URL is a source; whether it answers is another question

    assert await _camera(hass, V1).async_camera_image() is None


async def test_a_placeholder_alert_image_is_never_requested(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """§4 step 2 refuses a URL still carrying a placeholder — the order moves on to step 3, offline-safe."""
    _serve_secured_details(
        loxone_harness,
        stream_url=intercom_video.url("/mjpg/video.mjpg"),
        alert_image="http://cloudDNS/alert.jpg",
    )
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    assert await _camera(hass, V1).async_camera_image() == FRAME_ONE
    assert intercom_video.paths == ["/mjpg/video.mjpg"]  # no request ever names a placeholder host


async def test_an_unreachable_alert_image_falls_back_like_a_refusal(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """An alert host that refuses the connection is *no alert*, silently, and step 3 still serves."""
    _serve_secured_details(
        loxone_harness,
        stream_url=intercom_video.url("/mjpg/video.mjpg"),
        alert_image="http://127.0.0.1:1/alert.jpg",
    )
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    assert await _camera(hass, V1).async_camera_image() == FRAME_ONE
    assert intercom_video.paths == ["/mjpg/video.mjpg"]


async def test_an_unreachable_still_never_invents_a_path(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """E-86: a 404 stream path without an alertImage is ``None`` — ``/jpg/image.jpg`` is never requested (§4)."""
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/gone"))
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    assert await _camera(hass, V1).async_camera_image() is None
    assert intercom_video.paths == ["/gone"]  # one request, the documented one; no second try at a guess


async def test_a_rejected_credential_is_surfaced_once(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    hass_client: ClientSessionGenerator,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """§3: the 401 becomes one line — "the intercom rejected the stored credentials" — not a stack trace per retry."""
    caplog.set_level(logging.WARNING)
    _serve_secured_details(
        loxone_harness,
        stream_url=intercom_video.url("/jpg/still.jpg"),
        credential="wrong-pair",
    )
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    entity = _camera(hass, V1)
    assert await entity.async_camera_image() is None
    assert await entity.async_camera_image() is None
    client = await hass_client()
    stream = await client.get(f"/api/camera_proxy_stream/{_entity_id(hass, V1)}")
    assert stream.status == 502  # the proxy reports a bad gateway, the credentials stay out of it

    rejections = [line for line in _camera_lines(caplog) if "rejected the stored credentials" in line]
    assert len(rejections) == 1
    assert "wrong-pair" not in "\n".join(_camera_lines(caplog))


async def test_the_rejected_credential_is_surfaced_again_after_a_reconnect(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """§3: the surfacing is per connection - a fresh session may report a fresh 401, once.

    Details and the surfaced flag die with the session; the re-armed flag is
    the guard that a 401 after a reconnect is not silently swallowed.
    """
    caplog.set_level(logging.WARNING)
    _serve_secured_details(
        loxone_harness,
        stream_url=intercom_video.url("/jpg/still.jpg"),
        credential="wrong-pair",
    )
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))
    entity = _camera(hass, V1)
    assert await entity.async_camera_image() is None
    entrance = _entity_id(hass, V1)
    rejections = [line for line in _camera_lines(caplog) if line.startswith(f"{entrance}:")]
    assert len([line for line in rejections if "rejected the stored credentials" in line]) == 1

    runtime = mock_config_entry.runtime_data
    loxone_harness.inject(Fault.DROP_TCP)
    await wait_for_connection(runtime.session, ConnectionState.RECONNECTING)
    await wait_for_connection(runtime.session, ConnectionState.CONNECTED)
    await wait_until(_shows(hass, V1, "idle"))  # the fresh session re-read the details

    assert await entity.async_camera_image() is None  # still the wrong pair
    rejections = [line for line in _camera_lines(caplog) if line.startswith(f"{entrance}:")]
    assert len([line for line in rejections if "rejected the stored credentials" in line]) == 2
    assert "wrong-pair" not in "\n".join(_camera_lines(caplog))


async def test_nothing_credential_shaped_leaves_the_entity(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    hass_client: ClientSessionGenerator,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """§3 / ``foundation.md`` §10: no pair, no URL, no host in state, attributes or the platform's own logs (DEBUG)."""
    caplog.set_level(logging.DEBUG)
    _serve_secured_details(
        loxone_harness,
        stream_url=intercom_video.url("/mjpg/video.mjpg").replace("127.0.0.1", "cloudDNS"),
        alert_image="/alert.jpg",
    )
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))
    client = await hass_client()
    await client.get(f"/api/camera_proxy/{_entity_id(hass, V1)}")  # drives the alertImage path too

    state = _state(hass, V1)
    haystack = state.state + repr(state.attributes)
    logged = "\n".join(_camera_lines(caplog))
    for secret in (CAM_USER, CAM_PASS, "cloudDNS", "mjpg", "alert.jpg", str(intercom_video.port), "http"):
        assert secret not in haystack, secret
        assert secret not in logged, secret
    # The wider net: every logger that fired at DEBUG - the library, aiohttp,
    # Home Assistant core - minus the test app's own access log. Socket-debug
    # lines legitimately name ephemeral ports, so this scan's secrets are the
    # credentials themselves: a pair or a Basic token anywhere is the leak.
    others = "\n".join(record.getMessage() for record in caplog.records if record.name != "aiohttp.access")
    for secret in (CAM_USER, CAM_PASS, _BASIC_PAIR):
        assert secret not in others, secret


class _SessionProxy:
    """The real session behind a stand-in of the caller's choosing (§3's session rules as a knob).

    ``swap`` runs inside every ``securedDetails`` call - that is the mid-flight
    replacement §3 names: the reply (good or refused) belongs to the session it
    was sent on and a replaced one must write no state. ``resolve_target=False``
    answers ``target`` as an unresolved pass does, so the parts builder sees the
    library's :class:`LoxoneConnectionError`.
    """

    def __init__(
        self, real: MiniserverClient, *, swap: Callable[[], None] | None = None, resolve_target: bool = True
    ) -> None:
        self._real = real
        self._swap = swap
        self._resolve_target = resolve_target

    def __getattr__(self, name: str) -> Any:
        """Everything the test does not knob-ify is the real session's, teardown included."""
        return getattr(self._real, name)

    @property
    def target(self) -> Target:
        """The dialled target, or the library's refusal when no pass resolved one."""
        if not self._resolve_target:
            message = "no target has been resolved yet; await connect() first"
            raise LoxoneConnectionError(message)
        return self._real.target

    async def secured_details(self, uuid: str) -> Any:
        """Read through the real session, swapping this one out first when told to."""
        if self._swap is not None:
            self._swap()
        return await self._real.secured_details(uuid)


# ------------------------------------------------------- §3/§4 branches (WP-B.30 gate)


async def test_a_stream_that_ends_without_a_byte_has_no_first_frame(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """A stream that opens and EOFs delivered no frame: §4 step 3 answers "no image"."""
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/mjpg/eof.mjpg"))
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    assert await _camera(hass, V1).async_camera_image() is None


async def test_the_first_frame_survives_junk_before_it(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """Bytes without a JPEG before the frame are skipped, not fatal: the frame after them is the still."""
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/mjpg/junk.mjpg"))
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    assert await _camera(hass, V1).async_camera_image() == FRAME_ONE


async def test_a_frameless_flood_past_the_cap_gives_no_first_frame(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The frame reader stops at the cap too: a flood with no frame is refused at the moment it is crossed."""
    monkeypatch.setattr(camera_module, "_MAX_STILL_BYTES", 1024)
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/mjpg/flood.mjpg"))
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    assert await _camera(hass, V1).async_camera_image() is None
    assert intercom_video.paths == ["/mjpg/flood.mjpg"]  # one attempt, no second guess


async def test_a_still_that_dies_mid_body_is_no_image(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """A connection cut during the body is "no image" — §4 never serves a half JPEG."""
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/jpg/truncated.jpg"))
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    assert await _camera(hass, V1).async_camera_image() is None


async def test_a_denied_alert_image_surfaces_once_and_the_order_holds(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """§3/§4: an ``alertImage`` that answers 401 is surfaced once, and the documented order moves to step 3."""
    caplog.set_level(logging.WARNING)
    _serve_secured_details(
        loxone_harness,
        stream_url=intercom_video.url("/mjpg/video.mjpg"),
        alert_image="/denied.jpg",
    )
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    assert await _camera(hass, V1).async_camera_image() == FRAME_ONE  # step 3 still answers
    assert intercom_video.paths == ["/mjpg/video.mjpg", "/denied.jpg"]
    assert len([line for line in _camera_lines(caplog) if "rejected the stored credentials" in line]) == 1


async def test_a_relative_alert_without_a_resolved_host_reads_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """§3/§4: a relative ``alertImage`` with no resolved host resolves to nothing — and asks for nothing."""
    _serve_secured_details(loxone_harness, stream_url="", alert_image="/alert.jpg")
    await _set_up(hass, mock_config_entry, setup_integration)
    camera = _camera(hass, V1)
    await _read_is_over(camera)  # the details must have arrived: an absent alert would pass the guard vacuously
    assert _state(hass, V1).state == STATE_UNAVAILABLE  # an empty streamUrl is no source

    assert await camera._async_alert_image() is None  # noqa: SLF001 - the guard is the unit under test
    assert intercom_video.paths == []  # a placeholder host is never dialed with the stored pair


async def test_a_readded_camera_rereads_exactly_once(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """§3: a camera added again on a live session reads its details again; one read stays in flight."""
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/jpg/still.jpg"))
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))

    def reads() -> list[Any]:
        return [sent for sent in loxone_harness.sent if sent.command.endswith("/securedDetails")]

    camera = _camera(hass, V1)
    assert len(reads()) == 1

    def read_finished() -> bool:
        return camera._task is not None and camera._task.done()  # noqa: SLF001 - the read is over when the wire says

    await wait_until(read_finished)

    camera._schedule_fetch()  # noqa: SLF001 - the in-flight dedup is the unit under test
    camera._schedule_fetch()  # noqa: SLF001 - the second schedule sees the first still running: no second read
    await wait_until(lambda: len(reads()) == 2)
    assert len(reads()) == 2  # the absorbed schedule added no third read

    await camera.async_added_to_hass()  # a re-add on a connected session fetches through line 411's own check
    await wait_until(lambda: len(reads()) == 3)


async def test_a_refusal_from_a_replaced_session_writes_no_state(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """§3: details die with their session — a refusal that arrives after the session was replaced keeps its silence."""
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/jpg/still.jpg"))
    await _set_up(hass, mock_config_entry, setup_integration)
    await wait_until(_shows(hass, V1, "idle"))
    camera, runtime = _camera(hass, V1), mock_config_entry.runtime_data
    real = runtime.session
    await _read_is_over(camera)
    loxone_harness.fake.add_handler(f"jdev/sps/io/{V1}/securedDetails".lower(), lambda command, args, _fake: "junk")

    replacement = cast("MiniserverClient", _SessionProxy(real))
    swap = cast("MiniserverClient", _SessionProxy(real, swap=lambda: setattr(runtime, "session", replacement)))
    runtime.session = swap
    camera._schedule_fetch()  # noqa: SLF001 - the session-identity guard is the unit under test
    await wait_until(lambda: len(_secured_reads(loxone_harness)) == 2)  # the refusal arrived - on a gone session

    assert camera._details is not None  # noqa: SLF001 - the kept details are the witness: nothing was written
    assert _state(hass, V1).state == "idle"  # not "could not be fetched", not unavailable
    assert await camera.async_camera_image() == STILL_JPG


async def test_a_reply_from_a_replaced_session_is_dropped(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """§3: a good reply whose session was replaced mid-flight is never stored — the fresh session reads again."""
    loxone_harness.fake.add_handler(f"jdev/sps/io/{V1}/securedDetails".lower(), lambda command, args, _fake: "junk")
    await _set_up(hass, mock_config_entry, setup_integration)  # the first read is refused, and finishes refused
    camera, runtime = _camera(hass, V1), mock_config_entry.runtime_data
    await _read_is_over(camera)
    real = runtime.session
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/jpg/still.jpg"))

    runtime.session = cast("MiniserverClient", _SessionProxy(real, swap=lambda: setattr(runtime, "session", real)))
    camera._schedule_fetch()  # noqa: SLF001 - the session-identity guard is the unit under test
    await wait_until(lambda: len(_secured_reads(loxone_harness)) == 2)  # the reply arrived - on a gone session

    assert camera._details is None  # noqa: SLF001 - a stored reply would be the defect's witness
    assert _state(hass, V1).state == STATE_UNAVAILABLE
    assert await camera.async_camera_image() is None
    assert intercom_video.paths == []  # nothing was ever stored, so nothing was ever dialed


async def test_details_on_a_targetless_session_still_stream_a_whole_url(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
) -> None:
    """No resolved target is no parts — but a whole stream URL needs no parts: it streams anyway (§2)."""
    loxone_harness.fake.add_handler(f"jdev/sps/io/{V1}/securedDetails".lower(), lambda command, args, _fake: "junk")
    await _set_up(hass, mock_config_entry, setup_integration)  # refused first read: no details yet
    camera, runtime = _camera(hass, V1), mock_config_entry.runtime_data
    await _read_is_over(camera)
    runtime.session = cast("MiniserverClient", _SessionProxy(runtime.session, resolve_target=False))
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/jpg/still.jpg"))

    camera._schedule_fetch()  # noqa: SLF001 - the parts refusal is what this read must swallow
    await wait_until(_shows(hass, V1, "idle"))  # the target's LoxoneError was swallowed, the whole URL kept

    assert await camera.async_camera_image() == STILL_JPG


# ----------------------------------------------------------------------- snapshot


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_every_camera_entity(  # noqa: PLR0913 - the fixture set of one camera test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    intercom_video: _IntercomVideo,
    snapshot: SnapshotAssertion,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Registry entry and state of every camera this house builds, both generations live."""
    # HA core stamps every camera state with a SystemRandom token; pin the
    # generator to one constant so the snapshot is byte-stable and no
    # high-entropy hex lands in a fixture (the token is HA's, not ours).
    monkeypatch.setattr(camera_entity, "_RND", SimpleNamespace(getrandbits=lambda _bits: 0))
    _serve_secured_details(loxone_harness, stream_url=intercom_video.url("/jpg/still.jpg"))
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(V2_ADDRESS, intercom_video.host)
    loxone_harness.push(V2_DEVICE_STATE, 1.0)
    await wait_until(_shows(hass, V1, "idle"))
    await wait_until(_attribute_shows(hass, V2, ATTR_DEVICE_STATE, "ok"))

    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)


@pytest.mark.parametrize(
    "alert", ["http://elsewhere.example/image", "//camera.example:8080/image", "https://camera.example/image"]
)
async def test_alert_must_share_stream_origin(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
    alert: str,
) -> None:
    """A credentialed camera cannot direct the fallback request to a second origin."""
    stream = "http://camera.example/live"
    video = {"streamUrl": stream, "alertImage": alert, "user": CAM_USER, "pass": CAM_PASS}
    fake = FakeClient(serial=FAKE_SERIAL, structure=loxapp3_with("B.22"), secured_details={V1: {"videoInfo": video}})
    entry = MockConfigEntry(domain=DOMAIN, unique_id=FAKE_SERIAL, data=DATA)
    with probe_reply(FAKE_SERIAL), patch.object(sessions, "MiniserverClient", return_value=fake):
        await _set_up(hass, entry, setup_integration)
        await wait_until(_shows(hass, V1, "idle"))
        aioclient_mock.get(stream, status=404)
        aioclient_mock.get(urljoin(stream, alert), status=404)
        with pytest.raises(HomeAssistantError):
            await async_get_image(hass, _entity_id(hass, V1))
    assert [str(call[1]) for call in aioclient_mock.mock_calls] == [stream]


async def test_v1_stream_with_credentials_keeps_its_origin(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """An embedded login still resolves, without following a still to a second host."""
    stream = f"http://{CAM_USER}:{CAM_PASS}@camera.example/live"
    video = {"streamUrl": stream, "alertImage": "//elsewhere.example/image", "user": CAM_USER, "pass": CAM_PASS}
    fake = FakeClient(serial=FAKE_SERIAL, structure=loxapp3_with("B.22"), secured_details={V1: {"videoInfo": video}})
    entry = MockConfigEntry(domain=DOMAIN, unique_id=FAKE_SERIAL, data=DATA)
    with probe_reply(FAKE_SERIAL), patch.object(sessions, "MiniserverClient", return_value=fake):
        await _set_up(hass, entry, setup_integration)
        await hass.async_block_till_done()
        assert _state(hass, V1).state == "idle"
        aioclient_mock.get(stream, status=404)
        aioclient_mock.get(urljoin(stream, video["alertImage"]), content=ALERT_JPG)
        with pytest.raises(HomeAssistantError):
            await async_get_image(hass, _entity_id(hass, V1))
    assert [call[1].host for call in aioclient_mock.mock_calls] == ["camera.example"]


@pytest.mark.parametrize(
    ("alert", "expected_image", "outcome", "expected_paths"),
    [
        pytest.param(
            "/image.jpg",
            ALERT_JPG,
            nullcontext(),
            ("/gone", "/image.jpg"),
            id="same-origin-relative",
        ),
    ],
)
async def test_v1_stream_with_credentials_keeps_a_same_origin_alert(  # noqa: PLR0913 - fixtures and parameters
    hass: HomeAssistant,
    intercom_video: _IntercomVideo,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
    alert: str,
    expected_image: bytes | None,
    outcome: AbstractContextManager[object],
    expected_paths: tuple[str, ...],
) -> None:
    """A relative alert image on a stream URL with a login stays on the stream's origin and is fetched."""
    stream = f"http://{CAM_USER}:{CAM_PASS}@{intercom_video.host}/gone"
    video = {"streamUrl": stream, "alertImage": alert, "user": CAM_USER, "pass": CAM_PASS}
    fake = FakeClient(serial=FAKE_SERIAL, structure=loxapp3_with("B.22"), secured_details={V1: {"videoInfo": video}})
    entry = MockConfigEntry(domain=DOMAIN, unique_id=FAKE_SERIAL, data=DATA)
    with probe_reply(FAKE_SERIAL), patch.object(sessions, "MiniserverClient", return_value=fake):
        await _set_up(hass, entry, setup_integration)
        await hass.async_block_till_done()
        assert _state(hass, V1).state == "idle"
        image = None
        with outcome:
            image = await async_get_image(hass, _entity_id(hass, V1))
        assert (image.content if image is not None else None) == expected_image
    assert tuple(intercom_video.paths) == expected_paths


async def test_v2_address_validation(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """Only plain authorities and path segments can precede the fixed video path."""
    fake = FakeClient(serial=FAKE_SERIAL, structure=loxapp3_with("B.22"))
    entry = MockConfigEntry(domain=DOMAIN, unique_id=FAKE_SERIAL, data=DATA)
    with probe_reply(FAKE_SERIAL), patch.object(sessions, "MiniserverClient", return_value=fake):
        await _set_up(hass, entry, setup_integration)
        for address in ("camera.example", "camera.example:8080/split"):
            stream = IntercomV2.stream_url_from_address(address)
            aioclient_mock.get(stream, status=404)
            fake.push(V2_ADDRESS, address + "/")
            await hass.async_block_till_done()
            assert _state(hass, V2).state == "idle"
            with pytest.raises(HomeAssistantError):
                await async_get_image(hass, _entity_id(hass, V2))
            assert str(aioclient_mock.mock_calls[-1][1]) == stream
        for rejected in (
            "/path",
            "name@host",
            "host?query",
            "host#fragment",
            "bad host",
            r"host\path",
            "http://host",
            "host/.",
            "host/..",
            "host/%2f",
            "host//",
            "host:invalid",
            ":8080",
        ):
            fake.push(V2_ADDRESS, rejected)
            await hass.async_block_till_done()
            assert _state(hass, V2).state == STATE_UNAVAILABLE
    assert len(aioclient_mock.mock_calls) == 2
