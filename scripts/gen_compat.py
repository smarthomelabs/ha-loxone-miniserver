#!/usr/bin/env python3
"""Generate ``docs/compatibility.md`` from ``docs/compat.yaml`` (WP-C.9).

The matrix answers "will this integration run on *my* box": one row per
(generation, firmware), one column per Home Assistant version the suite
currently pins. The first column is **derived**, never typed: it must equal
the ``homeassistant`` floor of ``hacs.json`` (major.minor), so a column no
install can have fails the render. Every cell carries a status, and the
statuses are honest about what was actually done (owner decision after
review round 1):

* ``verified`` — the integration was **run end to end** on this pair; the
  cell cites live checks whose LIVE-CHECKS.md headings are closed
  (``CONFIRMED``/``RESOLVED``), carries the check's date and a firmware, or
  the render refuses.
* ``observed`` — closed live checks recorded this generation and firmware's
  behaviour on real hardware, but the integration has not been run end to
  end on this pair yet. Citations must likewise be closed checks with a date.
* ``reported`` — a volunteer report, no live check.
* ``untested`` — nothing recorded either way.

The row's ``https`` field renders as its own column; empty means
``unknown`` and is shown as such (Miniserver Go HTTPS support is unknown —
owner decision, review round 1). A belief is never a cell.

Usage::

    uv run --frozen python scripts/gen_compat.py           # write the page
    uv run --frozen python scripts/gen_compat.py --check   # exit 1 when it is stale
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs" / "compat.yaml"
PAGE = ROOT / "docs" / "compatibility.md"
LIVE_CHECKS = ROOT / "LIVE-CHECKS.md"
HACS = ROOT / "hacs.json"

#: The only statuses a cell may carry (the data file's header repeats them).
STATUSES = ("verified", "observed", "reported", "untested")

#: Statuses that cite live checks and therefore need closed citations and a date.
CITING_STATUSES = ("verified", "observed")

#: A live-check id in either spelling this repository uses: the historical
#: ``F#<n>`` and the per-package ``LC-<WP>-<n>`` (LIVE-CHECKS.md header).
LIVE_CHECK_ID = re.compile(r"^(?:F#\d+|LC-[A-Za-z0-9.]+-\d+)$")

#: A closed live-check entry: a top-level heading starting CONFIRMED or RESOLVED.
_CLOSED_HEADING = re.compile(r"^##\s+(?:CONFIRMED|RESOLVED)\b[^\n]*", re.MULTILINE)

_TABLE_HEADER = "| Miniserver | Firmware | HTTPS | Home Assistant {} | Evidence |"
_TABLE_RULE = "|---|---|---|---|---|"

_STATUS_WORDS = {
    "verified": "verified",
    "observed": "observed",
    "reported": "reported (volunteer)",
    "untested": "untested",
}

_WANT_MAPPING = "docs/compat.yaml must hold a mapping"
_WANT_VERSIONS = "docs/compat.yaml needs a non-empty ha_versions list"
_WANT_ROWS = "docs/compat.yaml needs a non-empty rows list"
_WANT_GENERATION = "every row needs a generation"


def ha_floor() -> str:
    """The ``major.minor`` Home Assistant floor ``hacs.json`` declares (decision D2)."""
    version = str(json.loads(HACS.read_text(encoding="utf-8"))["homeassistant"])
    parts = version.split(".")
    return ".".join(parts[:2])


def _live_check_ids_present() -> set[str]:
    """Every live-check id that appears in LIVE-CHECKS.md, in either spelling."""
    text = LIVE_CHECKS.read_text(encoding="utf-8")
    found = set(re.findall(r"F#\d+", text))
    found.update(re.findall(r"LC-[A-Za-z0-9.]+-\d+", text))
    return found


def closed_live_check_ids() -> set[str]:
    """The ids whose entry heading is closed (``CONFIRMED``/``RESOLVED``)."""
    text = LIVE_CHECKS.read_text(encoding="utf-8")
    closed: set[str] = set()
    for heading in _CLOSED_HEADING.findall(text):
        closed.update(re.findall(r"F#\d+", heading))
        closed.update(re.findall(r"LC-[A-Za-z0-9.]+-\d+", heading))
    return closed


def _check_citing_cell(
    row: dict[str, Any],
    version: object,
    cell: dict[str, Any],
    known: set[str],
    closed: set[str],
) -> None:
    """A cited cell is only citable with closed ids and a date; only verified needs a firmware."""
    where = f"cell {row.get('generation')!r} x {version!r}"
    cited = cell.get("live_checks")
    if not cited:
        raise ValueError(f"{cell['status']} {where} must cite live checks")
    unknown = [check for check in cited if not LIVE_CHECK_ID.match(str(check)) or str(check) not in known]
    if unknown:
        raise ValueError(f"{cell['status']} {where} cites unknown ids {unknown}")
    open_ids = [check for check in cited if str(check) not in closed]
    if open_ids:
        raise ValueError(
            f"{cell['status']} {where} cites open live checks {open_ids}: "
            "only CONFIRMED/RESOLVED entries support a cell",
        )
    if not cell.get("date"):
        raise ValueError(f"{cell['status']} {where} needs the check's date")
    if cell["status"] == "verified" and not row.get("firmware"):
        raise ValueError(f"verified {where} needs the firmware the integration was run against")


def _check_row(row: Any, ha_versions: list[str], known: set[str], closed: set[str]) -> None:
    """One row: a generation, a cell per matrix column, and a valid status per cell."""
    if not isinstance(row, dict) or not row.get("generation"):
        raise ValueError(_WANT_GENERATION)
    cells = row.get("cells")
    if not isinstance(cells, dict):
        raise ValueError(f"row {row.get('generation')!r} needs a cells mapping")
    missing = [version for version in ha_versions if version not in cells]
    if missing:
        raise ValueError(f"row {row.get('generation')!r} has no cell for {missing}")
    for version, cell in cells.items():
        if not isinstance(cell, dict) or cell.get("status") not in STATUSES:
            raise ValueError(f"cell {row.get('generation')!r} x {version!r} needs a status of {STATUSES}")
        if cell["status"] in CITING_STATUSES:
            _check_citing_cell(row, version, cell, known, closed)


def load_data() -> dict[str, Any]:
    """The parsed data file, with its shape checked well enough to render.

    Raises:
        ValueError: the data cannot be rendered honestly (bad shape, a first
            column that is not the ``hacs.json`` floor, an unknown or open
            live-check id, a cited cell without a date, or a verified cell
            without a firmware).

    """
    raw: Any = yaml.safe_load(DATA.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(_WANT_MAPPING)
    ha_versions = raw.get("ha_versions")
    rows = raw.get("rows")
    if not isinstance(ha_versions, list) or not ha_versions:
        raise ValueError(_WANT_VERSIONS)
    if not isinstance(rows, list) or not rows:
        raise ValueError(_WANT_ROWS)
    floor = ha_floor()
    if str(ha_versions[0]) != floor:
        raise ValueError(f"the first ha_versions column must be the hacs.json floor ({floor}), not {ha_versions[0]!r}")
    known = _live_check_ids_present()
    closed = closed_live_check_ids()
    for row in rows:
        _check_row(row, [str(version) for version in ha_versions], known, closed)
    return raw


def _evidence_cell(cell: dict[str, Any]) -> str:
    """The Evidence column: the cited ids and date, or the honest empty mark."""
    if cell["status"] in CITING_STATUSES:
        cited = ", ".join(f"`{check}`" for check in cell["live_checks"])
        return f"{cited} ({cell['date']})"
    if cell["status"] == "reported":
        source = cell.get("source")
        return f"volunteer report: {source}" if source else "volunteer report"
    return "-"


def _cell_cell(cell: dict[str, Any]) -> str:
    """The matrix column: the status word, with the row's note flagged on a cited cell."""
    word = _STATUS_WORDS[str(cell["status"])]
    suffix = " — see note" if cell.get("note") else ""
    return f"**{word}**{suffix}"


