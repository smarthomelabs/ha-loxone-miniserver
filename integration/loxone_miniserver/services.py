"""The domain's actions, registered once for the whole Home Assistant run (WP-B.28).

Registration lives in :func:`async_setup_services`, called from ``async_setup``
and never from ``async_setup_entry``; services are never removed on unload
(R7 ``action-setup``: they belong to the domain, not to a config entry, so an
unloaded Miniserver still has its actions — they answer with the translated
``entry_not_loaded`` instead of disappearing under an automation's feet).

The two raw-command actions are the escape hatch for a control this
integration does not model (``services-and-events.md`` §1). They are
admin-only, the target must be a control of a loaded entry of this domain, and
the call is **validated** before anything goes out: ``_resolve_target`` for
the target, :func:`aioloxone.validate_command_path` for the value. There is
deliberately **no per-control command allow-list** — the rule as decided
(K-48, owner decision O7) is uuid-exists plus value-validated, and a list may
replace the value validation only when the library publishes one; inventing a
protocol table here is forbidden (AGENTS.md rule 3). The value rules are the
library's own since aioloxone 0.2.0, so this module translates a refusal
instead of spelling one.

Every action awaits the Miniserver's reply (R7 ``action-exceptions``,
``foundation.md`` §4): the entity actions ride the entity methods' command
path (WP-B.5 :func:`.commands.async_send`), and :func:`_send_raw` calls the
session's ``command`` / ``secured_command`` directly — the same two library
calls, mapped by :func:`_translate_service_error`: :func:`.commands.translate_error`'s
rows, spelled differently where no entity stands behind the call. A locked
control has no decoded holder to name, so it maps to the generic
``control_locked`` (the library refuses a ``jLocked`` control before anything
is sent, ``foundation.md`` §5), and a path the library refuses is the caller's
*value*, ``command_value_invalid``, not a typed builder's bad argument.

``Code 200`` proves nothing [O ``F#27`` — "climate command casing is
case-insensitive on hardware", caveat: an unknown command answers
``Code 200`` with value ``"0"``]. A raw command cannot know which state would
confirm it, so it returns the reply's LL ``Code`` as its (optional) response
and documents that the code is a receipt, not proof; the state stays what
the Miniserver pushed.

The visualisation password of ``send_secured_command`` rides only the
library's ``secured_command`` (CG-F12-2): it enters no log line, no
``repr`` and no error text; a refused code surfaces as the caller's
``secured_command_invalid_code`` error (``services-and-events.md`` §1).
"""

from typing import TYPE_CHECKING, Any, Final, Literal, cast

