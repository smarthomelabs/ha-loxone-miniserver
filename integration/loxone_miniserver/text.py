"""The ``text`` platform: the virtual text input (WP-B.19, ``docs/spec/entities/text.md``).

One writable text entity per ``TextInput`` block — and exactly one: the
entity's own state *is* the block's text, so no read-only shadow sensor
exists beside it (``text.md`` §1). The value arrives on the block's own
``text`` state ("TextEvent with text", [D Structure File v17 p. 132]),
never on the control address, which only takes writes; a block that
publishes no ``text`` state is unexpected, so it reads its control address
and says so once in the log (``text.md`` §2). The write is the new text
itself as one path segment, ``jdev/sps/io/<uuidAction>/<text>``
[D Structure File v17 p. 133, "Commands: {text}"]: the entity passes the
text **raw** to the library's builder (``TextInput.command_set_text``, the
family's ``text_input_command``), whose output is the final segment the
transport inserts verbatim — that builder is the **only** escaper
(``text.md`` §3, library ``LC-A.9-5``); a second escaper here would turn a
``/`` into ``%252F``. The length limit is the block's ``max_length`` detail
(its ``maxLength`` spelling accepted); only a positive whole number is a
limit, capped at the text platform's maximum, and a longer pushed value is
shown cut to the entity's own limit rather than left stale (``text.md``
§2). The reply proves nothing: what the entity shows is the next ``text``
the Miniserver reports, never the text just sent (``text.md`` §3,
``foundation.md`` §3). ``PARALLEL_UPDATES`` follows ``foundation.md`` §3
(the platform sends commands).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, cast

from aioloxone import Command
from aioloxone.controls.inputs import TextInput
from homeassistant.components.text import TextEntity, TextEntityDescription, TextMode
from homeassistant.const import MAX_LENGTH_STATE_STATE, Platform

from . import platform_setup, unique_ids
from .commands import async_send, loxone_command
from .entity import LoxoneEntity, LoxoneEntityDescription
from .registry import ControlSchema

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aioloxone.structure import Control
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .entity import RawValue
    from .runtime import LoxoneConfigEntry

_LOGGER = logging.getLogger(__name__)

#: commands are serialised per platform; the latency is the accepted cost (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 1

_TEXT_STATE: Final = "text"

#: The detail spellings of the length limit, tried in order: ``max_length`` is
#: the spelling the library's field is named for, ``maxLength`` the alias a
#: structure file may carry instead (``text.md`` §2; which one real files
#: carry is unswept, ``LC-B.19-1``).
_LENGTH_DETAILS: Final = ("max_length", "maxLength")


def _positive_whole_number(value: object) -> int | None:
    """Return ``value`` as a positive whole number, or ``None`` when it is not one.

    A boolean is never a number (``foundation.md`` §7: ``false`` and ``0``
    both mean something, and a limit of ``1`` for ``true`` would be a
    guess); a string is not the number it spells, because this detail names
    a configured integer, not a reading; and a fraction is *no information*
    rather than a truncation, the library's own value-reading rule.
    """
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    if value <= 0 or not float(value).is_integer():
        return None
    return int(value)


def max_length_detail(details: Mapping[str, object]) -> int:
    """Return the text limit of one ``TextInput`` as its details spell it (``text.md`` §2) [O].

    [O] the detail is not listed in the v17 section; it is read off real
    blocks and from the library's field (``aioloxone`` ``controls/inputs.md``
    §TextInput). Both spellings are read because which one a real structure
    file carries is unswept (``LC-B.19-1``); the first valid one wins.
    Anything that is not a positive whole number is no limit at all: a limit of
    zero would leave no text that Home Assistant accepts, so as for a missing
    detail the platform maximum applies. A valid limit above that maximum is
    capped at it.
    """
    for spelling in _LENGTH_DETAILS:
        if (limit := _positive_whole_number(details.get(spelling))) is not None:
            return min(limit, MAX_LENGTH_STATE_STATE)
    return MAX_LENGTH_STATE_STATE


@dataclass(frozen=True, kw_only=True)
class LoxoneTextDescription(LoxoneEntityDescription, TextEntityDescription):
    """A Loxone text input: one writable entity whose reading and writing share the block's text."""


class LoxoneTextEntity(LoxoneEntity, TextEntity):
    """One text per ``TextInput``; what it shows is what the Miniserver reported (``text.md`` §2/§3)."""

    entity_description: LoxoneTextDescription

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Bind the entity; the limit comes from the block's details and is fixed for its life."""
        super().__init__(entry, control, description, device_control=device_control)
        self._attr_native_value = None
        self._attr_native_max = max_length_detail(cast("TextInput", control).details)

    # -------------------------------------------------------------- lifecycle

    def _streams(self) -> dict[str, str]:
        """Read the ``text`` state's own uuid; only a block without one reads the control address (§2).

        The value is not published under the control address, so a control
        that carries no ``text`` state is unexpected: the entity falls back
        to the address — better a value that may arrive there than one that
        never arrives — and one log line reports the block.
        """
        streams = super()._streams()
        if _TEXT_STATE not in streams:
            _LOGGER.warning(
                "%s (%s): the %s publishes no %s state, so the text reads its value at the control address",
                self.control.name,
                self.control.uuid_action,
                self.control.type,
                _TEXT_STATE,
            )
            streams[_TEXT_STATE] = self.control.uuid_action
        return streams

    def _apply(self, name: str, value: RawValue) -> bool:
        """Store the reported text, cut to the entity's limit; keep the last text on a non-text."""
        if name != _TEXT_STATE:
            return super()._apply(name, value)
        decoded = cast("TextInput", self.control).decode(name, value)
        if decoded is None:
            _LOGGER.debug(
                "%s (%s): %s reported %r, which is not text; the reading is untouched",
                self.control.name,
                self.control.uuid_action,
                name,
                value,
            )
            return False
        if len(decoded) > self.max:
            decoded = decoded[: self.max]
        changed = decoded != self._attr_native_value
        super()._apply(name, value)
        self._attr_native_value = decoded
        return changed

    # ----------------------------------------------------------------- writing

    @loxone_command
    async def async_set_value(self, value: str) -> None:
        """Send the raw text through the library's builder at the control address, awaiting its reply (§3).

        Nothing is escaped here: ``command_set_text`` is the one escaper, and
        an entity-side pass would double-encode (``text.md`` §3). The reply
        proves nothing — the shown text follows the next ``text`` report,
        never this command (``foundation.md`` §3).
        """
        await async_send(
            self,
            Command(uuid=self.control.uuid_action, action=cast("TextInput", self.control).command_set_text(value)),
        )


# ----------------------------------------------------------------------- rows


SCHEMAS: tuple[ControlSchema, ...] = (
    ControlSchema(
        control_types=frozenset({TextInput.loxone_type}),
        platform=Platform.TEXT,
        description=LoxoneTextDescription(
            key="text_input",
            state_keys=(_TEXT_STATE,),
            unique_id_fn=unique_ids.primary,
            primary=True,
            mode=TextMode.TEXT,  # a configuration value shown on the visualisation, never a secret (text.md §4)
            writes=True,
        ),
        entity_cls=LoxoneTextEntity,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the registry."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.TEXT)
