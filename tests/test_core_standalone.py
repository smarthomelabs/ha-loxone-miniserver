"""The core-bound tree loads and sets an entry up on its own (WP-P.20, review P.20 item 1).

``integration/loxone_miniserver/`` is what a Home Assistant core PR contains;
core has no takeover and no ``compat`` package (owner decision D-1). The AST
boundary check (``test_core_boundary.py``) says which imports couple the two
trees; this test runs the tree: it copies **only** the core-bound files into a
temporary ``custom_components/loxone_miniserver``, starts a separate pytest
process whose import path holds that copy and nothing of this repository, and
sets one entry up there against the fake Miniserver (the copy's manifest gains a
``version``, which Home Assistant requires of a custom integration only) - the real ``hass``
fixture, the real config-entry setup, every platform forwarded. The child
asserts the entry is ``LOADED``, entities exist, and no
``custom_components.loxone_miniserver.compat`` module was ever imported.

Until P.20b moves the last couplings into overlay replacement files
(``stale.py``, ``scene.py`` and ``platform_setup.py`` import the takeover gate
and the mood-list judgement at module load, ``entity.py`` the legacy
attributes) the child fails with ``ModuleNotFoundError`` for ``compat``: the
test is a strict ``xfail`` on exactly that error (:class:`CoreTreeNeedsOverlayError`)
and any other failure fails it. When P.20b lands the child passes, the strict
``xfail`` turns into a failure, and the marker must go - the proof becomes a
plain passing test.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Final

import pytest

REPO_ROOT: Final = Path(__file__).resolve().parents[1]
CORE: Final = REPO_ROOT / "integration" / "loxone_miniserver"
STRUCTURE: Final = REPO_ROOT / "tests" / "fixtures" / "LoxAPP3.json"
#: What the child prints when the core tree still reaches for the overlay.
MISSING_OVERLAY: Final = "No module named 'custom_components.loxone_miniserver.compat'"

_CHILD_INI: Final = """\
[pytest]
asyncio_mode = auto
asyncio_default_fixture_loop_scope = function
addopts = -p no:aioloxone -p no:respx -p no:cacheprovider
"""

_CHILD_TEST: Final = '''\
"""Set one entry up from the core-bound tree alone (written by tests/test_core_standalone.py)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from aioloxone.testing import FakeMiniserverConfig, run_harness
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pytest_homeassistant.common import MockConfigEntry
from yarl import URL

pytest_plugins = ["aioloxone.testing.pytest_plugin"]

PACKAGE = "custom_components.loxone_miniserver"


def _initial_states(document):
    states = dict.fromkeys(document.get("globalStates", {}).values(), 0.0)
    for control in document.get("controls", {}).values():
        for name, uuid in control.get("states", {}).items():
            states[uuid] = "" if name in {"textAndIcon", "text"} else 0.0
    return states


async def test_core_tree_sets_an_entry_up(hass, enable_custom_integrations, socket_enabled):
    from custom_components.loxone_miniserver import const

    assert Path(const.__file__).parent == Path(__file__).parent / "custom_components" / "loxone_miniserver"
    document = json.loads(Path(STRUCTURE).read_text(encoding="utf-8"))
    config = FakeMiniserverConfig(
        structure=document,
        states=_initial_states(document),
        username="test",
        credential="test",
        serial="504F94000001",
        device_name=document["msInfo"]["msName"],
    )
    async with run_harness(client_session=async_get_clientsession(hass), config=config) as harness:
        url = URL(harness.fake.url)
        entry = MockConfigEntry(
            domain=const.DOMAIN,
            title=config.device_name,
            data={
                const.CONF_HOST: url.host,
                const.CONF_PORT: url.port,
                const.CONF_USERNAME: "test",
                const.CONF_PASSWORD: "test",
                const.CONF_SSL: False,
            },
            version=const.CONFIG_ENTRY_VERSION,
            minor_version=const.CONFIG_ENTRY_MINOR_VERSION,
            unique_id=config.serial,
        )
        entry.add_to_hass(hass)
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED, entry.reason
        assert [e for e in hass.states.async_entity_ids() if e.startswith("light.")]
        assert not [name for name in sys.modules if name.startswith(f"{PACKAGE}.compat")]
        assert not [name for name in sys.modules if name.startswith(f"{PACKAGE}._core")]
        assert await hass.config_entries.async_unload(entry.entry_id)
'''


class CoreTreeNeedsOverlayError(AssertionError):
    """The core-bound tree failed only because a module still imports the overlay's ``compat`` (P.20b)."""


def _child_root(tmp_path: Path) -> Path:
    """A directory holding the core-bound package as ``custom_components/loxone_miniserver`` and one test."""
    root = tmp_path / "standalone"
    package = root / "custom_components" / "loxone_miniserver"
    shutil.copytree(CORE, package, ignore=shutil.ignore_patterns("__pycache__"))
    # The one change: Home Assistant refuses to load a *custom* integration whose
    # manifest has no ``version``, and a core manifest has none (hassfest).
    manifest_path = package / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert "version" not in manifest
    manifest_path.write_text(json.dumps({**manifest, "version": "0.0.0"}), encoding="utf-8")
    (root / "pytest.ini").write_text(_CHILD_INI, encoding="utf-8")
    test = _CHILD_TEST.replace("Path(STRUCTURE)", f"Path({str(STRUCTURE)!r})")
    (root / "test_core_alone.py").write_text(textwrap.dedent(test), encoding="utf-8")
    return root


@pytest.mark.slow
@pytest.mark.xfail(
    raises=CoreTreeNeedsOverlayError,
    strict=True,
    reason="P.20b: stale.py, scene.py, platform_setup.py and entity.py still import compat",
)
def test_the_core_bound_tree_sets_an_entry_up_without_the_overlay(tmp_path: Path) -> None:
    """A separate process with only the core-bound files on its path loads and sets up an entry."""
    root = _child_root(tmp_path)
    assert not (root / "custom_components" / "loxone_miniserver" / "compat").exists()
    env = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "COV_CORE_SOURCE"}}
    env["PYTHONPATH"] = str(root)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-c", str(root / "pytest.ini"), "--rootdir", str(root), str(root)],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
    )
    output = result.stdout + result.stderr
    if result.returncode != 0 and MISSING_OVERLAY in output:
        raise CoreTreeNeedsOverlayError(output[-4000:])
    assert result.returncode == 0, output[-4000:]
    assert "1 passed" in output
