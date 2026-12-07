"""Core pull request 1's files load and set an entry up with a switch on their own (WP-P.21r).

Core plan section 3 row 1 is the first Home Assistant core pull request: setup and
unload, the user step, the entity base, the registry and planner, devices, unique
ids, commands and ``switch``. The P.21 exporter found that its files imported 27
modules of later pull requests; WP-P.21r cut those imports into seams
(``registry.py`` reads ``const.PLATFORMS``, every later module joins through
``features.py`` and ``const.FEATURES``). This test is the proof that the seams
hold: it copies **only** :data:`PR1_FILES` into a temporary
``custom_components/loxone_miniserver``, cuts the two registration tuples in
``const.py`` down to the modules that are there (:func:`cut_registrations`, the
one edit an export of a partial file set needs), and runs a separate pytest
process against that copy and the fake Miniserver: the real ``hass`` fixture, the
real config-entry setup, one ``switch.turn_on`` action call and the ``on``
command the fake received for it.

The child also asserts what PR 1 must not carry: no package module outside the
file set was imported, the domain has no actions and the flow offers no options.
The file set is the plan's row plus the helpers the row's setup needs
(``entry.py``, ``extension.py`` and ``features.py``), the same list the P.21 export
map gives row 1 with ``features.py`` added.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Final

import pytest
from tests.test_core_standalone import CORE, STRUCTURE

#: Core plan section 3 row 1 (module files), plus ``features.py`` (WP-P.21r).
PR1_MODULES: Final = (
    "__init__",
    "commands",
    "config_flow",
    "const",
    "devices",
    "entity",
    "entry",
    "exceptions",
    "extension",
    "features",
    "platform_setup",
    "registry",
    "runtime",
    "serial",
    "switch",
    "unique_ids",
)
PR1_FILES: Final = (*(f"{name}.py" for name in PR1_MODULES), "manifest.json", "strings.json", "icons.json")

_REGISTRATION = re.compile(
    r"^(?P<name>PLATFORMS|FEATURES): Final\[[^\n]*\] = \(\n(?P<body>.*?)^\)\n", re.MULTILINE | re.DOTALL
)
_PLATFORM_LINE = re.compile(r"ha_const\.Platform\.(?P<member>[A-Z_]+),")
_FEATURE_LINE = re.compile(r'"(?P<module>[a-z_]+)",')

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
    from custom_components.loxone_miniserver import config_flow, const, features

    assert Path(const.__file__).parent == Path(__file__).parent / "custom_components" / "loxone_miniserver"
    assert const.PLATFORMS == ("switch",)
    assert const.FEATURES == ()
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
        assert not config_flow.LoxoneConfigFlow.async_supports_options_flow(entry)
        assert config_flow.LoxoneConfigFlow.async_get_supported_subentry_types(entry) == {}
        assert features.features() == ()
        loaded = {name.removeprefix(PACKAGE + ".") for name in sys.modules if name.startswith(PACKAGE + ".")}
        assert loaded <= SHIPPED, sorted(loaded - SHIPPED)
        assert await hass.config_entries.async_unload(entry.entry_id)
'''


def cut_registrations(const_source: str, modules: set[str]) -> str:
    """Keep only the ``const.PLATFORMS`` and ``const.FEATURES`` lines whose module is in ``modules``.

    The one edit an export of a partial file set makes (WP-P.21r): a platform's or
    feature's line in ``const.py`` is its whole registration, so a pull request that
    does not carry the module does not carry the line. A tuple that matches nothing
    is an error, never a silent pass.
    """
    seen: set[str] = set()

    def keep(match: re.Match[str]) -> str:
        seen.add(match["name"])
        line = _PLATFORM_LINE if match["name"] == "PLATFORMS" else _FEATURE_LINE
        body = []
        for row in match["body"].splitlines(keepends=True):
            found = line.search(row)
            assert found is not None, f"unexpected line in const.{match['name']}: {row!r}"
            if next(iter(found.groupdict().values())).lower() in modules:
                body.append(row)
        head = match.group(0).split("\n", 1)[0]
        return f"{head}\n{''.join(body)})\n"

    cut = _REGISTRATION.sub(keep, const_source)
    assert seen == {"PLATFORMS", "FEATURES"}, seen
    return cut


def _child_root(tmp_path: Path) -> Path:
    """A directory holding PR 1's files as ``custom_components/loxone_miniserver`` and one test."""
    root = tmp_path / "pr1"
    package = root / "custom_components" / "loxone_miniserver"
    package.mkdir(parents=True)
    for name in PR1_FILES:
        shutil.copyfile(CORE / name, package / name)
    const = package / "const.py"
    const.write_text(cut_registrations(const.read_text(encoding="utf-8"), set(PR1_MODULES)), encoding="utf-8")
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


def test_cut_registrations_keeps_only_the_shipped_modules() -> None:
    """The cut keeps the switch line and drops every feature; the full tree's lists are untouched on disk."""
    source = (CORE / "const.py").read_text(encoding="utf-8")
    cut = cut_registrations(source, set(PR1_MODULES))

    full, kept = namespace_of(source), namespace_of(cut)
    assert len(full["PLATFORMS"]) > 1
    assert full["FEATURES"]
    assert kept == {"PLATFORMS": ("switch",), "FEATURES": ()}
    assert len(cut.splitlines()) == len(source.splitlines()) - (len(full["PLATFORMS"]) - 1) - len(full["FEATURES"])


def namespace_of(source: str) -> dict[str, tuple[object, ...]]:
    """Execute a ``const.py`` source and return its two registration tuples."""
    namespace: dict[str, object] = {}
    exec(compile(source, "const.py", "exec"), namespace)  # noqa: S102 - our own const.py
    platforms, listed = namespace["PLATFORMS"], namespace["FEATURES"]
    assert isinstance(platforms, tuple)
    assert isinstance(listed, tuple)
    return {"PLATFORMS": platforms, "FEATURES": listed}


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
