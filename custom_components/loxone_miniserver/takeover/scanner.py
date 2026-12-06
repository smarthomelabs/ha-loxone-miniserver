"""The read-only automation and script scanner and the ``takeover_review`` issue (WP-C.5).

After a takeover this scan lists every automation, script and template that
still depends on the old ``loxone`` integration, one fixable repair issue per
entry, each finding a Markdown link to the editor that can fix it. The scan is
read-only: it walks the configs Home Assistant has already loaded, never the
YAML files on disk (packages and ``!include`` make file parsing unreliable),
and writes nothing to user configuration (R8 §4.3 "Read the loaded components,
not files"; hard rule 6).

The pattern list is `services-and-events.md` §1, §2 and §5 and
``storage-layout.md`` §3 - the legacy service names, the four event types, the
group and attribute references and the YAML platform sensors - plus the two
additions the card names: an ``loxone_event`` trigger reading an event data key
§2 does not list (:data:`FindingKind.DATA_KEY`, the open question of
``LC-I.F7-3``) and the Jalousie sun-automation select whose stored
``Off``/``Auto``/``Shade`` options became the translated ``off``/``auto``/
``shade`` (B.17, ``select.md`` §3). Auto-created groups are findings: decision
D8 drops them (prompts README §5, `docs/decisions/C.5-scanner.md`).

Everything here is [D] Home Assistant behaviour (the core paths cited on each
pattern) or [O] the interface names frozen in the spec; the one [I] rule -
which payload keys an install's automations really read - waits on
``LC-I.F7-3``, and until it is recorded every off-§2 data key is listed.

Timing (R8 §4.3): the scan runs when Home Assistant has finished starting,
again whenever the automations reload (``automation_reloaded``,
``core:homeassistant/components/automation/services.py:59``), and about a
second after a ``script.reload`` service call. Core 2026.11 fires no
``script_reloaded`` event - the script component's reload handler
(``core:homeassistant/components/script/services.py:24``) fires nothing - so
the call itself is the signal: the ``call_service`` event filtered to
``script.reload`` (``core:homeassistant/core.py:3010``), debounced because
core fires that event *before* the handler runs (owner decision, review Q3).
"""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Final, cast

import probatio
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.issues import ISSUE_DATA_ENTRY_ID
from custom_components.loxone_miniserver.repairs import IssueData, register_fix_flow
from homeassistant.components.repairs import RepairsFlow
from homeassistant.const import ATTR_ENTITY_ID, EVENT_CALL_SERVICE
from homeassistant.core import callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers import start
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.translation import (
    async_get_cached_translations,
    async_get_translations,
    async_translations_loaded,
)

from . import (
    DROPPED_OPTION_KEYS,
    GATE_CLOSED_PHASES,
    ISSUE_KEY_REVIEW,
    LEGACY_NONE_TEXT,
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_COLLISIONS,
    TAKEOVER_KEY_DROPPED_GROUPS,
    TAKEOVER_KEY_DROPPED_OPTIONS,
    TAKEOVER_KEY_LEGACY_ENTRY_ID,
    TAKEOVER_KEY_NOT_CONTINUED,
    TAKEOVER_KEY_NOT_MOVED,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_KEY_REVIEW_CLOSED,
)
from .legacy import LEGACY_DOMAIN

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping
    from datetime import datetime

    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry
    from homeassistant.components.repairs.models import RepairsFlowResult
    from homeassistant.core import Event, HomeAssistant
    from homeassistant.helpers.typing import ConfigType

#: The bus event Home Assistant fires after the automations reloaded
#: (``core:homeassistant/components/automation/const.py:17``, fired at
#: ``automation/services.py:59``). [D]
EVENT_AUTOMATION_RELOADED: Final = "automation_reloaded"
#: How long after a ``script.reload`` call the rebuild waits: core fires
#: ``call_service`` inside ``async_call`` **before** the handler runs
#: (``core:homeassistant/homeassistant/core.py:3010``), so the scan has to
#: give the reload a moment to replace the loaded scripts; one timer serves a
#: burst of reloads. Nothing exists to wait for instead: the script domain's
#: reload handler awaits ``async_process_config`` and fires no event
#: (``core:homeassistant/components/script/services.py:_reload_service``),
#: and the domain's only script event is ``script_started`` (its ``const.py``),
#: so a reload slower than this window leaves the old set scanned until the
#: next one - accepted (review R2-L6), the automation reload event has no
#: such gap because core fires it after the re-setup. [D]
SCRIPT_RESCAN_DEBOUNCE_SECONDS: Final = 1.0

#: The legacy service domain prefix: any called service starting with it is a
#: finding, and ``loxone_miniserver.*`` never matches it: the card names
#: services "starting with ``loxone.`` (also inside template text)", so the
#: prefix must open a word - ``myloxone.do_it`` is somebody else's service
#: (review L2) - while a templated ``loxone.{{ s }}`` and a dotted path still
#: hit (`services-and-events.md` §1, R8 §4.3). [O]
_LEGACY_SERVICE_CALL: Final = re.compile(r"(^|[^\w])loxone\.")

#: The bus events of the old interface (`services-and-events.md` §2). [O]
LEGACY_EVENT_TYPES: Final = frozenset({"loxone_event", "loxone_nfc_auth", "loxone_send", "loxone_send_secured"})
#: The two of those that automations *fire* as inbound commands; the shim
#: listens for them while ``legacy_compat`` is on (§2 "Inbound events"). [O]
LEGACY_FIRED_EVENTS: Final = frozenset({"loxone_send", "loxone_send_secured"})
#: The compat bridge replays exactly the `services-and-events.md` §2 keys, and
#: ``entry_id`` is the one key that is not a state uuid (§2, E-25; the open
#: question stays ``LC-I.F7-3``). [O]
COMPAT_EVENT_KEY_ENTRY_ID: Final = "entry_id"
#: The ``loxone_nfc_auth`` payload keys of §2's second table (the reader's
#: action uuid, its name, the who and the code-change instant). An automation
#: with an ``loxone_nfc_auth`` trigger reading them reads what the bridge
#: really replays - no finding (review L3). [O]
NFC_EVENT_KEYS: Final = frozenset({"uuid", "name", "user", "code_date"})

#: The select entity service whose ``option`` argument carries the value.
SELECT_OPTION_SERVICE: Final = "select.select_option"


@functools.cache
def _sun_option_map() -> dict[str, str]:
    """Old sun-automation option values -> the B.17 option keys.

    ``select.md`` §3: the stored ``Off``/``Auto``/``Shade`` became the
    translated ``off``/``auto``/``shade``; the new side is B.17's own
    constants. Imported lazily on purpose: ``select`` pulls in
    ``platform_setup``, which pulls in ``stale``, which pulls in the takeover
    package that owns this module - a module-level import would deadlock the
    very first import of the integration. Cached, so the map is built once.
    """
    from custom_components.loxone_miniserver.select import (  # noqa: PLC0415 - cycle guard (see docstring)
        OPTION_AUTO,
        OPTION_OFF,
        OPTION_SHADE,
    )

    return {"Off": OPTION_OFF, "Auto": OPTION_AUTO, "Shade": OPTION_SHADE}