import probatio
from aioloxone import (
    Command,
    ErrorReason,
    LoxoneArgumentError,
    LoxoneConnectionError,
    LoxoneError,
    LoxoneLockedError,
    LoxoneSecuredCodeError,
    LoxoneTimeoutError,
    LoxoneUnsupportedError,
    validate_command_path,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_DEVICE_ID, ATTR_ENTITY_ID, ENTITY_MATCH_ALL, Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceNotSupported,
    ServiceValidationError,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers import target as target_helpers
from homeassistant.helpers.service import async_register_admin_service, async_register_platform_entity_service

from .const import DOMAIN
from .cover import LoxoneJalousieCover, has_sun_automation, has_tilt
from .features import Feature

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine

    from aioloxone.structure import Control
    from homeassistant.helpers.entity import Entity
    from homeassistant.helpers.typing import VolDictType

    from .runtime import LoxoneConfigEntry

#: The response key of the raw-command actions: the LL ``Code`` of the reply —
#: a receipt, never proof the command existed or took effect [O ``F#27``].
ATTR_COMMAND_CODE: Final = "code"

#: Legacy field names accepted as aliases during the deprecation period
#: (``services-and-events.md`` §1). ``uuid``, ``value`` and ``code`` are also
#: the new spellings, so only ``device`` was renamed — to ``entity_id``,
#: because the legacy field held an entity id; using it raises the
#: ``legacy_field_device`` repair pointing at the new name.
FIELD_DEVICE: Final = "device"
FIELD_CONFIG_ENTRY_ID: Final = "config_entry_id"
FIELD_UUID: Final = "uuid"
FIELD_VALUE: Final = "value"
FIELD_CODE: Final = "code"

#: Every field that may name the target of a raw-command action; exactly one
#: is required (a schema error otherwise, never a guess about which one won).
_TARGET_FIELDS: Final = (FIELD_UUID, ATTR_DEVICE_ID, ATTR_ENTITY_ID, FIELD_DEVICE)


# ------------------------------------------------------------------- error translation


#: The only keys the raw-command path can fail with: like ``commands.CommandErrorKey``,
#: a ``Literal`` so no call site can hand ``_fail`` a dynamic key (the AST check
#: cannot see through a helper's argument — review round 2, finding M1).
type ServiceErrorKey = Literal[
    "secured_command_invalid_code",
    "command_timeout",
    "not_connected",
    "command_failed",
]


def _fail(key: ServiceErrorKey) -> HomeAssistantError:
    """Return a translated ``HomeAssistantError`` for ``key``."""
    return HomeAssistantError(translation_domain=DOMAIN, translation_key=key)


def _translate_service_error(  # noqa: PLR0911 - one branch per contract error class
    err: LoxoneError,
) -> HomeAssistantError:
    """Map one library error to its translated Home Assistant error, most specific class first.

    The rows are :func:`.commands.translate_error`'s (``foundation.md`` §5,
    contract §Errors), and three rows differ because no entity stands behind a
    raw command. There is no decoded lock that could name the holder, so
    ``jLocked`` maps to the generic ``control_locked`` (a pre-send refusal of a
    read-only control is ``control_read_only`` in both tables). There is no typed builder
    choosing the argument either, so a ``LoxoneArgumentError`` — a command path
    the library refused **before** the wire — means the caller picked a bad
    *value*: B.28's ``command_value_invalid`` (P.8 review M4), where the entity
    path's :func:`.commands.translate_error` says ``command_argument_invalid``.
    A refused visualisation password carries this domain's own
    ``secured_command_invalid_code`` key — not B.20's ``invalid_code``, whose
    text reads "for this alarm" while a raw command addresses any secured
    control (review F9); the password itself is in no message (contract
    CG-F12-2: it never reaches the error).
    """
    if isinstance(err, LoxoneArgumentError):
        return ServiceValidationError(translation_domain=DOMAIN, translation_key="command_value_invalid")
    if isinstance(err, LoxoneLockedError):
        key = "control_locked" if err.reason == ErrorReason.J_LOCKED else "control_read_only"
        return ServiceValidationError(translation_domain=DOMAIN, translation_key=key)
    if isinstance(err, LoxoneSecuredCodeError):
        return _fail("secured_command_invalid_code")
    if isinstance(err, LoxoneUnsupportedError) and err.reason == ErrorReason.SECURED_CONTROL:
        return ServiceValidationError(translation_domain=DOMAIN, translation_key="secured_code_required")
    if isinstance(err, LoxoneTimeoutError):
        return _fail("command_timeout")
    if isinstance(err, LoxoneConnectionError):
        return _fail("not_connected")
    return _fail("command_failed")


# ------------------------------------------------------------------- target resolution


def _loaded_entry(hass: HomeAssistant, entry_id: str) -> LoxoneConfigEntry:
    """Return the loaded entry ``entry_id`` addresses; anything else is ``entry_not_loaded``.

    An unknown id, another integration's entry and a disabled or not-yet-ready
    entry all read the same way to the caller: nothing of that Miniserver can
    be reached right now.
    """
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="entry_not_loaded")
    return cast("LoxoneConfigEntry", entry)


def _loaded_entries(hass: HomeAssistant) -> list[LoxoneConfigEntry]:
    """Every loaded entry of this domain — the candidate Miniservers of a target search."""
    return [
        cast("LoxoneConfigEntry", entry)
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    ]