def render() -> str:
    """The whole page as text: intro, status legend, the matrix table, notes."""
    data = load_data()
    ha_versions: list[str] = [str(version) for version in data["ha_versions"]]
    rows: list[dict[str, Any]] = list(data["rows"])
    notes = [
        (f"{row['generation']} {row['firmware'] or '(firmware not recorded)'}", row["cells"][version]["note"])
        for row in rows
        for version in ha_versions
        if isinstance(row["cells"].get(version), dict) and row["cells"][version].get("note")
    ]

    lines: list[str] = [
        "# Compatibility matrix",
        "",
        "<!-- Generated by scripts/gen_compat.py from docs/compat.yaml — do not edit by hand. -->",
        "<!-- Regenerate: uv run --frozen python scripts/gen_compat.py -->",
        "",
        "Which Miniserver and which Home Assistant this integration is evidence for.",
        "The matrix only records what this repository can show:",
        "",
        "- **verified** — the integration was run end to end on this exact",
        "  Miniserver/Home Assistant pair. The cell cites live checks that are",
        "  closed (`CONFIRMED`/`RESOLVED` entries in",
        "  [`LIVE-CHECKS.md`](https://github.com/smarthomelabs/ha-loxone-miniserver/blob/main/LIVE-CHECKS.md),",
        "  cited by id), names the firmware it ran against and the date.",
        "- **observed** — closed live checks recorded this generation and",
        "  firmware's behaviour on real hardware on the cited date, but this",
        "  integration has **not been run end to end** on this pair yet. Treat",
        "  it as strong protocol evidence, not as an install report.",
        "- **reported (volunteer)** — a user ran this integration successfully on",
        "  this pair and the report is referenced by an issue. No live check on record.",
        "- **untested** — nothing recorded either way. It may well work; this",
        "  repository just cannot say so.",
        "",
        "The Home Assistant column is the version the test suite pins — the floor in",
        f"`hacs.json` ({ha_versions[0]}, decision D2) while newer floors have not been adopted.",
        "A Miniserver whose firmware is below **10.2** cannot be used: adding it",
        "fails on the form, and an already configured entry raises its own repair",
        "issue ([D — *Communicating with the Miniserver*]; the",
        "`firmware_unsupported` issue names the entry), so old firmware is a",
        "prerequisite, not a matrix row: update it in Loxone Config first.",
        "",
        _TABLE_HEADER.format(" / ".join(ha_versions)),
        _TABLE_RULE,
    ]
    for row in rows:
        firmware = row["firmware"] or "-"
        https = row.get("https") or "unknown"
        for version in ha_versions:
            cell = row["cells"][version]
            lines.append(
                f"| {row['generation']} | {firmware} | {https} | {_cell_cell(cell)} | {_evidence_cell(cell)} |",
            )
    if notes:
        lines += ["", "## Notes on cited rows", ""]
        for title, note in notes:
            lines.append(f"- **{title}**: {note.strip()}")
    lines += [
        "",
        "*Generated from `docs/compat.yaml`; update the data (never this page) when a",
        "live check closes, the integration is run end to end on a pair, or a user",
        "reports a working combination.*",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    """Write the page, or with ``--check`` exit 1 when the committed page is stale."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail when docs/compatibility.md is not current")
    args = parser.parse_args()
    try:
        page = render()
    except (ValueError, yaml.YAMLError) as err:
        print(f"docs/compat.yaml is not usable: {err}", file=sys.stderr)
        return 2
    if args.check:
        current = PAGE.read_text(encoding="utf-8") if PAGE.exists() else ""
        if current != page:
            print("docs/compatibility.md is stale; run scripts/gen_compat.py", file=sys.stderr)
            return 1
        print("docs/compatibility.md is current")
        return 0
    PAGE.write_text(page, encoding="utf-8")
    print(f"wrote {PAGE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