#: The keys of a service-call action under the old and the new automation
#: syntax (R8 §4.3 "the old ``service:`` key and the new ``action:`` key"). [D]
_SERVICE_CALL_KEYS: Final = ("service", "action")
#: Target/field containers of an action, both syntaxes. [D]
_TARGET_KEYS: Final = ("service_data", "data", "target")
#: Keys naming a trigger/condition type, old and new spelling. [D]
_KIND_KEYS: Final = ("trigger", "platform", "condition")

_GROUP_REF = re.compile(r"group\.loxone_\w*")
_INTEGRATION_ENTITIES = re.compile(r"integration_entities\(\s*['\"]loxone['\"]\s*\)")
#: Reads of the legacy ``platform`` state attribute, whose one rule is
#: `foundation.md` §8 (the attribute is the single one not reproduced): any
#: template reading it is listed, because on a taken-over entity the read
#: silently stops answering. [O]
_PLATFORM_READS: Final = (
    re.compile(r"attributes\[\s*['\"]platform['\"]\s*\]"),
    re.compile(r"attributes\.platform\b"),
    re.compile(r"state_attr\([^)]*['\"]platform['\"]"),
    re.compile(r"is_state_attr\([^)]*['\"]platform['\"]"),
)
#: Reads of one event's data keys by a trigger template: the three
#: ``trigger.event.data`` spellings (bracket, ``.get()``, and dot access, the
#: common Jinja spelling - whose method names are not keys: ``data.items``
#: reads the dict method, and a real event data key is never spelled like
#: one, so :data:`_DICT_MEMBERS` never reports them - review R2-L7). The event
#: trigger's own variable dict is ``{**trigger_data, "platform", "event",
#: "description"}`` (``core:homeassistant/components/homeassistant/triggers/
#: event.py:251``): it carries **no** ``data`` key, so a ``trigger.data.…``
#: read is dead template code, not a dependency, and is deliberately not
#: matched. Only literal keys are judged; a computed key cannot be, and is not
#: reported. [D]
_DICT_MEMBERS: Final = frozenset(
    {"get", "keys", "items", "values", "pop", "popitem", "update", "setdefault", "clear", "copy", "fromkeys"}
)
#: The bare dot spelling, singled out: a name it captures is a key only when
#: it is not a dict member (:data:`_DICT_MEMBERS`, review R2-L7).
_DOT_DATA_READ: Final = re.compile(r"trigger\.event\.data\.([A-Za-z_]\w*)")
_TRIGGER_DATA_READS: Final = (
    re.compile(r"trigger\.event\.data\[\s*['\"]([^'\"]+)['\"]"),
    re.compile(r"trigger\.event\.data\.get\(\s*['\"]([^'\"]+)['\"]"),
    _DOT_DATA_READ,
)

#: How many findings one issue lists before it says "and N more" (card: the
#: cap keeps the issue page readable; the count in the abort text stays exact).
MAX_LISTED_FINDINGS: Final = 50

#: The file the config panel reads and writes (R8 §4.3; UI and hand-written
#: automations live in the same file, so a finding without an ``id`` - the
#: only mark of a not-UI-configured automation - is named by alias and this
#: file; an automation loaded through a package shares the label and is
#: identified by its alias and path). [D]
_AUTOMATION_FILE: Final = "automations.yaml"
_SCRIPT_FILE: Final = "scripts.yaml"


class FindingKind(StrEnum):
    """What kind of dependency on the old integration one finding is."""

    SERVICE = "service"
    EVENT_TRIGGER = "event_trigger"
    EVENT_FIRE = "event_fire"
    DEVICE_AUTOMATION = "device_automation"
    TEMPLATE = "template"
    GROUP = "group"
    YAML_SENSOR = "yaml_sensor"
    NOT_CONTINUED = "not_continued"
    DATA_KEY = "data_key"
    SELECT_OPTION = "select_option"


class FindingSource(StrEnum):
    """Where a finding was found."""

    AUTOMATION = "automation"
    SCRIPT = "script"
    REGISTRY = "registry"


#: The fixed group order of the issue list: services first (they break the
#: moment the alias window closes), registry leftovers last.
KIND_ORDER: Final = (
    FindingKind.SERVICE,
    FindingKind.EVENT_TRIGGER,
    FindingKind.EVENT_FIRE,
    FindingKind.DEVICE_AUTOMATION,
    FindingKind.TEMPLATE,
    FindingKind.GROUP,
    FindingKind.DATA_KEY,
    FindingKind.SELECT_OPTION,
    FindingKind.YAML_SENSOR,
)


@dataclass(frozen=True)
class Finding:
    """One dependency on the old integration, with the link that fixes it.

    ``path`` is the JSON path inside the item's ``raw_config`` (``None`` for a
    registry record); ``link`` is ``None`` for YAML-only items, which the
    issue then shows by alias and file. ``entry_id`` names the takeover entry
    a record finding belongs to; a config finding is install-wide and leaves
    it empty.

    ``detail`` is always a neutral token - an identifier, a service name or a
    stored reason - and never a sentence: the scan runs before any language is
    known and stays pure (WP-T.2d). A finding whose line needs prose around
    those tokens carries *detail_text* instead, the ``common`` catalog key of
    that wording and the values its placeholders take; the issue's renderer
    fills them in the owner's language (:func:`_detail`).
    """

    kind: FindingKind
    source: FindingSource
    item_id: str
    alias: str
    path: str | None
    detail: str
    link: str | None
    entry_id: str = ""
    detail_text: tuple[str, Mapping[str, str]] | None = None


def scan_config(
    raw_config: ConfigType,
    *,
    source: FindingSource = FindingSource.AUTOMATION,
    item_id: str = "",
    alias: str = "",
    link: str | None = None,
) -> list[Finding]:
    """Return every old-integration dependency inside one loaded ``raw_config``.

    Pure: a recursive walk over dicts, lists and strings with no ``hass`` and
    no registry - ``async_scan`` adds the identity fields and the two checks
    that need the registry (the taken-over select entities; the §2 data-key
    rule is decided here because it is a property of the config alone).
    Patterns, all of R8 §4.3 plus the card's two additions:

    * a ``service:``/``action:`` value containing ``loxone.`` - templated
      service names included, and ``loxone_miniserver.…`` never matches;
    * an event trigger with ``event_type`` among :data:`LEGACY_EVENT_TYPES`;
    * an ``event:`` action firing ``loxone_send[_secured]``;
    * any ``domain: loxone`` key (device automations; neither legacy variant
      ships them, kept for third-party forks);
    * templates with ``integration_entities('loxone')`` or a ``platform``
      attribute read (`services-and-events.md` §5);
    * references to ``group.loxone_*`` (decision D8);
    * a ``loxone_event`` trigger whose config reads ``trigger.event.data``
      keys §2 does not list (:data:`FindingKind.DATA_KEY`);
    * ``select.select_option`` calls and state triggers/conditions on
      ``select.*`` with a stored ``Off``/``Auto``/``Shade`` literal (B.17;
      filtered to taken-over selects by :func:`async_scan`).
    """
    scanner = _ConfigScanner(source, item_id, alias, link)
    scanner.walk(raw_config, "$")
    scanner.finish_event_data_keys()
    return scanner.findings