def _control_by_uuid(entry: LoxoneConfigEntry, uuid: str) -> Control | None:
    """Find the control of ``entry`` addressed by ``uuid``, by file key or command uuid.

    Parents and sub-controls both count (:attr:`Structure.all_controls` —
    the parents alone under-count a real project by more than half). A
    caller who knows the block from the structure file or the legacy
    attributes carries its plain uuid; commands ride the **command** uuid
    (``foundation.md`` §4), so a match on :attr:`Control.uuid` resolves to
    :attr:`Control.uuid_action` instead of sending somewhere the Miniserver
    will not answer.
    """
    for control in entry.runtime_data.structure.all_controls.values():
        if uuid in (control.uuid, control.uuid_action):
            return control
    return None


def _resolve_target(hass: HomeAssistant, call: ServiceCall) -> tuple[LoxoneConfigEntry, str]:
    """Resolve the call's target to ``(entry, command uuid)`` or refuse with a translated error.

    [D] ``services-and-events.md`` §1: the target must be a control this
    entry knows — an unknown uuid is an error, never a blind send. A device
    or entity target names its own entry; ``config_entry_id`` restricts or
    names the entry for a uuid; a uuid given alone searches the loaded
    entries — exactly one hit wins, several are ``ambiguous_target`` (uuids
    can repeat across Miniservers, the ``duplicate_uuid_across_miniservers``
    case), none is ``uuid_not_in_structure``.
    """
    if FIELD_CONFIG_ENTRY_ID in call.data:
        entry = _loaded_entry(hass, call.data[FIELD_CONFIG_ENTRY_ID])
        if FIELD_UUID in call.data:
            control = _control_by_uuid(entry, call.data[FIELD_UUID])
            if control is None:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="uuid_not_in_structure",
                    translation_placeholders={"uuid": call.data[FIELD_UUID]},
                )
            return entry, control.uuid_action
        # A device or entity target names its own entry; the caller may pin it
        # here, so the same entry has to come back out of the registries.
        resolved_entry, command_uuid = _resolve_registry_target(hass, call)
        if resolved_entry.entry_id != entry.entry_id:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="device_not_loxone",
                translation_placeholders={"device_id": _registry_target(call)},
            )
        return resolved_entry, command_uuid
    if FIELD_UUID in call.data:
        uuid = call.data[FIELD_UUID]
        candidates = _loaded_entries(hass)
        if not candidates:
            # No Miniserver is reachable at all: say so, do not call it a missing uuid.
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="entry_not_loaded")
        hits = [(entry, control) for entry in candidates if (control := _control_by_uuid(entry, uuid)) is not None]
        if not hits:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="uuid_not_in_structure",
                translation_placeholders={"uuid": uuid},
            )
        if len(hits) > 1:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="ambiguous_target",
                translation_placeholders={"uuid": uuid},
            )
        entry, control = hits[0]
        return entry, control.uuid_action
    return _resolve_registry_target(hass, call)


def _registry_target(call: ServiceCall) -> str:
    """Return the device/entity id string of a registry target (the legacy ``device`` alias included)."""
    for field in (ATTR_ENTITY_ID, ATTR_DEVICE_ID, FIELD_DEVICE):
        if (value := call.data.get(field)) is not None:
            if isinstance(value, list):  # two or more ids: several controls, never a first-one-wins
                raise ServiceValidationError(translation_domain=DOMAIN, translation_key="one_target_only")
            return str(value)
    # unreachable: the schema requires exactly one target
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="device_not_loxone",
        translation_placeholders={"device_id": ""},
    )


