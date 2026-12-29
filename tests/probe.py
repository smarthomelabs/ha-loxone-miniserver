"""Socket-free API-key probe responses for the library's in-memory client."""

from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING
from unittest.mock import patch

from aioloxone import ApiKeyInfo
from aioloxone.testing.device import FAKE_FIRMWARE_VERSION
from aioloxone.transport import HttpApi
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_SSL, CONF_USERNAME
from tests.conftest import FAKE_PASSWORD, FAKE_USERNAME
from yarl import URL

if TYPE_CHECKING:
    from collections.abc import Iterator

HOST = "device.example"
DATA = {CONF_HOST: HOST, CONF_PORT: 80, CONF_SSL: False, CONF_USERNAME: FAKE_USERNAME, CONF_PASSWORD: FAKE_PASSWORD}


@contextmanager
def probe_reply(serial: str) -> Iterator[None]:
    """Answer on the requested origin with a synthetic serial."""

    async def answer(api: HttpApi) -> tuple[ApiKeyInfo, str]:
        target = api.target
        final = URL.build(scheme=target.scheme, host=target.host, port=target.port)
        return ApiKeyInfo(serial=serial, version=FAKE_FIRMWARE_VERSION), str(final)

    with patch.object(HttpApi, "probe_api_key", answer):
        yield