async def async_scan(hass: HomeAssistant) -> list[Finding]:
    """Return every finding across the whole install: automations, scripts, YAML records, "not continued".

    Read-only. The loaded components answer, not the files:
    ``hass.data[automation.DATA_COMPONENT].entities`` and
    ``hass.data["script"].entities`` (R8 §4.3; ``DATA_COMPONENT`` is the
    ``"automation"`` key, ``core:homeassistant/components/automation/const.py:20``).
    Automations that failed validation are in there as
    ``UnavailableAutomationEntity`` with their ``raw_config``, so they are
    scanned like any other.
    """
    findings = _component_findings(hass, "automation", FindingSource.AUTOMATION, _automation_identity)
    findings += _component_findings(hass, "script", FindingSource.SCRIPT, _script_identity)
    findings += _yaml_sensor_findings(hass)
    findings += _not_continued_findings(hass)
    referenced = {finding.detail for finding in findings if finding.kind is FindingKind.GROUP}
    findings += _leftover_group_findings(hass, referenced)
    return [finding for finding in findings if _select_target_is_taken_over(hass, finding)]


def _leftover_group_findings(hass: HomeAssistant, referenced: set[str]) -> list[Finding]:
    """Automatic groups the takeover dropped that no config references (D8, §5, reviews M6 and R2-L5).

    §5 lists **every** affected group: an unreferenced one is owner data the
    takeover drops just the same ("deleting an owner's automation silently is
    not an upgrade" cuts both ways). The source is the snapshot the adoption
    wrote into ``data.takeover`` - service-built groups are in no registry
    and survive no restart (report WP-C.5), so the adoption boot is the last
    moment they can all still be seen and the live states alone would let
    the list die or live by accident (review R2-L5). A live ``group.loxone_*``
    state outside the snapshot is listed too, by what it still serves; each
    line names the area replacing the group when every member device shares
    one (:func:`_shared_area_of_members`, owner decision on review R2-L8).
    """
    findings: list[Finding] = []
    seen: set[str] = set()

    def add(entity_id: str, entry_id: str) -> None:
        if entity_id in referenced or entity_id in seen:
            return
        seen.add(entity_id)
        findings.append(
            Finding(
                kind=FindingKind.GROUP,
                source=FindingSource.REGISTRY,
                item_id=entity_id,
                alias=entity_id,
                path=None,
                detail=entity_id,
                link=None,
                entry_id=entry_id,
            )
        )

    for entry in hass.config_entries.async_entries(DOMAIN):
        record = entry.data.get(TAKEOVER_DATA_KEY)
        stored = record.get(TAKEOVER_KEY_DROPPED_GROUPS) if isinstance(record, dict) else None
        if isinstance(stored, dict):
            for entity_id in stored:
                if isinstance(entity_id, str):
                    add(entity_id, entry.entry_id)
    for entity_id in hass.states.async_entity_ids("group"):
        if entity_id.partition(".")[2].startswith(f"{LEGACY_DOMAIN}_"):
            add(entity_id, "")
    return findings


def _group_members(hass: HomeAssistant, entity_id: str) -> list[str]:
    """Return the group's members: what its state serves now, else what the adoption snapshot stored."""
    state = hass.states.get(entity_id)
    raw = state.attributes.get(ATTR_ENTITY_ID) if state is not None else None
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, str)]
    for entry in hass.config_entries.async_entries(DOMAIN):
        record = entry.data.get(TAKEOVER_DATA_KEY)
        stored = record.get(TAKEOVER_KEY_DROPPED_GROUPS) if isinstance(record, dict) else None
        members = stored.get(entity_id) if isinstance(stored, dict) else None
        if isinstance(members, list):
            return [item for item in members if isinstance(item, str)]
    return []


def _shared_area_of_members(hass: HomeAssistant, members: list[str]) -> str | None:
    """Return the one area every member device shares - §5's only mapping rule - or ``None`` (review R2-L8).

    ``services-and-events.md`` §5: "the Loxone room becomes the device's
    **area**". When all of a dropped group's members sit on devices of one
    area, that area replaces the group without any guessing and the review
    can name it; every weaker shape - a member without a registry row, a
    device without an area, several areas - names none, because a guessed
    room would send the owner to the wrong place (``LC-C.5-1``).
    """
    if not members:
        return None
    registry = er.async_get(hass)
    devices = dr.async_get(hass)
    area_ids: set[str] = set()
    for member in members:
        registered = registry.async_get(member)
        device = devices.async_get(registered.device_id) if registered is not None and registered.device_id else None
        if device is None or device.area_id is None:
            return None
        area_ids.add(device.area_id)
    if len(area_ids) != 1:
        return None
    area = ar.async_get(hass).async_get_area(area_ids.pop())
    return area.name if area is not None else None


def _dropped_group_lines(
    hass: HomeAssistant, scan: list[Finding], entry: LoxoneConfigEntry, translations: Mapping[str, str]
) -> list[str]:
    """One line per group this review lists as dropped: the id, plus its replacing area when one is derived."""
    lines: list[str] = []
    for finding in scan:
        if finding.kind is not FindingKind.GROUP or finding.source is not FindingSource.REGISTRY:
            continue
        if finding.entry_id not in ("", entry.entry_id):
            continue
        area = _shared_area_of_members(hass, _group_members(hass, finding.detail))
        lines.append(_t(translations, "group_area", group=finding.detail, area=area) if area else finding.detail)
    return lines


async def async_render_dropped_groups(hass: HomeAssistant, entry: LoxoneConfigEntry) -> str:
    """Return the dropped-group text for the review's ``dropped_groups`` placeholder.

    The one renderer behind every writer (adopt.py's C.3 writers included,
    like :func:`async_render_findings`): scan, leftovers, areas, translated
    shape - the writers pass this through and never format group lines
    themselves.
    """
    scan = await async_scan(hass)
    translations = await _async_report_texts(hass)
    return ", ".join(_dropped_group_lines(hass, scan, entry, translations)) or _none(translations)


async def async_count_findings(hass: HomeAssistant) -> int:
    """Return how many automation and script references a takeover would strand.

    Replaces the WP-C.2 stub the confirm step calls as a dry run; the real
    scan always answers, so the "unknown" text of the stub era is retired
    with ``findings=None`` (WP-C.5 review H2). Only AUTOMATION- and
    SCRIPT-source findings count: the question on the confirm card is how
    many configs still call the old integration, so another entry's
    "not continued" notices and the registry leftovers are not an answer
    (review L5; a select can never count here either - nothing is taken
    over yet at confirm time).
    """
    scan = await async_scan(hass)
    return sum(finding.source in (FindingSource.AUTOMATION, FindingSource.SCRIPT) for finding in scan)


