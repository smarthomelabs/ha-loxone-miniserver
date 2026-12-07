# Development

Commands from the prompts README §4.6; `AGENTS.md` is the rulebook, the
skills in `.agents/skills/` are the detail.

## Setup

```bash
uv sync --frozen               # creates .venv from uv.lock as committed (aioloxone from ../aioloxone, editable); plain `uv sync` can rewrite the protected uv.lock - a path dependency records the library's dev-group metadata there, and main carries more than when the lock was cut
uv run --frozen prek install          # hooks: ruff, ruff-format, gitleaks, mypy, protected files, agent files, pytest-fast; generated files are checked in that subset (test_bootstrap.py::test_generated_files_are_current), not by a hook
```

Requires Python >= 3.14.2 (Home Assistant 2026.10/2026.11 declare that
floor) and `uv`. This repository is **not** a distributable Python package:
`pyproject.toml` has no `[build-system]`, the integration ships as a zip
built by `.github/workflows/release.yml`.

`aioloxone` resolves as `../aioloxone` (editable), relative to the project
root. For the main checkouts `~/github/ha-loxone-miniserver` and
`~/github/aioloxone` that is right as-is. In a worktree, use **one parent
directory per package** so `../aioloxone` is a fresh detached worktree of
the library's `main` — the shared library checkout may sit on a WIP branch
(finding I-5), and the old link-into-`~/github/wt`-and-relock recipe kept
stale trees silently and rewrote two protected files in every worktree
(J-3, J-4, superseded here):

```bash
P=~/github/wt/<WP>                                                    # e.g. ~/github/wt/B.6
git -C ~/github/ha-loxone-miniserver worktree add "$P/ha-loxone-miniserver" -b wp/<WP>-<slug> main
git -C ~/github/aioloxone worktree add --detach "$P/aioloxone" main   # fresh main, detached; never the shared checkout
cd "$P/ha-loxone-miniserver"
uv sync --frozen && scripts/check-aioloxone-ref.sh                    # step 0: nothing is rewritten; the pin is proven
```

Nothing needs a relock for this to work — `uv sync --frozen` is the whole
setup, and every `uv` command here carries `--frozen`: plain `uv sync` and
plain `uv run <cmd>` **silently rewrite the protected `uv.lock`** while the
library's dev-group metadata drifts ahead of the committed lock (finding
J-3; the refresh is the `uv lock` step of the WP-I.2 switch-over in "Test
toolchain"). If a bare `uv`
command slipped through, `git restore uv.lock` before anything commits.

`scripts/check-aioloxone-ref.sh` proves the checkout the tests import is at
the tip of the expected ref (default `main`, override with
`AIOLOXONE_EXPECTED_REF`); it names both SHAs and exits non-zero when they
differ. It is step 0 of every run card that depends on merged library work
(e.g. `docs/rework/queue/RUN-B.3.md`); `--path ../aioloxone` covers a
`PYTHONPATH` floor run, where nothing installed resolves the import
("Local Home Assistant venvs"). CI does not use it — CI checks the
library out itself (`env.AIOLOXONE_REF`).

Teardown after the owner merges:

```bash
git -C ~/github/ha-loxone-miniserver worktree remove "$P/ha-loxone-miniserver"
git -C ~/github/aioloxone worktree remove "$P/aioloxone"
rmdir "$P"
```

