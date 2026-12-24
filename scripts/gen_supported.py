#!/usr/bin/env python3
"""Generate ``docs/supported-controls.md`` from the control registry (WP-B.26).

The page answers "is my block supported" from one source of truth: every control
type the library registers (``aioloxone.controls.CONTROL_TYPES``) crossed with
the integration's rows (``registry.all_schemas()``, collected from every platform
module's ``SCHEMAS``). A type with rows lists the platforms and the entity names
(translation keys where they have one); a type without rows is **unsupported**:
importing it yields a disabled diagnostic sensor at most (``unsupported.py``,
``sensor.md`` §8.1). A type string the library does not register — a block newer
than this integration — behaves exactly like an unsupported type (generic control,
same sensor), which the page says once instead of listing the unlistable.

Columns follow the WP-B.26 deliverable list: Loxone type, HA platforms, entities
(translation-key names), since version (the manifest's — nothing of this rewrite
has been released yet, so every current row shares it), evidence (D/O/I) and open
live checks, notes. Evidence, live checks and notes come from ``_ROW_METADATA``
below — a generator-side table keyed by platform and entity-description key, so
the runtime registry rows carry no documentation fields (core PR 1, review minor
m1); a row the table has no entry for shows "-". A type whose every row carries
the shared ``nothing_built``
exclude (``registry.nothing_built``: EnergyManager/EnergyFlowMonitor, the
daytimer family) is still **supported** but renders "(none in 1.0)" and is
counted apart from the types that build entities.

Usage::

    uv run --frozen python scripts/gen_supported.py           # write the page
    uv run --frozen python scripts/gen_supported.py --check   # exit 1 when it is stale
"""

from __future__ import annotations

import argparse
import json
import sys
from importlib import import_module
from pathlib import Path
from typing import TYPE_CHECKING

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aioloxone.controls import CONTROL_TYPES  # noqa: E402 - path bootstrap above
from custom_components.loxone_miniserver.const import DOMAIN, PLATFORMS  # noqa: E402
from custom_components.loxone_miniserver.registry import ControlSchema, all_schemas, nothing_built  # noqa: E402

if TYPE_CHECKING:
    from collections.abc import Iterable

    from homeassistant.helpers.entity import EntityDescription

PAGE = ROOT / "docs" / "supported-controls.md"
MANIFEST = ROOT / "custom_components" / "loxone_miniserver" / "manifest.json"

#: Shown where a column has nothing to say.
NONE_MARK = "-"
#: Shown where a type is supported and its rows build no entity in 1.0.
NOTHING_BUILT_CELL = "(none in 1.0)"

#: The deliverable-list column set: …, since version, evidence (D/O/I) and open live checks.
_TABLE_HEADER = (
    "| Loxone type | Home Assistant platforms | Entities | Since | Evidence (D/O/I) | Open live checks | Notes |"
)
_TABLE_RULE = "|---|---|---|---|---|---|---|"

#: A row's evidence grade, open live-check ids and page note, keyed by
#: ``(platform, entity-description key)``. The generator keeps this table; the
#: runtime registry rows carry no documentation fields. A row without an entry
#: shows "-" in those three columns.
_ROW_METADATA: dict[tuple[str, str], tuple[str, tuple[str, ...], str]] = {
    ("scene", "scene_pushbutton"): ("D", ("LC-B.7-1",), "type 511 only; activation sends pulse"),
}


def _entity_name(schema: ControlSchema) -> str:
    """The entity's name for the page: its translation key, or its plain name, or the main entity."""
    description: EntityDescription = schema.description
    if description.translation_key is not None:
        return f"`{description.translation_key}`"
    name = description.name
    if isinstance(name, str):
        return name
    return "(main entity)"


def _rows_by_type(schemas: Iterable[ControlSchema]) -> dict[str, list[ControlSchema]]:
    """Every registry row under each Loxone type string it lists, in row order."""
    by_type: dict[str, list[ControlSchema]] = {}
    for schema in schemas:
        for control_type in sorted(schema.control_types):
            by_type.setdefault(control_type, []).append(schema)
    return by_type


def _platform_cell(rows: list[ControlSchema]) -> str:
    """The platform column: each platform this type's rows build on, once, sorted."""
    return ", ".join(sorted({str(row.platform) for row in rows}))


def _builds(rows: list[ControlSchema]) -> bool:
    """Whether any of a type's rows builds an entity (all-``nothing_built`` rows: no)."""
    return any(row.exclude is not nothing_built for row in rows)


def _entities_cell(rows: list[ControlSchema]) -> str:
    """The entities column: one name per building row, duplicates folded; "(none in 1.0)" if none build."""
    seen: list[str] = []
    for row in rows:
        if row.exclude is nothing_built:
            continue
        name = _entity_name(row)
        if name not in seen:
            seen.append(name)
    return ", ".join(seen) if seen else NOTHING_BUILT_CELL


def _joined_cell(values: Iterable[str]) -> str:
    unique = sorted({value for value in values if value})
    return ", ".join(f"`{value}`" for value in unique) if unique else NONE_MARK