class _ConfigScanner:
    """One config's walk: collects findings, the §2 data-key evidence at the end."""

    def __init__(self, source: FindingSource, item_id: str, alias: str, link: str | None) -> None:
        self.findings: list[Finding] = []
        self._source = source
        self._item_id = item_id
        self._alias = alias
        self._link = link
        self._data_reads: set[tuple[str, str]] = set()
        self._has_loxone_event_trigger = False
        self._has_nfc_trigger = False

    def emit(
        self,
        kind: FindingKind,
        path: str | None,
        detail: str,
        detail_text: tuple[str, Mapping[str, str]] | None = None,
    ) -> None:
        """Record one finding of *kind* at *path*, with its wording when the line needs prose."""
        self.findings.append(
            Finding(
                kind=kind,
                source=self._source,
                item_id=self._item_id,
                alias=self._alias,
                path=path,
                detail=detail,
                link=self._link,
                detail_text=detail_text,
            )
        )

    def walk(self, node: Any, path: str) -> None:
        """Descend one dict/list/string of the config."""
        if isinstance(node, dict):
            self._walk_dict(node, path)
        elif isinstance(node, (list, tuple)):
            for index, item in enumerate(node):
                self.walk(item, f"{path}[{index}]")
        elif isinstance(node, str):
            self._walk_string(node, path)

    def finish_event_data_keys(self) -> None:
        """Emit the :data:`FindingKind.DATA_KEY` findings the walk collected.

        Only an automation with a ``loxone_event`` trigger is judged: the
        compat bridge replays exactly the `services-and-events.md` §2 keys -
        one state-uuid key and ``entry_id`` - so any other literal key an
        ``loxone_event`` trigger reads never arrives (``LC-I.F7-3`` open).
        An automation that also holds a ``loxone_nfc_auth`` trigger may read
        that event's four documented keys as well (review L3).
        """
        if not self._has_loxone_event_trigger:
            return
        for path, key in sorted(self._data_reads):
            if key == COMPAT_EVENT_KEY_ENTRY_ID or _is_state_uuid_key(key):
                continue
            if self._has_nfc_trigger and key in NFC_EVENT_KEYS:
                continue
            self.emit(FindingKind.DATA_KEY, path, key)

    def _walk_dict(self, node: dict[Any, Any], path: str) -> None:
        kind = next((node[key] for key in _KIND_KEYS if key in node), None)
        if kind == "event":
            self._event_trigger(node, path)
        elif kind == "state":
            self._state_node(node, path)
        for key, value in node.items():
            self._dict_entry(key, value, node, path)
            self.walk(value, f"{path}.{key}")

    def _dict_entry(self, key: Any, value: Any, node: dict[Any, Any], path: str) -> None:
        """Judge one ``key: value`` pair of a dict node."""
        if not isinstance(key, str) or not isinstance(value, str):
            return
        if key in _SERVICE_CALL_KEYS:
            if value == SELECT_OPTION_SERVICE:
                self._select_option_call(node, path)
            elif _LEGACY_SERVICE_CALL.search(value) is not None:
                self.emit(FindingKind.SERVICE, f"{path}.{key}", value, detail_text=_service_detail_text(value, node))
        elif key == "event" and value in LEGACY_FIRED_EVENTS:
            self.emit(FindingKind.EVENT_FIRE, f"{path}.event", value)
        elif key == "domain" and value == LEGACY_DOMAIN and _is_device_node(node):
            self.emit(FindingKind.DEVICE_AUTOMATION, f"{path}.domain", value)

    def _event_trigger(self, node: dict[Any, Any], path: str) -> None:
        # HA's event trigger takes one event type **or a list** of them
        # (``core:.../triggers/event.py`` EVENT_TRIGGER_SCHEMA,
        # ``cv.event_types``); every legacy name in the list is its own finding.
        event_types = _as_names(node.get("event_type"))
        for event_type in event_types:
            if event_type in LEGACY_EVENT_TYPES:
                self.emit(FindingKind.EVENT_TRIGGER, f"{path}.event_type", event_type)
        self._has_loxone_event_trigger = self._has_loxone_event_trigger or "loxone_event" in event_types
        self._has_nfc_trigger = self._has_nfc_trigger or "loxone_nfc_auth" in event_types

    def _select_option_call(self, node: dict[Any, Any], path: str) -> None:
        fields: dict[str, Any] = {}
        for container in _TARGET_KEYS:
            value = node.get(container)
            if isinstance(value, dict):
                fields.update(value)
        option = fields.get("option")
        if not isinstance(option, str) or option not in _sun_option_map():
            return
        for entity_id in _as_names(fields.get("entity_id")):
            if entity_id.startswith("select."):
                self.emit(
                    FindingKind.SELECT_OPTION,
                    path,
                    entity_id,
                    detail_text=(
                        "detail_select_option",
                        {"entity_id": entity_id, "old": option, "new": _sun_option_map()[option]},
                    ),
                )

    def _state_node(self, node: dict[Any, Any], path: str) -> None:
        literals: list[str] = []
        for key in ("to", "state"):
            literals += [item for item in _as_names(node.get(key)) if item in _sun_option_map()]
        if not literals:
            return
        for entity_id in _as_names(node.get("entity_id")):
            if not entity_id.startswith("select."):
                continue
            for literal in literals:
                self.emit(
                    FindingKind.SELECT_OPTION,
                    path,
                    entity_id,
                    detail_text=(
                        "detail_select_state",
                        {"entity_id": entity_id, "old": literal, "new": _sun_option_map()[literal]},
                    ),
                )

    def _walk_string(self, text: str, path: str) -> None:
        for group in dict.fromkeys(_GROUP_REF.findall(text)):  # every group, in order, once per string
            self.emit(FindingKind.GROUP, path, group)
        if _INTEGRATION_ENTITIES.search(text) is not None:
            self.emit(FindingKind.TEMPLATE, path, "integration_entities('loxone')")
        if any(pattern.search(text) is not None for pattern in _PLATFORM_READS):
            self.emit(
                FindingKind.TEMPLATE,
                path,
                LEGACY_DOMAIN,
                detail_text=("detail_platform_attribute", {"legacy_domain": LEGACY_DOMAIN}),
            )
        for pattern in _TRIGGER_DATA_READS:
            for match in pattern.finditer(text):
                key = match.group(1)
                if pattern is _DOT_DATA_READ and (key in _DICT_MEMBERS or key.startswith("__")):
                    continue  # dict access, not a data key (review R2-L7)
                self._data_reads.add((path, key))


def _is_device_node(node: dict[Any, Any]) -> bool:
    """Whether this dict is a device automation node: it names a device or is typed ``device``.

    A bare ``domain: loxone`` pair is nothing - ``logbook.log`` takes a
    ``domain`` field and UI device nodes always carry ``device_id`` (or are
    the ``condition: device`` form). Without this the whole config's string
    pairs would be judged as device automations (review L1).
    """
    return "device_id" in node or any(node.get(key) == "device" for key in _KIND_KEYS)