def _resolve_registry_target(hass: HomeAssistant, call: ServiceCall) -> tuple[LoxoneConfigEntry, str]:
    """Resolve an ``entity_id``/``device_id``/legacy ``device`` target.

    The legacy ``device`` field named an **entity** of the old integration
    (``services-and-events.md`` §1), so a registry target string may be an
    entity id or a device id; whichever it is, it must land on a device of
    this integration. A control device carries its command uuid as its
    identifier (``devices.py``, owner decision D13); the hub device and
    anything else of this domain that names no control is
    ``uuid_not_in_structure`` — the target exists, it is just no control.
    """
    raw = _registry_target(call)
    entity_entry = er.async_get(hass).async_get(raw)
    if entity_entry is not None:
        if entity_entry.device_id is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="device_not_loxone",
                translation_placeholders={"device_id": raw},
            )
        device_id: str | None = entity_entry.device_id
    else:
        device_id = raw
    device = dr.async_get(hass).async_get(device_id) if device_id is not None else None
    if device is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="device_not_loxone",
            translation_placeholders={"device_id": raw},
        )
    identifier = next((value for domain, value in device.identifiers if domain == DOMAIN), None)
    if identifier is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="device_not_loxone",
            translation_placeholders={"device_id": raw},
        )
    entry = _loaded_entry(hass, device.config_entry_id)
    control = _control_by_uuid(entry, identifier)
    if control is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="uuid_not_in_structure",
            translation_placeholders={"uuid": raw},
        )
    return entry, control.uuid_action


# ------------------------------------------------------------------- legacy field repair


#: The renamed alias fields of the raw-command actions and the field each one
#: is replaced by (``services-and-events.md`` §1: the rename carries a repair,
#: the shim in C.6 owns the old *service* names, these fields belong here).
#: The legacy ``device`` field **held an entity id** ("``device`` (an entity of
#: integration ``loxone``)"), so the repair points at ``entity_id``, not at
#: ``device_id`` — an entity id typed into the device selector cannot even be
#: shown there (review F7).
_LEGACY_FIELD_RENAMES: Final = {FIELD_DEVICE: ATTR_ENTITY_ID}


def _note_legacy_fields(hass: HomeAssistant, call: ServiceCall, entry: LoxoneConfigEntry) -> None:
    """Raise the rename repair for every legacy alias field this call used (Goal 5).

    Entry-scoped with the entry id in the issue id (``services-and-events.md``
    §4: several Miniservers can raise the same key), and Home Assistant removes
    it with the entry.
    """
    for field in call.data:
        if field in _LEGACY_FIELD_RENAMES:
            ir.async_create_issue(
                hass,
                DOMAIN,
                f"legacy_field_{field}_{entry.entry_id}",
                config_entry_id=entry.entry_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=f"legacy_field_{field}",
                translation_placeholders={"new_field": _LEGACY_FIELD_RENAMES[field]},
            )


# ------------------------------------------------------------------------ raw actions


async def _send_raw(hass: HomeAssistant, call: ServiceCall, *, secured_code: str | None) -> ServiceResponse:
    """Validate, resolve, send one raw command and await its reply; no fire-and-forget.

    The value is validated and the target resolved before anything reaches the
    socket, so a refusal sends nothing the Miniserver might silently ignore.
    The command carries no read-back: the integration cannot name the state
    that would confirm an arbitrary command, so the honest answer is the
    reply's LL ``Code`` alone [O ``F#27``], with the state left to the pushes.
    """
    # The value is judged **before** the target, as it always was: a call that
    # is invalid on both counts hears about the value. The library's refusal is
    # a ``LoxoneArgumentError`` — a ``LoxoneCommandError``, not a
    # ``HomeAssistantError`` — so it is translated here, before the ``try``
    # below that maps send-time library errors (P.8 review M4/M6, minor 2).
    try:
        value = validate_command_path(call.data[FIELD_VALUE])
    except LoxoneArgumentError as err:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="command_value_invalid") from err
    entry, command_uuid = _resolve_target(hass, call)
    _note_legacy_fields(hass, call, entry)
    session = entry.runtime_data.session
    try:
        command = Command(uuid=command_uuid, action=value)
        if secured_code is None:
            result = await session.command(command)
        else:
            result = await session.secured_command(command, secured_code)
    except LoxoneError as err:
        raise _translate_service_error(err) from err
    return {ATTR_COMMAND_CODE: result.code}


