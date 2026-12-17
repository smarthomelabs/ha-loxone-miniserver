"""Core pull request 1's files load and set an entry up with a switch on their own (WP-P.21r, P.23a).

Core plan section 3 row 1 is the first Home Assistant core pull request: setup
and unload, the user step, the entity base, the registry and planner, devices,
unique ids, commands and ``switch``. The P.21 exporter found that its files
imported 27 modules of later pull requests; the rows since cut those imports
into ``# feature:`` seams, and WP P.23a took the last two seam modules
(``features.py``, ``extension.py``) out of the row entirely. This test is the
proof that the result works: it writes the exporter's **own PR 1 output** into
a temporary ``custom_components/loxone_miniserver`` (raw source would not prove
anything — the cuts live in the export) and runs a separate pytest process
against that copy and the fake Miniserver: the real ``hass`` fixture, the real
config-entry setup, one ``switch.turn_on`` action call and the ``on`` command
the fake received for it.

The child also asserts what PR 1 must not carry: no package module outside the
file set was imported, the domain has no actions and the flow offers no options.
The file set is the plan's row 1 and nothing else.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Final

import pytest
from tests.core_export_helpers import REPO_ROOT, load_script
from tests.test_core_standalone import STRUCTURE

exporter = load_script("export_core")

#: Core plan section 3 row 1 (module files); PR 1 ships no seam module (P.23a).
PR1_MODULES: Final = (
    "__init__",
    "commands",
    "config_flow",
    "const",
    "devices",
    "entity",
    "entry",
    "exceptions",
    "platform_setup",
    "registry",
    "runtime",
    "serial",
    "switch",
    "unique_ids",
)
PR1_FILES: Final = (
    *(f"{name}.py" for name in PR1_MODULES),
    "manifest.json",
    "strings.json",
    "quality_scale.yaml",
)


_CHILD_INI: Final = """\
[pytest]
asyncio_mode = auto
asyncio_default_fixture_loop_scope = function
addopts = -p no:aioloxone -p no:respx -p no:cacheprovider
"""

_CHILD_TEST: Final = '''\
"""Set one entry up from core pull request 1's files alone (written by tests/test_core_pr1.py)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from aioloxone.testing import FakeMiniserverConfig, run_harness
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_SSL, CONF_USERNAME
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pytest_homeassistant.common import MockConfigEntry
from yarl import URL

pytest_plugins = ["aioloxone.testing.pytest_plugin"]

PACKAGE = "custom_components.loxone_miniserver"
SHIPPED = set(MODULES)


def _initial_states(document):
    states = dict.fromkeys(document.get("globalStates", {}).values(), 0.0)
    for control in document.get("controls", {}).values():
        for name, uuid in control.get("states", {}).items():
            states[uuid] = "" if name in {"textAndIcon", "text"} else 0.0
    return states


async def test_pr1_sets_an_entry_up_with_a_switch(hass, enable_custom_integrations, socket_enabled):
    from custom_components.loxone_miniserver import config_flow, const

    assert Path(const.__file__).parent == Path(__file__).parent / "custom_components" / "loxone_miniserver"
    assert const.PLATFORMS == ("switch",)
    # FEATURES ships with row 8, its first reader (review P.23a M2): PR 1 has no tuple at all.
    assert not hasattr(const, "FEATURES")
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
                CONF_HOST: url.host,
                CONF_PORT: url.port,
                CONF_USERNAME: "test",
                CONF_PASSWORD: "test",
                CONF_SSL: False,
            },
            version=const.CONFIG_ENTRY_VERSION,
            minor_version=const.CONFIG_ENTRY_MINOR_VERSION,
            unique_id=config.serial,
        )
        entry.add_to_hass(hass)
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED, entry.reason

        entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        assert {item.domain for item in entities} == {"switch"}
        switch = entities[0]
        await hass.services.async_call("switch", "turn_on", {"entity_id": switch.entity_id}, blocking=True)
        # the observed write: the fake received the ``on`` command addressed to that
        # control (review P.21r item 5: asserting only that the call returned
        # observes nothing of the write). The child carries no echo rule and asserts
        # no HA state, so this observes the command received, not a switch state
        assert f"jdev/sps/io/{switch.unique_id}/on" in [sent.command for sent in harness.sent]

        assert hass.services.async_services_for_domain(const.DOMAIN) == {}
        # PR 1 exports no options/subentry hooks: the base ConfigFlow answers
        # (no options flow, no subentry types) and nothing was registered.
        assert not config_flow.LoxoneConfigFlow.async_supports_options_flow(entry)
        assert config_flow.LoxoneConfigFlow.async_get_supported_subentry_types(entry) == {}
        loaded = {name.removeprefix(PACKAGE + ".") for name in sys.modules if name.startswith(PACKAGE + ".")}
        assert loaded <= SHIPPED, sorted(loaded - SHIPPED)
        assert await hass.config_entries.async_unload(entry.entry_id)
'''


def _child_root(tmp_path: Path) -> Path:
    """A directory holding PR 1's exported files as ``custom_components/loxone_miniserver`` and one test.

    The files are :func:`exporter.build_export`'s own PR 1 output (WP P.23a):
    the seam cuts are ``# feature:`` markers now, so the raw source imports
    modules of later rows by design; only the export shows what core ships.
    """
    root = tmp_path / "pr1"
    package = root / "custom_components" / "loxone_miniserver"
    package.mkdir(parents=True)
    for name, blob in exporter.build_export(REPO_ROOT, 1).component.items():
        (package / name).write_bytes(blob)
    # Home Assistant refuses a *custom* integration whose manifest has no ``version``.
    manifest_path = package / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_path.write_text(json.dumps({**manifest, "version": "0.0.0"}), encoding="utf-8")
    (root / "pytest.ini").write_text(_CHILD_INI, encoding="utf-8")
    test = _CHILD_TEST.replace("Path(STRUCTURE)", f"Path({str(STRUCTURE)!r})").replace(
        "set(MODULES)", repr(set(PR1_MODULES))
    )
    (root / "test_pr1_alone.py").write_text(textwrap.dedent(test), encoding="utf-8")
    return root


@pytest.mark.slow
def test_core_pr1_files_set_an_entry_up_with_a_switch(tmp_path: Path) -> None:
    """A separate process with only PR 1's files on its path sets up an entry, a switch and nothing else."""
    root = _child_root(tmp_path)
    shipped = {path.name for path in (root / "custom_components" / "loxone_miniserver").iterdir()}
    assert shipped == set(PR1_FILES)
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
    assert result.returncode == 0, output[-4000:]
    assert "1 passed" in output