def _as_names(value: Any) -> list[str]:
    """Return the string name(s) of a field that may hold one name or a list."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple)):
        return [item for item in value if isinstance(item, str)]
    return []


def _is_state_uuid_key(key: str) -> bool:
    """Whether *key* is a whole Loxone uuid, i.e. a §2 per-value payload key.

    Same token rule as the stale sweep (:func:`..stale.leading_uuid`,
    ``foundation.md`` §1.3), imported lazily for the same cycle reason as
    :func:`_sun_option_map`.
    """
    from custom_components.loxone_miniserver.stale import (  # noqa: PLC0415 - cycle guard (see _sun_option_map)
        leading_uuid,
    )

    token = leading_uuid(key)
    return token is not None and token == key.lower()


def _service_detail_text(value: str, node: dict[Any, Any]) -> tuple[str, Mapping[str, str]] | None:
    """Name the wording of a service finding whose line lists the call's own fields.

    `services-and-events.md` §1: the token refresh becomes a no-op alias whose
    only news is that the new session refreshes its own token - and "C.5's
    scanner records what real calls pass", so the field *names* (never values)
    of the call ride along for that one service. Every other service finding
    needs no wording: the call's own name is the whole line (WP-T.2d).
    """
    if value != "loxone.refresh_token":
        return None
    fields: list[str] = []
    for container in _TARGET_KEYS:
        payload = node.get(container)
        if isinstance(payload, dict):
            fields += sorted(str(name) for name in payload)
    if not fields:
        return ("detail_service_no_fields", {"service": value})
    return ("detail_service_fields", {"service": value, "fields": ", ".join(fields)})


def _automation_identity(entity: Any, raw: dict[str, Any]) -> tuple[str, str, str | None]:
    """``(item_id, alias, link)`` of one loaded automation.

    The edit link exists for automations with an ``id`` - the mark of a config
    the UI manages (blueprint instances carry their ``id`` through the
    substitution, ``core:homeassistant/components/blueprint/models.py``
    ``async_substitute`` merges the instance keys); YAML-only items show alias
    and file instead (card deliverable 1).
    """
    entity_id = str(getattr(entity, "entity_id", "") or "")
    automation_id = raw.get("id")
    item_id = automation_id if isinstance(automation_id, str) and automation_id else entity_id
    alias = raw.get("alias") if isinstance(raw.get("alias"), str) else ""
    link = f"/config/automation/edit/{automation_id}" if isinstance(automation_id, str) and automation_id else None
    return item_id, alias or entity_id, link


def _script_identity(entity: Any, raw: dict[str, Any]) -> tuple[str, str, str | None]:
    """``(item_id, alias, link)`` of one loaded script: scripts always carry the edit link."""
    entity_id = str(getattr(entity, "entity_id", "") or "")
    object_id = entity_id.partition(".")[2] or entity_id
    alias = raw.get("alias") if isinstance(raw.get("alias"), str) else ""
    return object_id, alias or object_id, f"/config/script/edit/{object_id}"


def _component_findings(
    hass: HomeAssistant,
    component_key: str,
    source: FindingSource,
    identity: Callable[[Any, dict[str, Any]], tuple[str, str, str | None]],
) -> list[Finding]:
    """Scan every loaded entity of one script/automation component that is loaded."""
    component = hass.data.get(component_key)
    entities: Iterable[Any] = getattr(component, "entities", ())
    findings: list[Finding] = []
    for entity in entities:
        raw = getattr(entity, "raw_config", None)
        if not isinstance(raw, dict):
            continue
        item_id, alias, link = identity(entity, raw)
        findings += scan_config(raw, source=source, item_id=item_id, alias=alias, link=link)
    return findings


def _yaml_sensor_findings(hass: HomeAssistant) -> list[Finding]:
    """Registry records of the legacy YAML platform: ``platform == loxone``, no config entry.

    They are outside the takeover by definition - a config entry move cannot
    reach them (``storage-layout.md`` §3, R8 §2.4) - so each is listed. The
    detail is the record's domain alone: the sentence around it is a report
    text, translated where the line is rendered (:func:`_detail`), so no
    English prose is frozen into a finding (WP-T.2c, WP-T.2d).
    """
    return [
        Finding(
            kind=FindingKind.YAML_SENSOR,
            source=FindingSource.REGISTRY,
            item_id=record.entity_id,
            alias=record.entity_id,
            path=None,
            detail=record.domain,
            link=None,
            detail_text=("yaml_detail", {"domain": record.domain}),
        )
        for record in er.async_get(hass).entities.values()
        if record.platform == LEGACY_DOMAIN and record.config_entry_id is None
    ]


def _not_continued_findings(hass: HomeAssistant) -> list[Finding]:
    """C.3's "not continued" records of every taken-over entry (``adopt.py``, §3a)."""
    findings: list[Finding] = []
    for entry in hass.config_entries.async_entries(DOMAIN):
        record = entry.data.get(TAKEOVER_DATA_KEY)
        if not isinstance(record, dict):
            continue
        stored = record.get(TAKEOVER_KEY_NOT_CONTINUED)
        if not isinstance(stored, list):
            continue
        for item in stored:
            if not isinstance(item, str) or ": " not in item:
                continue
            entity_id, reason = item.split(": ", 1)
            findings.append(
                Finding(
                    kind=FindingKind.NOT_CONTINUED,
                    source=FindingSource.REGISTRY,
                    item_id=entity_id,
                    alias=entity_id,
                    path=None,
                    detail=reason,
                    link=None,
                    entry_id=entry.entry_id,
                )
            )
    return findings


def _select_target_is_taken_over(hass: HomeAssistant, finding: Finding) -> bool:
    """Whether this finding survives the registry check (everything but ``select_option`` always does).

    The B.17 rename only bites on the *sun-automation* select taken over from
    the old integration: same platform, a takeover record on its config entry
    (``adopt.py``) and the ``sun_automation`` translation key (``select.py``).
    A radio or lightscene select keeps the owner's own option names - an
    output called ``Off`` is a valid option B.17 did not rename - and a select
    of any other integration never had the old capitalised values.
    """
    if finding.kind is not FindingKind.SELECT_OPTION:
        return True
    from custom_components.loxone_miniserver.select import (  # noqa: PLC0415 - cycle guard (see _sun_option_map)
        SUN_AUTOMATION_TRANSLATION_KEY,
    )

    entity_id = finding.detail.partition(":")[0]
    record = er.async_get(hass).async_get(entity_id)
    if (
        record is None
        or record.platform != DOMAIN
        or record.config_entry_id is None
        or record.translation_key != SUN_AUTOMATION_TRANSLATION_KEY
    ):
        return False
    entry = hass.config_entries.async_get_entry(record.config_entry_id)
    return entry is not None and isinstance(entry.data.get(TAKEOVER_DATA_KEY), dict)


# --------------------------------------------------------------------- the issue


def _takeover_record(entry: LoxoneConfigEntry) -> Mapping[str, Any] | None:
    """Return the entry's ``data.takeover`` record, or ``None`` on a plain entry."""
    record = entry.data.get(TAKEOVER_DATA_KEY)
    return record if isinstance(record, dict) else None


def _issue_id(entry_id: str) -> str:
    """Return the entry-scoped review issue id (``services-and-events.md`` §4)."""
    return f"{ISSUE_KEY_REVIEW}_{entry_id}"