async def _handle_send_command(call: ServiceCall) -> ServiceResponse:
    """``send_command``: one raw command to a control of this integration, reply awaited."""
    return await _send_raw(call.hass, call, secured_code=None)


async def _handle_send_secured_command(call: ServiceCall) -> ServiceResponse:
    """``send_secured_command``: the same through ``secured_command``; the code rides nowhere else."""
    return await _send_raw(call.hass, call, secured_code=call.data[FIELD_CODE])


# ----------------------------------------------------------------- entity actions


def _named_in_call(call: ServiceCall, entity: Entity) -> bool:
    """Whether the caller named ``entity`` itself, as opposed to reaching it through ``all``/area/device/label.

    Home Assistant's own distinction (``helpers/service.py``: "If entity
    explicitly referenced, raise an error", else skip) — review F5 asks the
    Jalousie actions to gate exactly like ``required_features`` does.
    ``all`` is never explicit: core resolves it with no ``referenced`` set at
    all, so every implicit target skips in the same way.
    """
    if call.data.get(ATTR_ENTITY_ID) == ENTITY_MATCH_ALL:
        return False
    referenced = target_helpers.async_extract_referenced_entity_ids(
        call.hass, target_helpers.TargetSelection(call.data), expand_group=True
    )
    return entity.entity_id in referenced.referenced


def _a_named_entity_cannot(call: ServiceCall, entity: Entity, supported: Callable[[LoxoneJalousieCover], bool]) -> bool:
    """Whether another entity the caller named cannot do the action.

    Home Assistant's ``required_features`` check refuses a named entity before
    any entity runs; the per-entity handlers run concurrently, so each one
    checks the whole named set first and only the unfit entity raises.
    """
    referenced = target_helpers.async_extract_referenced_entity_ids(
        call.hass, target_helpers.TargetSelection(call.data), expand_group=True
    ).referenced
    # the whole cover entity set, across every loaded entry; the runtime
    # registry is complete (audit M6: no entity_component read)
    covers = {eid: cover for loaded in _loaded_entries(call.hass) for eid, cover in loaded.runtime_data.covers.items()}
    for entity_id in referenced - {entity.entity_id}:
        other = covers.get(entity_id)
        if other is None:
            continue
        if not isinstance(other, LoxoneJalousieCover) or not supported(other):
            return True
    return False


def _jalousie_action(
    service: str,
    method: str,
    supported: Callable[[LoxoneJalousieCover], bool],
) -> Callable[[Entity, ServiceCall], Coroutine[Any, Any, ServiceResponse]]:
    """Build the handler of one Jalousie sun-automation action.

    The sun automation and quick shade are not ``cover`` feature flags — Home
    Assistant's cover domain has no bit for them — so the feature gate is the
    method's existence and the entity's own check, with Home Assistant's
    ``required_features`` semantics (review F5): an entity the caller **named**
    and that cannot do the action raises — a ``Gate`` or ``Window`` Home
    Assistant's *does not support this action*, a ``Jalousie`` without the
    automation or without slats the cover platform's translated refusal
    (``cover.py``, ``sun_automation_unsupported`` / ``quick_shade_unsupported``)
    — while one only reached through ``all``, an area, a device or a label is
    skipped silently, so an automation over a room never moves half its covers
    and then fails.
    """

    async def handler(entity: Entity, call: ServiceCall) -> ServiceResponse:
        """Run the entity method on a Jalousie that can, refusing only named entities."""
        if not isinstance(entity, LoxoneJalousieCover):
            if _named_in_call(call, entity):
                raise ServiceNotSupported(DOMAIN, service, entity.entity_id)
            return None
        if not supported(entity) and not _named_in_call(call, entity):
            return None
        if supported(entity) and _a_named_entity_cannot(call, entity, supported):
            return None  # that entity's own handler raises; nothing moves (``required_features`` semantics)
        await getattr(entity, method)()
        return None

    return handler