`scripts/link-aioloxone.sh` stays for layouts that cannot carry a sibling
library worktree — its retarget is a local-only rewrite that must never be
committed (see the script's own message). The old persistent links
`~/github/wt/aioloxone` and `~/github/wt/aioloxone-main` (J-4: a WIP branch
and a tree 196 commits behind, kept silently) are retired: repairing or
deleting them is a one-time owner call on the owner's machine; nothing in
the documented flow uses them any more.

## Repository layout: core-bound tree, custom overlay, generated build

Since WP-P.19 (core plan §1.1) the integration has three trees:

| Path | What | Edited by hand |
|---|---|---|
| `integration/loxone_miniserver/` | core-bound: exactly the files a Home Assistant core PR contains, relative imports only | yes |
| `custom/overlay/` | custom-only: `compat/` (`compat/takeover/` with the `loxone.*` shims, `compat/legacy_attributes.py`), the replacement files (`config_flow.py`, `options_flow.py`; P.20 continues), `strings.json` (generated: the custom-only texts), `translations/`, `brand/`, the custom manifest keys | yes |
| `custom_components/loxone_miniserver/` | the HACS build = core tree + overlay, committed because HACS installs from the repository | **never** |

`scripts/build_custom.py` writes the third from the first two; run it after every
edit (`scripts/build_strings.py` runs it for you after a strings build):

```bash
uv run --frozen python scripts/build_custom.py          # regenerate custom_components/
uv run --frozen python scripts/build_custom.py --check  # exit 1 on a missing, stale or extra file
```

Rules: a file in only one tree is copied as is. `custom/overlay/manifest.json` holds
only the custom keys (`version`, `issue_tracker`, the GitHub `documentation`); they
are merged over the core manifest in hassfest's order. An overlay `.py` with the
same path as a core `.py` replaces it, and the core module is copied to
`_core/<path>` with one more leading dot on its relative imports (and a ruff
`TID252` exemption as its first line), so the overlay version can import and
wrap it (`from ._core.config_flow import LoxoneConfigFlow`). A core module that
imports a name from a replaced module gets the overlay version in the custom
build, so the overlay re-exports what such imports take; a test that patches a
global the core code reads patches `_core.<module>`. `custom/overlay/strings.json`
(the custom-only texts) is deep-merged onto the core `strings.json`; a key both
define stops the build, as does any other collision.

Two tests hold the layout: `tests/test_custom_build.py` fails when the committed
`custom_components/` differs from its sources, and `tests/test_core_boundary.py`
fails when a core-bound file imports the overlay (`compat`) or imports itself
absolutely. The coupling that exists today is an allow-list in that test; P.20
moves each line into an overlay replacement file and deletes it (WP-P.20a took
the flows' lines; `docs/rework/reports/WP-P.20.md` lists what is left).

Tests, coverage (`--cov=custom_components/loxone_miniserver`), mypy, the
`gen_*` scripts, the release zip, hassfest and the HACS action all keep reading
the generated tree, so what is tested is what ships.

## Everyday commands

```bash
uv run --frozen pytest -q                              # full suite + coverage (real hass fixture, fake Miniserver)
uv run --frozen pytest tests/test_x.py -x -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy                                   # strict, configured in pyproject
uv run --frozen python scripts/build_strings.py        # regenerate translations/icons from strings/ + icons/
uv run --frozen python scripts/build_custom.py         # regenerate custom_components/ from integration/ + custom/overlay/
uv run --frozen python scripts/build_strings.py --check
uv run --frozen prek run --all-files
uv run --frozen python scripts/sync-agent-files.py     # after editing AGENTS.md
```

The suite runs on Home Assistant's own `pytest-homeassistant` plugin;
`pytest-homeassistant-custom-component` is never installed (R2 §3: two
competing `hass` fixtures) - see "Test toolchain", whose switch-over patches
are still pending, so the committed lock still carries the old plugin.

Tests use the real `hass` fixture and call services with
`hass.services.async_call(..., blocking=True)`; only the Miniserver is
faked (`aioloxone.testing`). Every new test is proved non-vacuous
(`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` or the manual
reintroduce-fail-restore dance; the proof goes into the commit body).

### Fake Miniserver in tests

`fake_miniserver` and `fake_miniserver_factory` are the library's, registered
**once**: `tests/conftest.py` carries
`pytest_plugins = ["aioloxone.testing.pytest_plugin"]` and the pytest addopts
carry `-p no:aioloxone`, because aioloxone also ships the plugin as a `pytest11`
entry point — without that flag the installed library registers it a second time
and pytest aborts with "Plugin already registered under a different name";
without `pytest_plugins` the fixtures are simply missing on the PYTHONPATH floor
runner, where nothing is installed. Never add a second registration (no
`-p aioloxone...` on a command line, no copy of the fixtures here).

The fake is a real HTTP + websocket server on an ephemeral `127.0.0.1` port, so
it cannot start under the test plugin, which blocks `socket.socket` for every
test (the same policy in both the old phcc and core's plugin):
`tests/conftest.py` splices pytest-socket's `socket_enabled` in *before* the fake
fixtures, for tests that request one and for no other test. That re-enables
socket *creation* only — the `connect` guard the plugin installed with
`socket_allow_hosts(["127.0.0.1"])` stays, so a `connect` anywhere else still
fails immediately. `tests/test_harness_wiring.py` pins all of this. The splice
also covers this suite's `loxone_harness` and `loxone_harness_factory`.

### Test harness

`tests/conftest.py` (WP-B.3) is the harness every platform test uses. The fake,
its steering and its faults are the library's (`aioloxone.testing`, owner
decision N2); the fixtures here only bind the kit to the fixture house and load
the integration on the real `hass`. Later WPs add fixtures in their own
`tests/<area>/conftest.py` and never redefine a kit fixture name
(`miniserver_harness`, `fake_miniserver`, `fake_miniserver_config`,
`fake_miniserver_factory`; library `testing.md` §8.4).

| Fixture | What it gives |
|---|---|
| `loxapp3` | `tests/fixtures/LoxAPP3.json` (synthetic, frozen; serial `504F94000001`), a deep copy the test may edit |
| `loxapp3_with(*overlays, uuid_shift=0)` | the house plus `tests/fixtures/controls/<name>.json` files or dicts deep-merged into `controls`; `uuid_shift` moves the uuid family for a second, disjoint Miniserver |
| `loxone_fake_config_factory(document=None, **knobs)` | the kit's `FakeMiniserverConfig` for a structure, with the synthetic identity (`test`/`test`, the serial); knobs such as `firmware_version`, `token_ttl` win |
| `loxone_fake_config` | the config `loxone_harness` starts with; override it in a test module to steer one device |
| `loxone_harness` | the kit's `MiniserverHarness` from `run_harness`, bound to the house: `harness.fake`, `push`/`push_text`, `sent`, `inject(Fault.…)`, `clear_faults()`, `fake.add_handler(prefix, fn)` |
| `loxone_harness_factory` | `await factory(config)` starts one more harness (a second Miniserver); request it before `setup_integration` |
| `loxone_entry_factory(harness, **data)` | a `MockConfigEntry` pointing at that harness's fake, unique id = serial |
| `mock_config_entry` | that entry for `loxone_harness` |
| `setup_integration(hass, entry, *, platforms=None)` | adds and sets up the entry, asserts `LOADED` and the session `CONNECTED`; `platforms=[Platform.X]` patches `PLATFORMS` (R2 §3); unloads on teardown |

`loxone_harness` is deliberately **not set up**: the client under test is the
integration's own session (`entry.runtime_data.session`, on Home Assistant's
aiohttp session). The kit's `miniserver_harness` always connects the kit's own
client too, which would add a second login to `harness.sent` and to the fake's
connection count; this is reported to the library as a gap (WP-B.3 report).
`tests/helpers.py` holds the Home Assistant-side waits (`wait_for_connection`,
`wait_until`) and `install_probe_platform`.

```python
async def test_switch_sends_on(hass, mock_config_entry, setup_integration, loxone_harness) -> None:
    await setup_integration(hass, mock_config_entry, platforms=[Platform.SWITCH])
    loxone_harness.push(SWITCH_ACTIVE_UUID, 1.0)                  # the Miniserver reports a state
    await hass.async_block_till_done()
    assert hass.states.get("switch.hall").state == "on"
    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.hall"}, blocking=True)
    assert loxone_harness.sent[-1].command.endswith("/off")       # what went over the wire
    # and never the state: that arrives from the Miniserver, not from this call (hard rule 7)
    loxone_harness.inject(Fault.DROP_TCP)                          # availability: wait_for_connection(...)
```

`forward_importable_platforms` (autouse) forwards every platform except
`camera`: Home Assistant's camera component imports `stream`, which needs
`numpy` and `av`, and the test venv carries no component requirements (adding
them is an owner decision; WP-B.5 report). `setup_integration(platforms=…)`
narrows it further.

## Adding a control type

Every platform package is "data plus a thin entity class" (WP-B.5). The
machinery — `registry.py`, `entity.py`, `commands.py`, `devices.py`,
`unique_ids.py`, `platform_setup.py` — is shared and is not edited by a
platform package; a platform owns its module's `SCHEMAS`, its entity class,
its string and icon fragments, its pending parity file and its tests.

1. **The unique id.** Pick the builder from `unique_ids.py` for the spec's
   shape (`primary`, `sub_control`, `state`, `suffixed`, `mood`,
   `miniserver_diag`, or `new_id` for a row of the "New ids" table). An id
   that `storage-layout.md` §3 does not list is not built: stop and file a
   spec finding. Never edit `unique_ids.py`.
2. **The description.** One description class per platform, inheriting both
   `LoxoneEntityDescription` and Home Assistant's own description, and one
   instance per entity: `state_keys` (the Loxone state names it reads;
   `jLocked` is added for you), `unique_id_fn`, `value_fn` (return `None` while
   a needed state has not arrived — unknown is a state), `writes=True` for an
   entity that sends commands (never built for a read-only control),
   `primary=True` for the control's main entity (no name of its own), a
   `translation_key` for every other one, `device_type` only for a frozen
   `foundation.md` §9 label.
3. **The entity class.** `class LoxoneX(LoxoneEntity, XEntity)` with
   `entity_description: LoxoneXDescription`. Read `self.values`,
   `self.described_value`, `self.lock_state`, `self.control` (the library's
   typed control — never a raw structure dict). Decoding is the library's
   (`digital_value_is_on`, `analog_value`, `parse_format`, …). Every write is
   `await async_send(self, command)` with a `Command` from the library's typed
   builders; wrap a method whose builder can refuse before sending in
   `@loxone_command`. Never write a state from a command.
4. **The row.** Append a `ControlSchema(control_types=…, platform=…,
   description=…, entity_cls=…, predicate=…, sub_controls=…)` to the
   module's `SCHEMAS`. `sensor.py` and `binary_sensor.py` aggregate the
   shared modules (`energy`, `health`, `unsupported`, `value_links`,
   `media_diagnostics`) — a package that owns one of those edits only it.
   Three optional fields narrow a row; leave them at `None` when the spec
   has no such rule (see "Parent- and option-aware rows" below):
   * `parent_predicate=(control, parent) -> bool` — whether the row
     **applies** at all, seeing the control's parent (`None` at top level).
     A control no row applies to is *unmatched* (B.26's "unsupported" input).
   * `exclude=(control, parent) -> bool` — a supported control the spec
     never builds through this row (a lighting controller's master). Not
     unmatched, no entity, and an existing registry entry is never swept.
   * `wanted=(control, parent, options) -> bool` — whether **this entry**
     builds the row's entity, from the entry's `options` only (an option gate
     such as `generate_scenes`). A refused control stays matched: it gets no
     entity, no device of its own, and no "unsupported" sensor; what it built
     before is removed on the reload after the option changed.

   Never filter entities in `async_setup_entry` or wrap the add-entities
   callback: the devices, the duplicate-uuid hook and the unmatched list are
   decided before the platform runs, from the same plan, and would disagree.
5. **Strings and icons.** `strings/en/<platform>.json`
   (`entity.<platform>.<translation_key>.name`) and `icons/<platform>.json`,
   then `uv run --frozen python scripts/build_strings.py`.
6. **Parity.** Delete the ids you now produce from
   `tests/parity/pending/<platform>.txt` (delete the file once empty);
   `tests/parity/test_parity.py` then checks each one against
   `tests/snapshots/entity_names.json`. A record you deliberately do not
   reproduce goes to `tests/parity/declared_exceptions/<platform>.yaml`
   with its reason, evidence, owner and decision record.
7. **Evidence.** A rule that is inferred rather than documented or observed
   sits behind a named helper with an `LC-<WP>-<n>` entry in `LIVE-CHECKS.md`.

A complete small example — a switch for the library's `Switch` control:

```python
# integration/loxone_miniserver/switch.py (the module already exists as a stub)
from dataclasses import dataclass
from typing import Any

from aioloxone import Command
from aioloxone.controls.inputs import Switch, digital_value_is_on
from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import Platform

from . import platform_setup, unique_ids
from .commands import async_send
from .entity import LoxoneEntity, LoxoneEntityDescription
from .registry import ControlSchema

PARALLEL_UPDATES = 1  # foundation.md §3, owner decision O2


@dataclass(frozen=True, kw_only=True)
class LoxoneSwitchDescription(LoxoneEntityDescription, SwitchEntityDescription):
    """A Loxone switch."""


class LoxoneSwitch(LoxoneEntity, SwitchEntity):
    """On/off from `active`; commands through the one command path."""

    entity_description: LoxoneSwitchDescription
    control: Switch

    @property
    def is_on(self) -> bool | None:
        return digital_value_is_on(self.values.get("active"))  # None until reported

    async def async_turn_on(self, **kwargs: Any) -> None:
        await async_send(self, Command(uuid=self.control.uuid_action, action=self.control.command_on()))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await async_send(self, Command(uuid=self.control.uuid_action, action=self.control.command_off()))


SCHEMAS: tuple[ControlSchema, ...] = (
    ControlSchema(
        control_types=frozenset({"Switch"}),
        platform=Platform.SWITCH,
        description=LoxoneSwitchDescription(
            key="switch", state_keys=("active",), unique_id_fn=unique_ids.primary, writes=True, primary=True
        ),
        entity_cls=LoxoneSwitch,
    ),
)
```

The working version of this example, with a read-back and a builder refusal,
is the test-only dummy set in `tests/registry/dummy.py`; its suites
(`tests/registry/`) show the test shapes: `harness.push` for a state,
`harness.echo` for a write that moves a state, `harness.inject(Fault.…)` for
a failure, and `hass.services.async_call(..., blocking=True)` for every write.

### Parent- and option-aware rows

Every entry is planned **once** per setup: `platform_setup.plan_entry(hass,
entry, structure)` returns an `EntryPlan` (on `entry.runtime_data.plan`)
with the `entities` to build, the `unplanned` rows (they apply but build
nothing, each with its `Unplanned` reason: `EXCLUDED`, `NOT_WANTED`,
`READ_ONLY` for a writing row, `REFUSED` unique id) and the `unmatched`
controls. Everything reads that plan, so nothing can
disagree:

| Consumer | Reads |
|---|---|
| control devices (`entry.py`, `devices.async_setup_control_devices`) | `plan.device_controls()` — a control none of whose entities is planned gets no device |
| duplicate-uuid hook (`devices.claim_unique_id`, C.4) | asked inside `plan_entry`, so a refused id creates no device either |
| unsupported controls (B.26) | `plan.unmatched` (equal to `registry.unmatched_controls(structure)`) |
| every platform (`platform_setup.async_setup_platform`) | `plan.for_platform(platform)` |
| the stale sweep on reload (`platform_setup.async_remove_unplanned`) | `plan.unplanned` with reason `NOT_WANTED` only — see below |

**An option gate** — the light circuits (`light.py`) are the worked example.
`generate_lightcontroller_subcontrols` off means no circuit lights:

```python
def is_controller_part(_control: Control, parent: Control | None) -> bool:
    return parent is not None and parent.type == "LightControllerV2"  # applies: an intercom's Switch does not


def wants_circuit(_control: Control, _parent: Control | None, options: Mapping[str, Any]) -> bool:
    # the entry option, read with its documented default
    return bool(options.get(CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS, DEFAULT_GENERATE_LIGHTCONTROLLER_SUBCONTROLS))


def is_master(control: Control, parent: Control | None) -> bool:
    if parent is None or parent.type != "LightControllerV2":
        return False
    details = cast("LightControllerV2", parent).typed_details
    return bool({control.uuid, control.uuid_action} & {details.master_value, details.master_color})  # never a light


ControlSchema(..., sub_controls=True, parent_predicate=is_controller_part, wanted=wants_circuit, exclude=is_master)
```

B.7's scenes take the same shape: `wanted=lambda _c, _p, options:
bool(options.get(CONF_GENERATE_SCENES, DEFAULT_GENERATE_SCENES))` on the scene
rows. Read the option with the default `storage-layout.md` §1 gives (a
missing key is not always "off"), and keep the gate a pure function of its
three arguments: it runs once per setup, before any entity exists.

**Turning an option off.** The options flow reloads the entry
(`OptionsFlowWithReload`); the new plan no longer builds the gated rows, and
`async_remove_unplanned` removes their entity registry entries, then every
device of such a row's control that no planned entity rides and that carries
no entity at all, disabled ones included (`remove_config_entry_id`, the
stale-devices pattern). Only `NOT_WANTED` rows are swept: an excluded row, a
read-only control or a refused id never removes a registry entry, because a
takeover may have moved such a legacy entry here before its review (K-17).
Home Assistant keeps a removed entity's and device's settings
(`deleted_entities`, `DeletedDeviceEntry`) and restores them when the option
is turned back on. It judges only what a row could build — entities and devices made
by any other path are left alone — so a package needs no cleanup code of its
own. Controls that left the structure are WP-B.25's sweep (`foundation.md`
§1.3), not this one.

## Translations and icons (conflict-free for 20 parallel WPs)

Never hand-edit `strings.json`, `icons.json` (in `integration/loxone_miniserver/`)
or `translations/*.json` (in `custom/overlay/`), and nothing under
`custom_components/`. Edit your own fragment
`strings/<lang>/<area>.json` or `icons/<area>.json` (languages: en, de, nl,
cs; areas listed in `scripts/build_strings.py`) — or, for a text only the
custom build has (the takeover, the compat step), `custom/strings/<lang>/<area>.json`,
which never reaches the core-bound `strings.json` — then run
`uv run python scripts/build_strings.py`. The generator refuses a key path
defined in two fragments. `strings.json` and `translations/en.json` are the
same English merge (a CI job asserts they match). de/nl/cs may lag behind
en; HA falls back to English (WP-B.30 completes them).

## Local Home Assistant venvs (prebuilt, shared with the fork — do not pip-install into them)

`aioloxone` from source plus the repo root on `PYTHONPATH`, nothing
installed — so nothing resolves the import for you, and the ref check is
mandatory (J-4: these lines used to name `~/github/aioloxone/src`, a
working tree that can sit on a WIP branch, or a worktree 196 commits
behind, ref-checked by nothing). Run from a package worktree ("Setup"),
where `../aioloxone` is the detached library worktree, and let
`scripts/check-aioloxone-ref.sh --path` refuse anything else:

```bash
D=~/Library/Caches/pyloxone
scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. $D/pytest-ha202611 -q   # HA 2026.11.0 final with pytest-homeassistant (venv-ha202611; the runner imports homeassistant before pytest — the httpx/httpx2 clash — adds the retired-phcc-name shim from shim-ha202611 and disables respx, see its comment); tests the library's main
scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. $D/pytest-ha2026.9 -q    # HA 2026.9.1
```

The 2026.9 row only matters if the D2 floor is set at or below it; with the
current floor 2026.11.0 it is reported as "skipped: below floor". Both venvs
already have `syrupy`, `pytest-cov`, `pytest-asyncio` and `freezegun` —
nothing was missing at the time of writing. The `pytest-ha2026.11b` row this
table carried until WP-B.17 review is **retired**: that runner drove
`venv-ha202611b`, a phcc-era venv (*patched locally*, sidecar note
`venv-ha202611b.PATCHED`) which predates the `pytest-homeassistant` switch
below and cannot import the current `tests/conftest.py`. `pytest-ha202611` is
the switch made concrete — HA 2026.11.0 final with the plugin, plus two
runner-level workarounds that belong to the *shared cache*, not to this repo:
it imports `homeassistant` before pytest (the `httpx`/`httpx2` alias clash)
and puts `shim-ha202611` on `PYTHONPATH`, a translation from the discontinued
`pytest_homeassistant_custom_component` module name kept outside any repo so
nothing here imports it — this suite imports `pytest_homeassistant` directly,
and installing the discontinued package is forbidden (AGENTS.md "Never").
Neither workaround exists in CI. With this runner the floor row runs the real
plugin, so the `README-G.3.md` J-14 refresh step of the phcc age is dead.

**The beta row locally (WP-CI.4).** The CI `beta` row installs the
`homeassistant`/`pytest-homeassistant` pair that `scripts/beta_pair.py`
names — on 2026-12-01 that resolved to `2026.12.0b3` for both. Reproduce it
with a throwaway venv in the same shared cache (this one is *built*, not
prebuilt, and is the only place a bare `uv pip install` belongs — outside
any worktree):

```bash
D=~/Library/Caches/pyloxone
uv venv --python 3.14 $D/venv-ha202612b3
uv pip install --python $D/venv-ha202612b3/bin/python \
    homeassistant==2026.12.0b3 pytest-homeassistant==2026.12.0b3 \
    pytest-cov numpy==2.3.2 PyTurboJPEG==1.8.3
```

Drive it through a `$D/pytest-ha202612b3` runner carrying the same
import-`homeassistant`-first workaround as `pytest-ha202611`, exactly like
the floor row above, replacing the pair when `scripts/beta_pair.py` moves.

**Version-dependent snapshot expectations.** A snapshot must mean the same
thing on every HA version the matrix runs. Home Assistant 2026.12 moved
three attribute sets into the entity registry's capability attributes
(core#191531 climate `temperature_unit`, core#193982 cover tilt defaults,
core#191533 weather units — all instance-level core values, never Miniserver
evidence). `tests/snapshot_compat.py` normalizes exactly those keys back to
what 2026.11 snapshotted (registry capabilities drop them; state attributes
get the climate/weather unit lines re-keyed onto the deprecated state-enum
members, and the never-before-present cover tilt lines dropped), registered
through the `snapshot` fixture override in `tests/conftest.py`. Nothing else
is normalized, and each of `test_climate.py`, `test_cover.py` and
`test_weather.py` pins what HA actually stores per version — one test for
2026.12+, one for the floor — so the list in `snapshot_compat.py` cannot rot
silently. When a HA version moves such an attribute again, fix the pinning
test and this list; never re-record the `.ambr` files for the other rows.

## Test toolchain: `pytest-homeassistant`, one version per Home Assistant release

The suite is meant to run on Home Assistant's own test plugin,
`pytest-homeassistant` (core's `packages/pytest-homeassistant`). It publishes
one version per Home Assistant release and pins exactly that release - the
published `2026.11.0b6` wheel metadata reads `homeassistant==2026.11.0b6` -
so **the plugin version is the Home Assistant version** and the two always
move together. That is the whole rule; it replaces the old
phcc↔HA mapping table and the "wait for a phcc release that supports 2026.11"
gate, which is moot: `pytest-homeassistant-custom-component` is finished (last
release 0.13.375, uploaded 2026-10-25, pins `homeassistant==2026.10.4`; the
maintainer declared it broken on 2026-11-03 and pointed custom integrations at
core's package, commits `e75cc86`/`a5d0326`).

**Switch-over pending (WP-I.2) - read this before believing anything above.**
As committed here today the repository still installs
`pytest-homeassistant-custom-component==0.13.375`, so:

- `uv.lock` resolves Home Assistant **2026.10.4**, below the `hacs.json` floor
  2026.11.0, and `uv run --frozen pytest -q` runs on 2026.10.4;
- `tests/test_bootstrap.py::test_toolchain_meets_floor` **skips** with the
  switch-over reason, and fails only when the CI `min` row sets
  `HA_REQUIRE_FLOOR=1` (`F.3-ci-matrix.patch`);
- the CI `min` row is **red by design**, and the floor is exercised locally on
  the patched prebuilt 2026.11.0b0 venv ("Local Home Assistant venvs").

The five `I.2-*.patch`/`I.3-*.patch` files under
`docs/provenance/proposed-patches/` carry the complete switch-over - imports,
dependency and lock, pytest config, the CI rows, the AGENTS.md rule, and the
retirement of the skip branch and of `HA_REQUIRE_FLOOR` - plus WP-I.3's fix of
the `beta` row (finding 8: "newest pre-release" is not "newer than the lock").
They are unapplied for exactly one reason: every file they touch is owner-only
(`.github/`, `pyproject.toml`, `uv.lock`, `requirements/`, `AGENTS.md`), not
because anything is still missing. The dependency arrived:
`pytest-homeassistant==2026.11.0` final is on PyPI (uploaded
2026-11-05T13:03:47Z, and it pins `homeassistant==2026.11.0`), so
`I.2-uv-lock-switch.patch` carries the `uv.lock` hunk itself - the owner runs
nothing but `git apply` in the order of
`docs/provenance/proposed-patches/README.md` and `uv sync --frozen`, and the
floor test asserts instead of skipping. The only reason to run `uv lock` is
moving the sibling `../aioloxone` first: the committed lock records that
library sha's dev group (finding J-3), so re-lock after a move and take that
lock. One apply order, the counts and the proofs:
`docs/provenance/proposed-patches/README.md` and
`docs/rework/reports/WP-I.2.md` §3.

| after the switch-over | value |
|---|---|
| plugin pin (`pyproject.toml` test group) | `pytest-homeassistant==2026.11.0` |
| Home Assistant it installs | `2026.11.0` - `hacs.json`'s floor, spelled out again in `requirements/ha-min.txt` |
| floor test | asserts unconditionally; no `HA_REQUIRE_FLOOR` anywhere |

Three rules the swap does **not** relax:

- never install `pytest-homeassistant-custom-component` at all, and never
  beside the new plugin: two overlapping `hass` fixture sets. `pip`/`uv pip`
  install without uninstalling, so every CI matrix row - the check sits above
  the `min`/`latest`/`beta` branch - refuses to run when the old package is
  importable (`I.2-ci-matrix.patch`, REVIEW-I.2 finding 4);
- never resolve `pytest-homeassistant` without the exact pin: the highest
  *stable* version on that name is `0.1.3` from 2020, an unrelated package
  that borrowed the name;
- never `--no-deps` the plugin in CI: matching versions is the contract.
  `syrupy` and `freezegun` arrive with it; `pytest-cov` stays ours (the
  addopts carry `--cov`).

The addopts gain `-p no:respx` next to `-p no:aioloxone`
(`I.2-uv-lock-switch.patch`), the plugin README's standing requirement: Home
Assistant 2026.11 aliases `httpx` to `httpx2` inside `homeassistant/__init__.py`,
so when respx's `pytest11` plugin is imported first, `httpx2.alias_httpx()`
raises `RuntimeError: httpx was already imported; call alias_httpx() before any
import httpx` (reproduced verbatim in the WP-I.2 report; today pytest happens
to load the plugin first, so the flag is free insurance before the first
respx-using test lands in WP-B.3). Keep `-p no:aioloxone` and the
`pytest_plugins` registration exactly as they are (finding J-2, "Fake
Miniserver in tests").

`uv add`, `uv pip` and `ln -s` are lane-blocked for agents (finding G-12), so a
probe against another toolchain is a plain `python3.14 -m venv` + `pip` under
`$TMPDIR` - never the repo venv, never `uv.lock`, never `pyproject.toml`
(the probe and WP-I.2 both worked this way; the report lists the exact
install commands).

## CI matrix (`.github/workflows/ci.yaml`)

- `test` matrix (rows as they read **today**, with phcc still in the lock;
    `I.2-ci-matrix.patch` rewrites the two rows that follow, in the
    `README-G.3.md` apply order): `min` installs `requirements/ha-min.txt`
    over the synced venv and **fails hard** unless the installed Home Assistant
    is the `hacs.json` floor - the old warn branch hid a row that never ran the
    floor (finding I-4) - and is **red by design** until the WP-I.2
    switch-over, because phcc cannot install the floor; `latest` uses the lock
    as committed; `beta` installs the newest `homeassistant` **pre-release**
    `>= <floor>b0` over the synced venv (phcc publishes no betas, so its pin
    stays). A bare `>= <floor>` would never match (finding J-7, PEP 440:
    `2026.11.0b4 < 2026.11.0`, so no beta satisfies `>= 2026.11.0` and the row
    skipped while 2026.11.0b4 sat on PyPI). When PyPI has nothing newer than
    the lock, the row prints a `::notice::` naming the floor, the locked
    version and what PyPI offers, and skips its tests instead of re-running
    `latest` under a new name. Every row prints
    `Home Assistant <version> (pre-release: yes|no)`;
    `tests/test_bootstrap.py::test_toolchain_meets_floor` repeats the floor
    assertion inside the suite (skips with the switch-over reason while the
    phcc pin lags the floor; fails when `HA_REQUIRE_FLOOR=1` - set on `min`
    only - demands it; see "Test toolchain").
    After the WP-I.2 patches: `min` installs plugin and Home Assistant at the
    floor from `requirements/ha-min.txt` and refuses to run if the discarded
    phcc is importable; `beta` installs the **pair** - the newest version that
    both `homeassistant` and `pytest-homeassistant` publish as a pre-release -
    because the plugin pins its Home Assistant, so a bare Home Assistant beta
    now breaks the plugin; the `HA_REQUIRE_FLOOR` env and the beta
    import-order wrapper are gone (the floor test is unconditional, and a plain
    pytest run is enough: measured 13 passed both ways on 2026.11.0 with the
    plugin's 2026.11.0b6); the `min` floor step also rejects a pre-release,
    which its numeric comparison alone cannot see
    (`2026.11.0b6` and `2026.11.0` compare equal there). `beta` stays
    `continue-on-error`: a pre-release may break without blocking the floor.
    `I.3-ci-beta-newer-than-latest.patch` then fixes WP-I.2's finding 8: with
    the 2026.11.0 final locked, "newest pre-release of the pair" is still
    `2026.11.0b6` - older than what `latest` runs - so the row asks
    `scripts/beta_pair.py` and installs the pair only when that pre-release is
    newer (PEP 440) than the newest **final** release of the pair, the version
    `latest` moves to next; otherwise it skips with a `::notice::` naming
    floor, lock and offer. The beta-only window still runs: while the pair has
    no final at all (the state `2026.11.0b6` was in) the pre-release is the
    newest thing there is.
- `lint` (ruff, ruff-format, full prek), `typing` (mypy), `translations`,
  `hassfest`, `hacs` (skipped with a notice while the repository is
  private), `agent-files`, `secrets` (gitleaks over the whole history, via
  the manual-stage `gitleaks-history` hook — with
  `G.3-gitleaks-history-floor.patch` it runs `scripts/gitleaks_history.sh`,
  which fails when the scan read no commits instead of logging "0 commits
  scanned." and passing, finding J-12), `manifest`
  (exact `aioloxone==x.y.z` pin; on tags, tag == manifest version).
- Coverage: `coverage.json` is uploaded per matrix row; the gate script
  (`scripts/check_coverage.py`, every module > 95 %, `config_flow.py` and
  `diagnostics.py` 100 %) is wired by WP-B.2.

### aioloxone in CI

Jobs that run `uv` check out **both** repositories side by side inside the
runner workspace - `ha-loxone-miniserver/` and `aioloxone/` - and run every
step with `working-directory: ha-loxone-miniserver` (`env.AIOLOXONE_REPO` /
`env.AIOLOXONE_REF` steer the library checkout). uv's `[tool.uv.sources]`
path `../aioloxone` is relative to the project root, so it resolves to the
sibling directory the runner actually holds. (Until WP-F.2 the jobs checked
the library out to `path: ../aioloxone`, which actions/checkout refuses:
outside the workspace root is not a legal target - finding I-1.) The library
is private (D3), so the checkout authenticates with the read-only repository
secret `AIOLOXONE_READ_TOKEN` and falls back to `github.token` while it is
unset; once the library is public the secret can be deleted. Owner setup:
`docs/provenance/owner-patches/README-F.2.md`. **Pin and ref:** since
aioloxone 0.1.0 is on PyPI, `AIOLOXONE_REF` is the tag of the version in
`manifest.json` `requirements` (`v0.1.0` now); a pin bump changes both in
the same commit.

The release zip is built by `scripts/build_release_zip.py` (entries
relative to the integration directory, so HACS's `extractall` layout works;
deterministic; `--check-version` ties the tag to the manifest version),
covered by `tests/test_release_zip.py`.

### Releasing the integration: what the vendored release skill leaves out

`.agents/skills/release/` is vendored byte-identical from aioloxone (a meta
test compares it with the library checkout CI pins), so the layout-specific
release steps live here and the skill's generic "the integration package's
`manifest.json`" means the files below (WP-P.19c).

1. **Bump.** `version` changes only in `custom/overlay/manifest.json`; the
   exact `aioloxone==x.y.z` pin only in
   `integration/loxone_miniserver/manifest.json` `requirements` (and the
   same pin in `pyproject.toml` / `uv.lock`). Nothing under
   `custom_components/` is ever hand-edited.
2. **Regenerate.** `uv run --frozen python scripts/build_custom.py`, and
   commit the regenerated tree in the same `release: <version>` commit.
3. **Check before handing over.** `uv run --frozen python
   scripts/build_custom.py --check` exits 0, and
   `custom_components/loxone_miniserver/manifest.json` `version` equals the
   planned tag.

Two checks guard a release, and they fail differently:

- `scripts/build_custom.py --check` compares `custom_components/` with what
  the two sources generate. A bump in either source that was not
  regenerated, or a hand edit of the generated manifest, fails it as
  `stale: manifest.json`. It runs in prek and in `tests/test_custom_build.py`
  today; the release workflow runs it before building the zip only once the
  owner patch `P.19-custom-build-gate.patch` lands.
- `scripts/build_release_zip.py --check-version <tag>` is the one check the
  release workflow runs today. It compares the tag with the **generated**
  manifest only, failing as `--check-version: tag <tag> does not equal the
  manifest version <version>`. A source-only bump fails it (the generated
  manifest still has the old version); a hand edit of the generated manifest
  passes it, which is why the release workflow needs the first check too.

### hassfest locally

```bash
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest
```

(Rancher Desktop or any working Docker; otherwise rely on the CI job.)

## User documentation site

The user pages also build as a MkDocs Material site:

```bash
uvx --with 'mkdocs<2' --with 'mkdocs-material~=9.2' mkdocs build --strict
```

Hosting on GitHub Pages is a later owner step. Until it exists, the site URL
is not linked anywhere.

## Commits

Conventional Commit subjects (`feat:`, `fix:`, `chore:`, `build:`, `ci:`,
`docs:`, `test:`), small single-topic commits, bodies cite fork
file:line, research sections (`R7 §4`), finding ids and the non-vacuity
proof. No `Signed-off-by` from agents (the human signs the DCO) and **no AI
attribution trailers** — commit messages carry none; AI help is disclosed
in the PR description (AGENTS.md rule 11).