def render_page(schemas: Iterable[ControlSchema], version: str) -> str:
    """The whole page as text: intro, supported table, unsupported table, closing notes."""
    by_type = _rows_by_type(schemas)
    library_types = sorted(CONTROL_TYPES)
    supported = [control_type for control_type in library_types if control_type in by_type]
    unsupported = [control_type for control_type in library_types if control_type not in by_type]
    extra = sorted(set(by_type) - set(library_types))
    building = [control_type for control_type in supported if _builds(by_type[control_type])]
    built_nothing = [control_type for control_type in supported if not _builds(by_type[control_type])]

    lines: list[str] = [
        "# Supported controls",
        "",
        "<!-- Generated by scripts/gen_supported.py -- do not edit by hand. -->",
        "<!-- Regenerate: uv run --frozen python scripts/gen_supported.py -->",
        "",
        "Every control type the library registers, and what this integration makes of",
        "it. The page is generated from the registry, so it cannot drift from the code:",
        f"of the **{len(library_types)}** library control types, **{len(building)}** build",
        f"entities, **{len(built_nothing)}** are supported but build none in 1.0 (their",
        "rows exclude by design — the spec consumes them elsewhere) and",
        f"**{len(unsupported)}** are unsupported.",
        "",
        "A control whose type string the library does not register at all — a block",
        "newer than this integration — is treated exactly like an unsupported type",
        "(R4 §3.8: stay tolerant of unknown types): it never breaks setup and it",
        "joins the same diagnostic sensor and the same per-type debug line. A control",
        "with an empty type is *do not visualise* [D Structure File v17 p. 15] and is",
        "ignored silently.",
        "",
        "## Supported",
        "",
        _TABLE_HEADER,
        _TABLE_RULE,
    ]
    for control_type in supported:
        rows = by_type[control_type]
        metadata = [_ROW_METADATA.get((str(row.platform), str(row.description.key)), ("", (), "")) for row in rows]
        checks = _joined_cell(check for _, checks, _ in metadata for check in checks)
        evidence = _joined_cell(evidence for evidence, _, _ in metadata)
        notes = _joined_cell(note for _, _, note in metadata)
        lines.append(
            f"| `{control_type}` | {_platform_cell(rows)} | {_entities_cell(rows)} | {version} "
            f"| {evidence} | {checks} | {notes} |"
        )

    lines += [
        "",
        "## Unsupported",
        "",
        "No entity row applies to these types. Importing one adds nothing until you",
        "ask: each such control appears on its own device as **one diagnostic sensor,",
        "disabled by default**, whose state is the Loxone type and whose attributes",
        "list its state names (unique id `<uuidAction>-unsupported`,",
        "`sensor.md` §8.1); the Home Assistant log carries one debug line per type.",
        "Selective import (Configuration → this",
        "integration → *Controls to import*) can exclude them entirely.",
        "",
        _TABLE_HEADER,
        _TABLE_RULE,
    ]
    for control_type in unsupported:
        lines.append(
            f"| `{control_type}` | sensor (diagnostic, off by default) | `unsupported_control` | "
            f"{version} | {NONE_MARK} | {NONE_MARK} | {NONE_MARK} |"
        )

    if extra:
        lines += [
            "",
            "## Rows for types the library does not (yet) register",
            "",
            "These type strings have registry rows although `aioloxone` has no typed",
            "class under the same name — aliases and spellings the rows match on the",
            "wire:",
            "",
            _TABLE_HEADER,
            _TABLE_RULE,
        ]
        for control_type in extra:
            rows = by_type[control_type]
            lines.append(
                f"| `{control_type}` | {_platform_cell(rows)} | {_entities_cell(rows)} | "
                f"{version} | {NONE_MARK} | {NONE_MARK} | alias |"
            )

    lines += [
        "",
        f"*Generated from `registry.all_schemas()` (version {version}); run the command",
        "in the comment at the top when a registry row changes.*",
        "",
    ]
    return "\n".join(lines)


def load_schemas() -> tuple[ControlSchema, ...]:
    """Load platform descriptions for this command-line tool."""
    for platform in PLATFORMS:
        import_module(f"custom_components.{DOMAIN}.{platform}")
    return all_schemas()


def render() -> str:
    """The page for the current tree: registry, library table and manifest version."""
    version: str = str(json.loads(MANIFEST.read_text(encoding="utf-8"))["version"])
    return render_page(load_schemas(), version)


def main() -> int:
    """Write the page, or with ``--check`` report whether it is stale."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 when the committed page differs")
    args = parser.parse_args()
    page = render()
    if args.check:
        if PAGE.exists() and PAGE.read_text(encoding="utf-8") == page:
            print(f"{PAGE.relative_to(ROOT)} is up to date")
            return 0
        print(f"{PAGE.relative_to(ROOT)} is stale: run scripts/gen_supported.py")
        return 1
    PAGE.write_text(page, encoding="utf-8")
    print(f"wrote {PAGE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