# ------------------------------------------------------------------------ schemas


_ONE_TARGET_MESSAGE = "exactly one of 'uuid', 'device_id', 'entity_id' or 'device' is required"


_ONE_ID_MESSAGE = "one id is required; several ids address several controls"


def _one_id(value: Any) -> str | list[str]:
    """Return the single id behind a target field: a string, or a one-element list.

    A YAML ``target:`` block delivers ids as lists (review F6); the actions
    address **one** control (``services-and-events.md`` §1: the legacy fields
    were one ``uuid`` **or** one ``device``), so one element is unwrapped and
    two are refused — never a first-one-wins.
    """
    if isinstance(value, list) and len(value) == 1:
        value = value[0]
    if isinstance(value, list) and value and all(isinstance(item, str) for item in value):
        return value  # refused with a translated error when the target is resolved (``one_target_only``)
    if not isinstance(value, str):
        raise probatio.Invalid(_ONE_ID_MESSAGE)
    return value


def _raw_command_schema(*, secured: bool) -> probatio.All[Any]:
    """One schema for both raw actions; ``secured`` adds the required visualisation code."""

    def one_target(data: dict[str, Any]) -> dict[str, Any]:
        """Require exactly one target field — never a silent precedence between two."""
        if sum(field in data for field in _TARGET_FIELDS) != 1:
            raise probatio.Invalid(_ONE_TARGET_MESSAGE)
        return data

    fields: VolDictType = {
        probatio.Optional(FIELD_CONFIG_ENTRY_ID): cv.string,
        probatio.Optional(FIELD_UUID): cv.string,
        probatio.Optional(ATTR_DEVICE_ID): _one_id,
        probatio.Optional(ATTR_ENTITY_ID): _one_id,
        probatio.Optional(FIELD_DEVICE): _one_id,
        probatio.Required(FIELD_VALUE): cv.string,
    }
    if secured:
        fields[probatio.Required(FIELD_CODE)] = cv.string
    return probatio.All(probatio.Schema(fields), one_target)


# ------------------------------------------------------------------- registration


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register every action of the domain once, in ``async_setup``, and never remove them.

    R7 ``action-setup``: the actions belong to the domain, so they survive
    unloading the last entry. pylint's ``home-assistant-invalid-setup-services``
    wants this to be a plain ``@callback`` — it awaits nothing (WP-P.2) — and
    the check :func:`tests.quality_scale.checks.check_setup_services_callback`
    pins it. Admin-only registration guards the raw-command escape hatch
    (``services-and-events.md`` §1); the entity actions ride the normal entity
    permissions.
    """
    async_register_admin_service(
        hass,
        DOMAIN,
        "send_command",
        _handle_send_command,
        schema=_raw_command_schema(secured=False),
        supports_response=SupportsResponse.OPTIONAL,
    )
    async_register_admin_service(
        hass,
        DOMAIN,
        "send_secured_command",
        _handle_send_secured_command,
        schema=_raw_command_schema(secured=True),
        supports_response=SupportsResponse.OPTIONAL,
    )
    for service, supported in (
        ("enable_sun_automation", lambda cover: has_sun_automation(cover.control)),
        ("disable_sun_automation", lambda cover: has_sun_automation(cover.control)),
        # quick shade needs the automation (it ends in auto mode) and slats (cover.md §4).
        ("quick_shade", lambda cover: has_sun_automation(cover.control) and has_tilt(cover.control)),
    ):
        async_register_platform_entity_service(
            hass,
            DOMAIN,
            service,
            entity_domain=Platform.COVER,
            func=_jalousie_action(service, f"async_{service}", supported),
            schema={},
        )


#: The actions join the domain setup (``features.py``, R7 ``action-setup``).
FEATURE: Final = Feature(setup_domain=async_setup_services)
