#!/usr/bin/env python3
r"""Decide what the CI `beta` row does with the `homeassistant`/`pytest-homeassistant` pair.

WP-I.2 finding 8 (``docs/rework/reports/WP-I.2.md`` §8): the row selected "the
newest pre-release PyPI publishes for BOTH names". While ``uv.lock`` pinned a
pre-release that meant "newer than the lock"; once the lock pinned the
2026.11.0 final the same selector still returned ``2026.11.0b6`` - a Home
Assistant **older** than the `latest` row, installed and tested under the name
"beta".

The row means "the pre-release we do not have yet", so the decision compares
the newest pre-release of the pair against the newest FINAL release of the
same pair - the version `latest` moves to next:

* no pre-release at all, PyPI unreadable, or the newest pre-release is not
  newer than the newest final -> ``skip``, with the reason the workflow prints
  as a ``::notice::`` (finding J-7: the row must never re-run `latest` under
  another name);
* newer than every final -> ``run`` and install that pair.

The compare is ``packaging.version.Version`` (PEP 440: ``2026.11.0b6 <
2026.11.0`` - the very ordering finding J-7 is about, and what a string or a
tuple compare gets wrong). ``locked`` and ``floor`` are message-only: the CI
log line has to name floor, lock and offer at once, as it did before.

Exit codes: ``0`` run, ``1`` skip (a skip is a normal outcome, printed as a
notice, never a silent pass), ``2`` the caller passed an unparsable version.

Usage::

    uv run --no-sync python scripts/beta_pair.py --locked 2026.11.0 --floor 2026.11.0
    uv run --no-sync python scripts/beta_pair.py --pre-release 2026.12.0b1 \
        --newest-final 2026.11.0 --locked 2026.11.0   # offline: skip the PyPI query

On ``run`` the last stdout line is the version to install and the line before
it is the reason; on ``skip`` stdout is the reason alone.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from dataclasses import dataclass
from typing import Literal

from packaging.version import InvalidVersion, Version

Decision = Literal["run", "skip"]

PACKAGES = ("homeassistant", "pytest-homeassistant")


@dataclass(frozen=True)
class DecisionResult:
    """What the `beta` row does with one PyPI snapshot, and the reason to print."""

    action: Decision
    reason: str
    install: str | None = None


def newest_pair_versions(
    releases: dict[str, dict[str, list[dict[str, object]]]],
) -> tuple[Version | None, Version | None]:
    """Return ``(newest pre-release, newest final)`` published by EVERY package.

    ``releases`` maps a package name to the ``releases`` object of its PyPI
    JSON document. A version counts only when every package publishes it with
    at least one non-yanked file - the plugin pins its Home Assistant exactly,
    so a version one of the two names lacks cannot be installed as a pair.
    """
    shared: set[Version] | None = None
    for payload in releases.values():
        versions: set[Version] = set()
        for raw, files in payload.items():
            if files and not any(bool(file.get("yanked", False)) for file in files):
                try:
                    versions.add(Version(raw))
                except InvalidVersion:
                    continue  # PyPI serves squat/legacy strings on old names (the 0.1.x here)
        shared = versions if shared is None else shared & versions
    shared = shared or set()
    return (
        max((v for v in shared if v.pre is not None), default=None),
        max((v for v in shared if v.pre is None), default=None),
    )


def fetch_releases(packages: tuple[str, ...] = PACKAGES) -> dict[str, dict[str, list[dict[str, object]]]]:
    """Read the ``releases`` object of each package's PyPI JSON document."""
    out: dict[str, dict[str, list[dict[str, object]]]] = {}
    for package in packages:
        url = f"https://pypi.org/pypi/{package}/json"
        with urllib.request.urlopen(url, timeout=30) as response:  # noqa: S310 - fixed https host
            out[package] = json.load(response)["releases"]
    return out


def decide(pre_release: Version | None, newest_final: Version | None, locked: str, floor: str = "") -> DecisionResult:
    """Return the `beta` row's decision for one pair of PyPI release lists.

    ``pre_release`` is the newest version BOTH names publish as a pre-release
    (``None`` when the pair has none), ``newest_final`` the newest FINAL
    release of that same pair (``None`` during a beta-only window such as the
    2026.11.0 betas were), ``locked`` what ``uv.lock`` pins and ``floor`` the
    ``hacs.json`` floor - both carried into the message, not into the compare.
    """
    context = f" (floor {floor}, locked {locked})" if floor else f" (locked {locked})"
    if pre_release is None:
        return DecisionResult("skip", f"PyPI publishes no {PACKAGES[0]}/{PACKAGES[1]} pre-release{context}")
    if newest_final is not None and pre_release <= newest_final:
        return DecisionResult(
            "skip",
            f"newest pre-release {pre_release} is not newer than the newest final release {newest_final}"
            f"{context}; running it would test a Home Assistant older than `latest`",
        )
    return DecisionResult(
        "run",
        f"newest pre-release {pre_release} is newer than the newest final release {newest_final}{context}",
        str(pre_release),
    )


def parse_version(text: str) -> Version | None:
    """Parse ``none``/empty to ``None`` and anything else to a ``Version``."""
    if text in ("", "none"):
        return None
    return Version(text)


def main(argv: list[str]) -> int:
    """Print the decision; 0 = run, 1 = skip, 2 = the caller passed junk."""
    parser = argparse.ArgumentParser(prog="beta_pair.py", description="CI `beta` row: run, or skip with a notice?")
    parser.add_argument("--locked", required=True, help="the version uv.lock pins (message only)")
    parser.add_argument("--floor", default="", help="the hacs.json floor (message only)")
    parser.add_argument(
        "--pre-release", default=None, help="skip the PyPI query: newest pre-release of the pair, or 'none'"
    )
    parser.add_argument(
        "--newest-final", default=None, help="skip the PyPI query: newest final release of the pair, or 'none'"
    )
    args = parser.parse_args(argv)
    try:
        if args.pre_release is not None or args.newest_final is not None:
            pre = parse_version(args.pre_release or "none")
            final = parse_version(args.newest_final or "none")
        else:
            pre, final = newest_pair_versions(fetch_releases())
    except InvalidVersion as error:
        print(f"beta_pair: unparsable version: {error}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError) as error:  # a PyPI outage is a skip, not a green row
        print(
            f"beta_pair: could not read PyPI ({error}); the row would re-test the locked version anyway",
            file=sys.stderr,
        )
        return 1
    result = decide(pre, final, locked=args.locked, floor=args.floor)
    print(result.reason)
    if result.install is not None:
        print(result.install)
    return 0 if result.action == "run" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
