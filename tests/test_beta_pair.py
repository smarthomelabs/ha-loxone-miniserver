"""``scripts/beta_pair.py`` decides whether the CI `beta` row has anything to test (WP-I.3).

WP-I.2 finding 8: with Home Assistant 2026.11.0 final locked, the row's old
selector - "newest pre-release of the pair" - still picked ``2026.11.0b6``,
i.e. it installed and tested a Home Assistant **older** than the `latest`
row. The helper compares the newest pre-release against the newest FINAL
release (PEP 440 via ``packaging.version``) instead, and the two cases named
in the finding are pinned here exactly as the finding states them.

Pure function over parsed versions; the CI wiring (PyPI query, ``::notice::``
text, ``skip_tests`` output) lives in ``I.3-ci-beta-newer-than-latest.patch``
and is exercised by CI, not here.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "beta_pair.py"


def _load_helper() -> ModuleType:
    """The script is not an importable package; load it by path like tests/test_check_uv_sources.py.

    Unlike that hook the helper declares a ``@dataclass``, whose annotation
    lookup goes through ``sys.modules[cls.__module__]`` - so the module has to
    be registered under the name its spec uses, not just executed.
    """
    spec = importlib.util.spec_from_file_location("beta_pair", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["beta_pair"] = module
    spec.loader.exec_module(module)
    return module


beta_pair = _load_helper()

Version = beta_pair.Version


# --- the finding, case by case ------------------------------------------------


def test_b6_is_older_than_the_final_and_skips() -> None:
    """WP-I.2 finding 8, first half: locked 2026.11.0 final, newest pre-release 2026.11.0b6 -> skip.

    This is the state CI is in right now; the old selector installed b6 and
    tested it under the name "beta" although `latest` ran a newer Home
    Assistant. The name has to mean forward coverage or mean nothing.
    """
    result = beta_pair.decide(
        pre_release=Version("2026.11.0b6"),
        newest_final=Version("2026.11.0"),
        locked="2026.11.0",
    )
    assert result.action == "skip"
    assert result.install is None
    # the notice has to name both sides of the comparison and the lock
    assert "2026.11.0b6" in result.reason
    assert "2026.11.0" in result.reason
    assert "locked 2026.11.0" in result.reason
    assert "older than `latest`" in result.reason


def test_b6_is_strictly_older_than_the_final_under_pep_440() -> None:
    """The comparison the row relies on: a bare ``>= <floor>`` never matches this beta (finding J-7)."""
    assert Version("2026.11.0b6") < Version("2026.11.0")


def test_newer_beta_runs() -> None:
    """WP-I.2 finding 8, second half: 2026.12.0b1 > 2026.11.0 final -> run, and name what to install."""
    result = beta_pair.decide(
        pre_release=Version("2026.12.0b1"),
        newest_final=Version("2026.11.0"),
        locked="2026.11.0",
    )
    assert result.action == "run"
    assert result.install == "2026.12.0b1"
    assert "2026.12.0b1" in result.reason


# --- the edges the workflow hits ----------------------------------------------


def test_no_prerelease_at_all_skips() -> None:
    """PyPI offering only finals is a skip, not a row that installs the final under the name `beta`."""
    result = beta_pair.decide(
        pre_release=None,
        newest_final=Version("2026.11.0"),
        locked="2026.11.0",
    )
    assert result.action == "skip"
    assert "publishes no" in result.reason
    assert "pre-release" in result.reason


def test_beta_only_window_still_runs() -> None:
    """While the pair had no final at all (the 2026.11.0 beta window), the pre-release IS the newest.

    Comparing against "the newest final" must not turn into "skip whenever
    there is no final": with nothing final released, b6 was the newest version
    of the pair and the row had forward coverage - which is what G.3 built.
    """
    result = beta_pair.decide(
        pre_release=Version("2026.11.0b6"),
        newest_final=None,
        locked="2026.11.0b4",
    )
    assert result.action == "run"
    assert result.install == "2026.11.0b6"


def test_pre_release_equal_to_the_final_skips() -> None:
    """``<=``, not ``<``: a pre-release that is not strictly newer buys nothing."""
    result = beta_pair.decide(
        pre_release=Version("2026.11.0"),  # degenerate: a "pre-release" slot holding the final itself
        newest_final=Version("2026.11.0"),
        locked="2026.11.0",
    )
    assert result.action == "skip"


def test_older_locked_version_does_not_change_the_verdict() -> None:
    """The lock is context for the message, not part of the decision (finding 8 measures against the final)."""
    newer = beta_pair.decide(Version("2026.12.0b1"), Version("2026.11.0"), locked="2026.9.1", floor="2026.11.0")
    assert newer.action == "run"
    assert "locked 2026.9.1" in newer.reason
    assert "floor 2026.11.0" in newer.reason


# --- the CLI the workflow actually calls --------------------------------------


def test_parse_version_maps_none_to_nothing() -> None:
    assert beta_pair.parse_version("none") is None
    assert beta_pair.parse_version("") is None
    assert beta_pair.parse_version("2026.12.0b1") == Version("2026.12.0b1")


def test_cli_exit_codes_are_the_decision(capsys: pytest.CaptureFixture[str]) -> None:
    """0 = run, 1 = skip, and the last line on stdout is the pair to install (the workflow parses it)."""
    assert beta_pair.main(["--pre-release", "2026.12.0b1", "--newest-final", "2026.11.0", "--locked", "2026.11.0"]) == 0
    run_out = capsys.readouterr().out.strip().splitlines()
    assert run_out[-1] == "2026.12.0b1"

    assert beta_pair.main(["--pre-release", "2026.11.0b6", "--newest-final", "2026.11.0", "--locked", "2026.11.0"]) == 1
    skip_out = capsys.readouterr().out.strip().splitlines()
    assert len(skip_out) == 1  # reason only: nothing to install


def test_cli_rejects_an_unparsable_version(capsys: pytest.CaptureFixture[str]) -> None:
    """A broken PyPI query fails loudly (exit 2) instead of skipping the row quietly."""
    bad = beta_pair.main(["--pre-release", "2026.13.oops", "--newest-final", "2026.11.0", "--locked", "2026.11.0"])
    assert bad == 2
    assert "unparsable" in capsys.readouterr().err


# --- the pair selector the PyPI query feeds -----------------------------------


def test_pair_selector_requires_both_names_and_ignores_yanked() -> None:
    """The pair must exist under BOTH names, with a non-yanked file, before the row can install it.

    pytest-homeassistant pins its Home Assistant exactly, so a Home Assistant
    beta the plugin has not mirrored yet is not a candidate - and neither is
    the 2020 `0.1.x` squat on the plugin's name, nor a yanked file.
    """
    homeassistant = {
        "2026.11.0": [{"yanked": False}],
        "2026.12.0b1": [{"yanked": False}],
        "2026.12.0b2": [{"yanked": True, "yanked_reason": "broken wheel"}],
    }
    plugin = {
        "0.1.3": [{"yanked": False}],  # the 2020 squat: not a pair version at all
        "2026.11.0": [{"yanked": False}],
        "2026.12.0b1": [{"yanked": False}],
    }
    pre, final = beta_pair.newest_pair_versions({"homeassistant": homeassistant, "pytest-homeassistant": plugin})
    assert pre == Version("2026.12.0b1")  # b2 exists for one name only and was yanked anyway
    assert final == Version("2026.11.0")
    assert beta_pair.decide(pre, final, locked="2026.11.0").action == "run"


def test_pair_selector_with_nothing_shared() -> None:
    """An empty intersection is (None, None): the caller skips with the no-pre-release notice."""
    empty: dict[str, list[dict[str, object]]] = {}
    assert beta_pair.newest_pair_versions({"homeassistant": {"2026.11.0": [{}]}, "pytest-homeassistant": empty}) == (
        None,
        None,
    )
