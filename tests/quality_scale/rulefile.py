"""Readers for the quality-scale rule file and the vendored reference lists.

``custom_components/loxone_miniserver/quality_scale.yaml`` is the single
claim of truth; ``tiers.json``, ``mdi_icons.txt`` and ``ownership.json`` next
to this module are the vendored inputs (see their own headers for the
provenance). Pure file readers — the pass/fail logic lives in ``checks.py``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
INTEGRATION = REPO_ROOT / "custom_components" / "loxone_miniserver"
HERE = Path(__file__).resolve().parent

RULES_FILE = INTEGRATION / "quality_scale.yaml"
TIERS_FILE = HERE / "tiers.json"
MDI_FILE = HERE / "mdi_icons.txt"
OWNERSHIP_FILE = HERE / "ownership.json"
EN_JSON = INTEGRATION / "translations" / "en.json"
MANIFEST = INTEGRATION / "manifest.json"
ICONS_JSON = INTEGRATION / "icons.json"
BRAND_DIR = INTEGRATION / "brand"
DOCS_FILE = REPO_ROOT / "docs" / "integration.md"
COVERAGE_SCRIPT = REPO_ROOT / "scripts" / "check_coverage.py"

#: The only statuses core's ``quality_scale.yaml`` accepts.
VALID_STATUSES = frozenset({"done", "todo", "exempt"})


@dataclass(frozen=True)
class RuleEntry:
    """One rule row of ``quality_scale.yaml`` (shorthand and long form both)."""

    rule: str
    status: str
    comment: str


def load_json(path: Path) -> Any:
    """Parse a JSON file."""
    return json.loads(path.read_text(encoding="utf-8"))


def load_rule_file(path: Path = RULES_FILE) -> dict[str, RuleEntry]:
    """Parse ``quality_scale.yaml``; anything unparseable degrades to a bad status."""
    raw: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    rules: Any = raw.get("rules", {}) if isinstance(raw, dict) else {}
    entries: dict[str, RuleEntry] = {}
    for name, value in rules.items():
        if isinstance(value, str):
            entries[name] = RuleEntry(str(name), value, "")
        elif isinstance(value, dict):
            entries[name] = RuleEntry(str(name), str(value.get("status", "")), str(value.get("comment", "") or ""))
        else:
            entries[name] = RuleEntry(str(name), str(value), "")
    return entries


def load_tiers(path: Path = TIERS_FILE) -> dict[str, str]:
    """Rule id -> tier for all 54 rules; ``_``-keys are metadata, not tiers."""
    raw: dict[str, Any] = load_json(path)
    tiers: dict[str, str] = {}
    for tier, items in raw.items():
        if tier.startswith("_") or not isinstance(items, list):
            continue
        for item in items:
            rule_id = item["id"] if isinstance(item, dict) else item
            tiers[str(rule_id)] = tier
    return tiers


def mdi_version(path: Path = MDI_FILE) -> str:
    """The vendored MDI source version (first non-comment line)."""
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if not line.startswith("#")]
    return lines[0] if lines else "?"


#: One MDI icon name as it appears in the vendored list (I-13: short names like
#: ``fan``, ``key``, ``lan``, ``hub`` are real — the old ``len(line) > 3`` filter
#: dropped 77 of them).
_MDI_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def load_mdi_names(path: Path = MDI_FILE) -> frozenset[str]:
    """Vendored MDI icon names (no ``mdi:`` prefix).

    ``#`` comment lines and the version line (the first non-comment line) are
    skipped; every other line must be a name matching ``^[a-z0-9]+(-[a-z0-9]+)*$``
    — anything else raises :class:`ValueError` naming the line, so a corrupt or
    half-parsed vendored file fails loudly instead of silently shrinking the
    accepted set (WP-F.4 / I-13).
    """
    names: set[str] = set()
    seen_version = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            continue
        if not seen_version:
            seen_version = True  # the version line (see mdi_version())
            continue
        if not _MDI_NAME_RE.fullmatch(line):
            problem = f"{path.name}: not an MDI icon name: {line!r}"
            raise ValueError(problem)
        names.add(line)
    return frozenset(names)


def load_ownership(path: Path = OWNERSHIP_FILE) -> dict[str, dict[str, Any]]:
    """Rule -> ``{"flipped_by": ..., "notes": ..., "evidence": [...]}`` (``_``-keys are metadata).

    ``evidence`` lists the node ids (``tests/<file>.py::<test>``) of the tests that
    prove a rule without a gated check in ``tests/test_quality_scale.py``; the WP
    that flips such a rule fills the list (``test_every_done_rule_is_enforced``).
    """
    raw: dict[str, Any] = load_json(path)
    return {rule: value for rule, value in raw.items() if not rule.startswith("_") and isinstance(value, dict)}


def owner_of(rule: str) -> str:
    """Who flips *rule* to ``done``; for skip reasons and the todo listing."""
    return str(load_ownership().get(rule, {}).get("flipped_by", "?"))
