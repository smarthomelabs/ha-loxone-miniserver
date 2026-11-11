#!/usr/bin/env python3
"""Write ``tests/parity/pending/<platform>.txt`` from the frozen identity list (WP-B.5).

One unique id per line, sorted, one file per entity domain — except that the
``sensor`` records whose ``device_model`` is an energy block go to ``energy.txt``
(WP-B.12) and the rest to ``sensor.txt`` (WP-B.11) (prompts README §2).

Pending lists **only shrink**: a platform package that produces an id deletes
its line (and its file once empty). This script therefore creates the lists once
and refuses to overwrite an existing file — re-running it would put back ids a
package has already delivered. ``--force`` is for a reviewed reset only.

Usage::

    uv run --frozen python scripts/gen_parity_pending.py [--force]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from tests.parity.checks import PENDING, SNAPSHOT, list_file  # noqa: E402 - one split rule, shared with the test


def split(records: list[dict[str, Any]]) -> dict[str, list[str]]:
    """Unique ids per pending file, sorted."""
    files: dict[str, list[str]] = defaultdict(list)
    for record in records:
        files[list_file(record)].append(str(record["unique_id"]))
    return {name: sorted(ids) for name, ids in sorted(files.items())}


def main() -> int:
    """Create the pending lists; refuse to overwrite one without ``--force``."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--force", action="store_true", help="overwrite existing lists (reviewed reset only)")
    args = parser.parse_args()
    records = json.loads(SNAPSHOT.read_text(encoding="utf-8"))["records"]
    PENDING.mkdir(parents=True, exist_ok=True)
    for name, ids in split(records).items():
        target = PENDING / f"{name}.txt"
        if target.exists() and not args.force:
            print(f"kept {target.relative_to(REPO_ROOT)} (pending lists only shrink; --force to reset)")
            continue
        target.write_text("".join(f"{uid}\n" for uid in ids), encoding="utf-8")
        print(f"wrote {target.relative_to(REPO_ROOT)} ({len(ids)} ids)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