async def _async_report_texts(hass: HomeAssistant) -> Mapping[str, str]:
    """Return this language's ``common`` translations for the domain.

    The review's report pieces (kind headers, advice lines, the service
    replacement table, ``more`` and ``group_area``) are runtime texts, not
    issue fields: the hassfest issues schema allows only ``title``,
    ``short_title`` and one of ``description``/``fix_flow`` under an issue
    (WP-CI.3), so they live in ``common`` — the category core itself reads at
    runtime (``media_source/models.py``). Only this integration's own
    category is needed; the fetch is bounded to the domain so it never pulls
    the full component catalog. A failure to load is never fatal: an empty
    catalog falls back to the keys.
    """
    if not async_translations_loaded(hass, {DOMAIN}):
        await async_get_translations(hass, hass.config.language, "common", {DOMAIN})
    return async_get_cached_translations(hass, hass.config.language, "common", DOMAIN)


async def async_setup_scanner(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Watch for reloads and re-scan - takeover entries only, and never writing anything.

    Registered during entry setup; the first scan runs when Home Assistant has
    finished starting (the automation and script components may not be loaded
    yet at integration setup, R8 §4.3), then again on every
    ``automation_reloaded`` and a short moment after every ``script.reload``
    call service call (module docstring). Subscriptions end with the entry
    through ``entry.async_on_unload``.
    """
    if _takeover_record(entry) is None:
        return

    @callback
    def _rescan(_event: Event | None = None) -> None:
        async_schedule_review(hass, entry)

    @callback
    def _at_started(_hass: HomeAssistant) -> None:
        # ``async_at_started`` awaits what its callback returns; the scan itself
        # is its own entry task, so the start hook completes immediately.
        _rescan()

    cancel_debounce: list[Callable[[], None]] = []

    @callback
    def _delayed_rescan(_now: datetime) -> None:
        cancel_debounce.clear()
        async_schedule_review(hass, entry)

    @callback
    def _script_reload_called(_event: Event[Any]) -> None:
        # 2026.11 has no ``script_reloaded`` event (module docstring): the
        # filtered call_service event is the signal. A pending debounce is
        # restarted, so a burst of reloads rebuilds the list once.
        for cancel in cancel_debounce:
            cancel()
        cancel_debounce.append(async_call_later(hass, SCRIPT_RESCAN_DEBOUNCE_SECONDS, _delayed_rescan))

    @callback
    def _is_script_reload(data: Mapping[str, Any]) -> bool:
        # core calls the filter with the event **data** dict (core.py:1724).
        return cast("bool", data["domain"] == "script" and data["service"] == "reload")

    @callback
    def _cancel_pending_debounce() -> None:
        for cancel in cancel_debounce:
            cancel()
        cancel_debounce.clear()

    entry.async_on_unload(start.async_at_started(hass, _at_started))
    entry.async_on_unload(hass.bus.async_listen(EVENT_AUTOMATION_RELOADED, _rescan))
    entry.async_on_unload(
        hass.bus.async_listen(EVENT_CALL_SERVICE, _script_reload_called, event_filter=_is_script_reload)
    )
    entry.async_on_unload(_cancel_pending_debounce)


def async_schedule_review(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Rebuild this entry's review as an entry task - the one way to ask C.5 for a fresh list.

    From the moment the takeover is ``done`` the scanner owns ``takeover_review``:
    reloads, restarts and B.7's late "not continued" line all go through here,
    so the issue never returns as C.3's unfixable placeholder behind the
    scanner's back (review H2).
    """
    entry.async_create_task(
        hass,
        _async_apply_review_and_offer_finish(hass, entry),
        name=f"{DOMAIN} takeover review {entry.entry_id}",
    )


async def _async_apply_review_and_offer_finish(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Rebuild the review, and let C.4 offer the finish when this pass closed it.

    Deleting ``takeover_review`` is what lifts owner decision Q2, and the
    fix flow runs C.4's refresh when its Submit closes the review - but a
    close this task does on its own (the last finding fixed, the notices
    accepted long ago) left the finish card waiting for the next setup
    (WP-CI.3 review round 2, item 2). Same check as ``_review``: no open
    items and no issue means this pass just closed it.
    """
    open_items, _ = await _async_apply_review(hass, entry)
    if open_items or ir.async_get(hass).async_get_issue(DOMAIN, _issue_id(entry.entry_id)) is not None:
        return
    # Local import: ``issues`` pulls ``stale``, which pulls this package back
    # in - the ring is broken here, as in ``TakeoverReviewFlow._review``.
    from .issues import async_refresh_takeover_issues  # noqa: PLC0415 - scanner <-> issues ring

    await async_refresh_takeover_issues(hass, entry)


async def async_render_findings(hass: HomeAssistant, entry: LoxoneConfigEntry) -> str:
    """Return the Markdown finding list this entry's review shows right now.

    The one renderer of the ``findings`` placeholder (review M5): the C.3
    adoption and finish paths write the issue before the at-started scan has
    run, and a bare count no longer fits the description - every writer of
    the body passes through here, so the issue never shows the owner a
    number where the list belongs.
    """
    scan = await async_scan(hass)
    translations = await _async_report_texts(hass)
    return _render_findings(_open_findings(scan, entry), translations) or _none(translations)


def _open_findings(scan: list[Finding], entry: LoxoneConfigEntry) -> list[Finding]:
    """Return the scan items that hold this entry's review open (install-wide and own ones).

    The dropped-group leftovers are not among them: with nothing to fix they
    are an accepted notice, not a finding - the ``{dropped_groups}`` bullet
    lists them and Submit clears them (review R2-L5).
    """
    return [
        finding
        for finding in scan
        if finding.kind is not FindingKind.NOT_CONTINUED
        and not (finding.kind is FindingKind.GROUP and finding.source is FindingSource.REGISTRY)
        and finding.entry_id in ("", entry.entry_id)
    ]


def _live_not_moved_lines(hass: HomeAssistant, record: Mapping[str, Any]) -> list[str]:
    """Return the refusal lines still standing, plus the stored collisions while the legacy entry stands.

    The refusal list (``TAKEOVER_KEY_NOT_MOVED``) is written once by the
    adoption and never retried (WP-C.3 review r2, finding 4), so without this
    the review could never close: its own text tells the owner to remove the
    legacy entry, which deletes exactly those records, yet the stored list kept
    naming them, C.5 kept the review open and with it the K-17 cleanup gate
    (WP-C.4 review r2, finding M5, probe P11). Two prunings only, both read
    from current registry state; the stored record is not rewritten (this is
    the review's view, rebuilt fresh like the scan list above it):

    * the legacy entry is gone → every line is gone with it: core deletes what
      is still linked when an entry leaves, and the collisions' question -
      keep the old entry, or lose the fresh record it was settled against -
      died with it. The review's own text promises it "closes itself once
      every list on it runs empty", and owner decision Q2 offers the finish
      card only over a closed review: kept past the entry they refer to, the
      stored collisions could never be cleared and the takeover could never
      close its review (WP-C.9 review, scanner note);
    * otherwise a refusal names an entity id (before the first ``": "``, the
      entity lines) or, for a device, the legacy identifier value the adoption
      stored (``adopt._device_label``): it stands while that record still
      lives under the legacy entry and drops once it is removed or moved off
      it.

    Collisions (``TAKEOVER_KEY_COLLISIONS``) are history - the fresh record
    was removed by the adoption itself, so no registry check can find it and
    prune a line this way - while the legacy entry stands the removal is what
    the review tells the owner about and keeps the review open (C.5 owns that
    gate); once the entry is gone the line goes with it, as above.
    """
    legacy_id = record.get(TAKEOVER_KEY_LEGACY_ENTRY_ID)
    legacy = hass.config_entries.async_get_entry(legacy_id) if isinstance(legacy_id, str) else None
    collisions = [item for item in record.get(TAKEOVER_KEY_COLLISIONS, ()) if isinstance(item, str)]
    if legacy is None:
        return []
    ent_reg = er.async_get(hass)
    live_devices = {
        value
        for device in dr.async_entries_for_config_entry(dr.async_get(hass), legacy.entry_id)
        for domain, value in device.identifiers
        if domain == LEGACY_DOMAIN
    }
    refusals: list[str] = []
    for raw in record.get(TAKEOVER_KEY_NOT_MOVED, ()):
        if not isinstance(raw, str) or ": " not in raw:
            continue  # a line that names no record cannot hold the review open either
        subject = raw.split(": ", 1)[0]
        if "." in subject:  # an entity id: the entity lines of adopt's result lists
            holder = ent_reg.async_get(subject)
            alive = holder is not None and holder.config_entry_id == legacy.entry_id
        else:  # a device legacy identifier value: the device lines
            alive = subject in live_devices
        if alive:
            refusals.append(raw)
    return [*refusals, *collisions]


async def _async_apply_review(
    hass: HomeAssistant,
    entry: LoxoneConfigEntry,
    *,
    accept_not_continued: bool = False,
) -> tuple[int, int]:
    """Rebuild or remove this entry's ``takeover_review`` issue; return ``(open items, not moved)``.

    The issue exists while the owner has something open: a scan finding, a
    record the adoption could not move (or had to remove - the collisions, so
    the review keeps saying "keep the old entry"), or an accepted notice not
    yet read once - a "not continued" record or the dropped groups.
    *accept_not_continued* is the fix flow's "I have read these"; the marker
    it writes (``review_closed``) covers both notice kinds, so reloads and
    restarts never undo it and Submit closes the review over them (review
    R2-L5) - the scan findings are decided by the scan, never here. Before
    adoption finishes the issue is C.3's placeholder and stays as it is.
    After WP-C.4's finish the phase is ``finished`` and the scan keeps
    owning the review: finishing the takeover (removing the legacy entry)
    does not answer an open scan finding, and an empty review must still
    close itself.
    """
    record = _takeover_record(entry)
    if record is None or record.get(TAKEOVER_KEY_PHASE) not in GATE_CLOSED_PHASES:
        return (0, 0)
    # the fix flow's Submit and the marker it wrote are the same decision:
    # once read, the notices never hold the review open again (the marker is
    # cleared only when the "not continued" list changes, in B.7's late path).
    accepted = accept_not_continued or record.get(TAKEOVER_KEY_REVIEW_CLOSED) is True
    scan = await async_scan(hass)
    open_items = _open_findings(scan, entry)
    translations = await _async_report_texts(hass)
    dropped_groups = _dropped_group_lines(hass, scan, entry, translations)
    not_moved = _live_not_moved_lines(hass, record)
    not_continued = [item for item in record.get(TAKEOVER_KEY_NOT_CONTINUED, []) if isinstance(item, str)]
    notices = bool(not_continued) or bool(dropped_groups)
    if accept_not_continued and not open_items and not not_moved and notices:
        _mark_review_closed(hass, entry)
    if not open_items and not not_moved and (not notices or accepted):
        ir.async_delete_issue(hass, DOMAIN, _issue_id(entry.entry_id))
        return (0, len(not_moved))
    ir.async_create_issue(
        hass,
        DOMAIN,
        _issue_id(entry.entry_id),
        config_entry_id=entry.entry_id,
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_KEY_REVIEW,
        translation_placeholders={
            "findings": _render_findings(open_items, translations) or _none(translations),
            "dropped_options": _dropped_options(hass, entry) or _none(translations),
            "dropped_groups": ", ".join(dropped_groups) or _none(translations),
            "not_continued": ", ".join(not_continued) or _none(translations),
            "not_moved": ", ".join(not_moved) or _none(translations),
        },
        data={ISSUE_DATA_ENTRY_ID: entry.entry_id},
    )
    return (len(open_items), len(not_moved))


def _mark_review_closed(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Remember that the owner accepted the "not continued" notices (fix flow only)."""
    record: dict[str, Any] = dict(_takeover_record(entry) or {})
    record[TAKEOVER_KEY_REVIEW_CLOSED] = True
    hass.config_entries.async_update_entry(entry, data={**entry.data, TAKEOVER_DATA_KEY: record})


def _dropped_options(hass: HomeAssistant, entry: LoxoneConfigEntry) -> str:
    """Return the dropped stored options the review names (``storage-layout.md`` §1, as C.3 lists them).

    Recomputed from the legacy entry while it exists; afterwards the text the
    adoption stored in the takeover record (review M4) is used - the issue's
    own placeholders cannot be trusted, because core restores this
    non-persistent issue after a restart with ``translation_placeholders=None``
    (the same trap WP-B.7 review r4, finding A hit).

    An empty list returns ``""``; the caller renders the translated "none".
    A record from an earlier release may hold the English literal
    :data:`LEGACY_NONE_TEXT` for that empty list: it is read as empty, so it
    is shown in the owner's language too, and the record is left as it is.
    """
    record = _takeover_record(entry) or {}
    legacy_id = record.get(TAKEOVER_KEY_LEGACY_ENTRY_ID)
    legacy = hass.config_entries.async_get_entry(legacy_id) if isinstance(legacy_id, str) else None
    if legacy is not None:
        return ", ".join(key for key in DROPPED_OPTION_KEYS if key in legacy.options)
    stored = record.get(TAKEOVER_KEY_DROPPED_OPTIONS)
    return stored if isinstance(stored, str) and stored != LEGACY_NONE_TEXT else ""


def _render_findings(findings: list[Finding], translations: Mapping[str, str]) -> str:
    """Render the findings as Markdown, grouped by kind and capped at :data:`MAX_LISTED_FINDINGS`."""
    lines: list[str] = []
    listed = 0
    for kind in KIND_ORDER:
        group = [finding for finding in findings if finding.kind is kind]
        if not group or listed >= MAX_LISTED_FINDINGS:
            continue
        take = group[: MAX_LISTED_FINDINGS - listed]
        listed += len(take)
        lines.append(f"**{_t(translations, f'kind.{kind}')} ({len(group)})** - {_t(translations, f'advice.{kind}')}")
        lines += [f"- {_render_line(finding, translations)}" for finding in take]
        lines.append("")
    if len(findings) > MAX_LISTED_FINDINGS:
        lines.append(_t(translations, "more", count=str(len(findings) - MAX_LISTED_FINDINGS)))
    return "\n".join(lines).strip()


#: Characters that would break the Markdown line an owner's alias is placed
#: into (an alias ``Alarm ] [ * `hot``` is free text the owner chose). [D]
_MD_ESCAPE = str.maketrans({"[": r"\[", "]": r"\]", "*": r"\*", "`": r"\`"})


def _render_line(finding: Finding, translations: Mapping[str, str]) -> str:
    """One finding as a Markdown item: link or alias and file, plus the replacement."""
    alias = finding.alias.translate(_MD_ESCAPE)
    head = (
        f"[{alias}]({finding.link})"
        if finding.link is not None
        else f"**{alias}** ({_source_file(finding, translations)})"
    )
    location = f" {_t(translations, 'at_path', path=finding.path)}" if finding.path else ""
    if finding.kind is FindingKind.SERVICE:
        key = f"services.{finding.detail.partition(' ')[0].replace('.', '_')}"
        advice = _t(translations, key)
        if advice == key:  # no replacement named for this service: the honest general advice
            advice = _t(translations, "services.other")
    else:
        advice = ""
    joined = f"{head}{location}: {_detail(finding, translations)}"
    return f"{joined} - {advice}" if advice else joined


def _detail(finding: Finding, translations: Mapping[str, str]) -> str:
    """Return what one line reports, in the owner's language where the scanner wrote prose.

    A finding without *detail_text* names an identifier, a service name or a
    stored reason: there is nothing around it to translate. The others carry
    the catalog key of their wording and the values it interpolates, so each
    language can put them in its own order (WP-T.2d).
    """
    if finding.detail_text is None:
        return finding.detail
    key, values = finding.detail_text
    return _t(translations, key, **values)


def _source_file(finding: Finding, translations: Mapping[str, str]) -> str:
    """Return the file or store the issue names for a finding without an edit link."""
    if finding.source is FindingSource.AUTOMATION:
        return _AUTOMATION_FILE
    if finding.source is FindingSource.SCRIPT:
        return _SCRIPT_FILE
    if finding.kind is FindingKind.GROUP:
        return _t(translations, "source_groups")  # live group states: no registry, no file (review M6)
    return _t(translations, "source_registry")


async def async_render_none(hass: HomeAssistant) -> str:
    """Return the translated text the review shows for an empty list (``common.takeover_review_none``).

    For the C.3 writers in :mod:`.adopt`, which fill the review before the
    scanner owns it: every empty placeholder reads the same word in the
    owner's language.
    """
    return _none(await _async_report_texts(hass))


def _none(translations: Mapping[str, str]) -> str:
    """Return the translated "none"; the English key is the safety net, as for every report text."""
    return _t(translations, "none")


#: The data-only shape of every report piece that interpolates a value: the
#: placeholders of the catalog text and nothing else - no word of prose, no
#: English to leave behind (hard rule 9). Each one is what a missing
#: translation falls back to (:func:`_t`), so the owner still sees the action
#: path, the entity id, the domain and the option values the line exists to
#: report (WP-T.2d, review T.2c item 2).
_DATA_ONLY: Final[Mapping[str, str]] = {
    "at_path": "`{path}`",
    "detail_platform_attribute": "{legacy_domain}",
    "detail_select_option": "{entity_id}: {old} -> {new}",
    "detail_select_state": "{entity_id}: {old} -> {new}",
    "detail_service_fields": "{service} ({fields})",
    "detail_service_no_fields": "{service}",
    "group_area": "{group} ({area})",
    "more": "{count}",
    "yaml_detail": "{domain}",
}


def _t(translations: Mapping[str, str], key: str, **values: str) -> str:
    """One short explanation of the review, in the owner's language, with *values* filled in.

    The report pieces are flat ``common`` slugs (WP-CI.3): the dotted report
    key becomes one slug, so ``kind.service`` reads
    ``takeover_review_kind_service``. A piece that interpolates a value the
    owner acts on - the path of the action, an entity domain - falls back to
    its data-only shape (:data:`_DATA_ONLY`) rather than to its key, so a
    catalog that failed to load costs the sentence and never the value; only a
    piece that interpolates nothing, or has no data-only shape, shows its key
    (WP-T.2d, review T.2c item 2).
    """
    text = translations.get(
        f"component.{DOMAIN}.common.takeover_review_{key.replace('.', '_')}", _DATA_ONLY.get(key, key)
    )
    return text.format(**values) if values else text


# ---------------------------------------------------------------------- fix flow


class TakeoverReviewFlow(RepairsFlow):
    """Re-scan and close ``takeover_review`` when nothing is open; otherwise show what remains."""

    async def async_step_init(self, user_input: None = None) -> RepairsFlowResult:  # noqa: ARG002 - the flow step signature
        """Re-scan and either close the issue or list what is still open."""
        return await self._review(submitted=False)

    async def async_step_takeover_review(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        """On submit: re-scan again; an owner pressing Submit accepts the "not continued" notices."""
        return await self._review(submitted=user_input is not None)

    def _entry(self) -> LoxoneConfigEntry | None:
        data = self.data or {}
        entry_id = data.get(ISSUE_DATA_ENTRY_ID)
        if not isinstance(entry_id, str):
            return None
        entry = self.hass.config_entries.async_get_entry(entry_id)
        return entry if entry is not None and _takeover_record(entry) is not None else None

    async def _review(self, *, submitted: bool) -> RepairsFlowResult:
        entry = self._entry()
        if entry is None:
            return self.async_abort(reason="entry_not_found")
        open_items, _ = await _async_apply_review(self.hass, entry, accept_not_continued=submitted)
        issue = ir.async_get(self.hass).async_get_issue(DOMAIN, _issue_id(entry.entry_id))
        if open_items == 0 and issue is None:
            # Nothing open: the issue is gone. Let C.4 re-check its own cards
            # now - closing the review is what offers ``takeover_finish``
            # (owner decision Q2, :mod:`.issues`) - and Home Assistant ends
            # the flow for us (``repairs.issue_handler`` deletes the issue on
            # a flow result that is not an abort).
            # Local import: ``issues`` pulls ``stale``, which pulls this
            # package back in - the ring is broken here, as elsewhere in C.
            from .issues import async_refresh_takeover_issues  # noqa: PLC0415 - scanner <-> issues ring

            await async_refresh_takeover_issues(self.hass, entry)
            return self.async_create_entry(title="", data={})
        if issue is None:  # pragma: no cover - apply always recreates an open issue
            return self.async_abort(reason="entry_not_found")
        return self.async_show_form(
            step_id="takeover_review",
            data_schema=probatio.Schema({}),
            description_placeholders=issue.translation_placeholders,
        )


def _review_flow(_hass: HomeAssistant, _issue_id_: str, _data: IssueData) -> RepairsFlow:  # noqa: ARG001 - the registry's factory shape
    """Return the review fix flow; the manager supplies ``hass``, context and data."""
    return TakeoverReviewFlow()


#: The review is fixable from the moment C.5 owns it; B.29's prefix registry
#: dispatches ``takeover_review_<entry>`` here (registered at import like
#: B.29's own key, so the flow answers whenever the issue does).
register_fix_flow(ISSUE_KEY_REVIEW, _review_flow)
