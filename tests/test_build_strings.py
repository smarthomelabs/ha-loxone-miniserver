"""Unit tests for scripts/build_strings.py (WP-B.1).

The script is not an importable package; load it by path like
``tests/meta/test_agent_files.py`` does for the agent-file generator.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_builder() -> ModuleType:
    path = REPO_ROOT / "scripts" / "build_strings.py"
    spec = importlib.util.spec_from_file_location("build_strings", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


builder = _load_builder()


def _mini_repo(tmp_path: Path, fragments: dict[str, dict[str, object]]) -> Path:
    """A repository root with one en area fragment per entry of ``fragments``."""
    for name, tree in fragments.items():
        fragment = tmp_path / "strings" / "en" / f"{name}.json"
        fragment.parent.mkdir(parents=True, exist_ok=True)
        fragment.write_text(json.dumps(tree), encoding="utf-8")
    (tmp_path / "icons").mkdir(parents=True, exist_ok=True)
    return tmp_path


def test_custom_only_fragments_stay_out_of_the_core_strings(tmp_path: Path) -> None:
    """WP-P.20: custom/strings fragments reach the overlay strings.json and the translations, never core."""
    _mini_repo(tmp_path, {"config": {"config": {"step": {"user": {"title": "Connect"}}}}})
    custom = tmp_path / "custom" / "strings" / "en" / "takeover.json"
    custom.parent.mkdir(parents=True, exist_ok=True)
    custom.write_text(json.dumps({"config": {"step": {"takeover_select": {"title": "Pick"}}}}), encoding="utf-8")
    targets = builder.build_targets(tmp_path)
    core = json.loads(targets[tmp_path / "integration/loxone_miniserver/strings.json"])
    overlay = json.loads(targets[tmp_path / "custom/overlay/strings.json"])
    english = json.loads(targets[tmp_path / "custom/overlay/translations/en.json"])
    assert core == {"config": {"step": {"user": {"title": "Connect"}}}}
    assert overlay == {"config": {"step": {"takeover_select": {"title": "Pick"}}}}
    assert english == {"config": {"step": {"takeover_select": {"title": "Pick"}, "user": {"title": "Connect"}}}}


def test_a_key_in_a_core_and_a_custom_fragment_is_refused(tmp_path: Path) -> None:
    """The shadow rule spans both trees: a custom fragment may not redefine a core text."""
    _mini_repo(tmp_path, {"config": {"config": {"step": {"user": {"title": "Connect"}}}}})
    custom = tmp_path / "custom" / "strings" / "en" / "config.json"
    custom.parent.mkdir(parents=True, exist_ok=True)
    custom.write_text(json.dumps({"config": {"step": {"user": {"title": "Other"}}}}), encoding="utf-8")
    with pytest.raises(builder.DuplicateKeyError, match=r"config\.step\.user\.title"):
        builder.build_targets(tmp_path)


def test_merges_two_fragments(tmp_path: Path) -> None:
    """Two fragments in one language merge into one tree; en also lands in strings.json."""
    _mini_repo(
        tmp_path,
        {
            "config": {"config": {"abort": {"bad": {"reason": "no"}}}},
            "exceptions": {"exceptions": {"boom": {"message": "ow"}}},
        },
    )
    targets = builder.build_targets(tmp_path)
    strings = json.loads(targets[tmp_path / "integration/loxone_miniserver/strings.json"])
    assert strings == {
        "config": {"abort": {"bad": {"reason": "no"}}},
        "exceptions": {"boom": {"message": "ow"}},
    }
    english = json.loads(targets[tmp_path / "custom/overlay/translations/en.json"])
    assert english == strings


def test_duplicate_key_in_two_fragments_fails(tmp_path: Path) -> None:
    """A key defined twice is an error, not a silent winner."""
    root = _mini_repo(
        tmp_path,
        {
            "config": {"config": {"abort": {"dup": {"reason": "first"}}}},
            "entry": {"config": {"abort": {"dup": {"reason": "second"}}}},
        },
    )
    with pytest.raises(builder.DuplicateKeyError, match=r"config\.abort\.dup"):
        builder.build_targets(root)


def test_check_detects_drift(tmp_path: Path) -> None:
    """--check style: an edited or missing generated file is reported stale."""
    root = _mini_repo(tmp_path, {"config": {"config": {"title": "Loxone"}}})
    stale_first = builder.generate(root)
    assert stale_first, "generate must write the missing files"
    assert builder.check(root) == []
    english = root / "custom/overlay/translations/en.json"
    edited = json.loads(english.read_text(encoding="utf-8")) | {"hand": "edit"}
    english.write_text(json.dumps(edited, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    assert builder.check(root) == [english]


def _add_language(root: Path, lang: str, tree: dict[str, object]) -> None:
    """One complete fragment for ``lang`` under strings/<lang>/."""
    fragment = root / "strings" / lang / "config.json"
    fragment.parent.mkdir(parents=True, exist_ok=True)
    fragment.write_text(json.dumps(tree), encoding="utf-8")


def test_incomplete_languages_names_every_missing_key(tmp_path: Path) -> None:
    """--require-complete (WP-B.30): a language lacking an English key is named, key by key.

    A fragment added in English alone must fail the release gate, not ship as
    silent English text in a German UI; a language that carries every key passes.
    """
    root = _mini_repo(tmp_path, {"config": {"config": {"a": "Alpha", "b": "Beta"}}})
    _add_language(root, "de", {"config": {"a": "Alpha-DE"}})  # "b" missing
    _add_language(root, "nl", {"config": {"a": "Alpha-NL", "b": "Beta-NL"}})
    _add_language(root, "cs", {"config": {"a": "Alpha-CS", "b": "Beta-CS"}})

    incomplete = builder.incomplete_languages(root)

    assert incomplete["de"] == ["config.b"]
    assert "nl" not in incomplete

    _add_language(root, "de", {"config": {"a": "Alpha-DE", "b": "Beta-DE"}})
    assert builder.incomplete_languages(root) == {}


def test_orphan_languages_names_every_extra_key(tmp_path: Path) -> None:
    """--require-complete also flags keys a language holds but English lacks (review L3).

    A key with no English counterpart can never be referenced by code, so it is
    dead weight; the one-way missing-key check let it through unnoticed.
    """
    root = _mini_repo(tmp_path, {"config": {"config": {"a": "Alpha"}}})
    _add_language(root, "de", {"config": {"a": "Alpha-DE", "ghost": "Ghost-DE"}})  # "ghost" is extra
    _add_language(root, "nl", {"config": {"a": "Alpha-NL"}})
    _add_language(root, "cs", {"config": {"a": "Alpha-CS"}})

    assert builder.orphan_languages(root) == {"de": ["config.ghost"]}
    assert builder.incomplete_languages(root) == {}, "an orphan is not a missing key"


def test_check_require_complete_flags_orphans(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """main --check --require-complete exits 1 on an orphan, and 0 once it is gone."""
    root = _mini_repo(tmp_path, {"config": {"config": {"a": "Alpha"}}})
    _add_language(root, "de", {"config": {"a": "Alpha-DE", "ghost": "Ghost-DE"}})
    _add_language(root, "nl", {"config": {"a": "Alpha-NL"}})
    _add_language(root, "cs", {"config": {"a": "Alpha-CS"}})
    builder.generate(root)  # generated files fresh, so only the completeness gate can fail

    assert builder.main(["--check", "--require-complete", "--root", str(root)]) == 1
    assert "de carries a key English does not have: config.ghost" in capsys.readouterr().out

    _add_language(root, "de", {"config": {"a": "Alpha-DE"}})
    builder.generate(root)  # the language file moves with the fragment, so drift stays clean
    assert builder.main(["--check", "--require-complete", "--root", str(root)]) == 0


def test_require_complete_without_check_is_rejected(tmp_path: Path) -> None:
    """--require-complete without --check is an error, not a silently ignored flag (review L3)."""
    root = _mini_repo(tmp_path, {"config": {"config": {"a": "Alpha"}}})
    with pytest.raises(SystemExit) as exit_info:
        builder.main(["--require-complete", "--root", str(root)])
    assert exit_info.value.code == 2  # argparse usage error: the flag did nothing on its own


def test_generated_files_place_config_subentries_at_the_top_level() -> None:
    """hassfest wants ``config_subentries`` as a top-level category, not under ``config``.

    HA's translation helper builds one category per top-level key of
    ``translations/<lang>.json`` (``_build_category_cache`` in
    ``homeassistant/helpers/translation.py``), and core's own subentry
    integrations (``forecast_solar``) carry the texts there; hassfest rejects
    the nested shape outright (CI run 46692982163: "not a valid option at
    'config.config_subentries'"). Every generated file must therefore hold
    ``config_subentries.value_link`` at the top level and nowhere under
    ``config``.
    """
    integration = REPO_ROOT / "custom_components" / "loxone_miniserver"
    generated = [
        integration / "strings.json",
        *(integration / "translations" / f"{lang}.json" for lang in builder.LANGUAGES),
    ]
    for path in generated:
        tree = json.loads(path.read_text(encoding="utf-8"))
        value_link = tree["config_subentries"]["value_link"]
        assert value_link["entry_type"], path
        assert value_link["initiate_flow"]["user"], path
        assert "config_subentries" not in tree.get("config", {}), path


#: The kinds the review lists, in :class:`FindingKind` spelling, minus
#: ``not_continued`` (a notice, never a list group).
_REPORT_KINDS = (
    "service",
    "event_trigger",
    "event_fire",
    "device_automation",
    "template",
    "group",
    "data_key",
    "select_option",
    "yaml_sensor",
)

#: The legacy services with a named replacement, plus the ``other`` fallback.
_REPORT_SERVICES = (
    "loxone_event_websocket_command",
    "loxone_event_secured_websocket_command",
    "loxone_sync_areas",
    "loxone_reload",
    "loxone_refresh_token",
    "loxone_enable_sun_automation",
    "loxone_disable_sun_automation",
    "loxone_quick_shade",
    "other",
)

#: The flat ``common`` slugs the takeover review scanner reads at runtime
#: (``takeover/scanner._t``, WP-CI.3): the 29 report pieces of
#: ``takeover_review`` moved out of the issue verbatim, plus the four line
#: fragments T.2c added (the path prefix, the two source stores and the
#: YAML-sensor sentence: the words a populated line used to build in English),
#: plus the five T.2d moved out of the finding producers (the token refresh's
#: two field-list wordings, the two select details and the platform-attribute
#: sentence: English prose a populated line still carried).
REVIEW_REPORT_TEXTS = (
    "takeover_review_at_path",
    "takeover_review_detail_platform_attribute",
    "takeover_review_detail_select_option",
    "takeover_review_detail_select_state",
    "takeover_review_detail_service_fields",
    "takeover_review_detail_service_no_fields",
    "takeover_review_group_area",
    "takeover_review_more",
    "takeover_review_source_groups",
    "takeover_review_source_registry",
    "takeover_review_yaml_detail",
    *(f"takeover_review_kind_{kind}" for kind in _REPORT_KINDS),
    *(f"takeover_review_advice_{kind}" for kind in _REPORT_KINDS),
    *(f"takeover_review_services_{service}" for service in _REPORT_SERVICES),
)


def test_generated_files_place_the_review_report_texts_in_the_common_category() -> None:
    """The review's runtime texts are flat ``common`` slugs in every generated file.

    The hassfest issues schema allows only ``title``, ``short_title`` and one
    of ``description``/``fix_flow`` under an issue, so the report pieces the
    scanner renders into the ``findings`` placeholder live in ``common`` —
    the category core itself reads at runtime (``media_source/models.py``)
    and that HA's translation helper exposes like any other (WP-CI.3).
    """
    integration = REPO_ROOT / "custom_components" / "loxone_miniserver"
    generated = [
        integration / "strings.json",
        *(integration / "translations" / f"{lang}.json" for lang in builder.LANGUAGES),
    ]
    for path in generated:
        tree = json.loads(path.read_text(encoding="utf-8"))
        common = tree["common"]
        missing = sorted(slug for slug in REVIEW_REPORT_TEXTS if not common.get(slug))
        assert missing == [], f"{path.name}: report texts missing from common: {missing}"


def test_build_regenerates_the_custom_tree(tmp_path: Path) -> None:
    """WP-P.19: a build writes the sources and then the generated custom_components/ tree."""
    reference = "[%key:common::config_flow::abort::reauth_successful%]"
    root = _mini_repo(tmp_path, {"config": {"config": {"abort": {"reauth_successful": reference}}}})
    core = root / "integration" / "loxone_miniserver"
    core.mkdir(parents=True)
    (core / "manifest.json").write_text('{"domain": "loxone_miniserver", "name": "Loxone"}\n', encoding="utf-8")
    assert builder.main(["--root", str(root)]) == 0
    shipped = root / "custom_components" / "loxone_miniserver"
    assert json.loads((core / "strings.json").read_text(encoding="utf-8")) == {
        "config": {"abort": {"reauth_successful": reference}},
    }
    assert json.loads((shipped / "strings.json").read_text(encoding="utf-8")) == {
        "config": {"abort": {"reauth_successful": "Re-authentication was successful"}},
    }
    assert (shipped / "translations" / "en.json").read_bytes() == (shipped / "strings.json").read_bytes()
    assert (shipped / "manifest.json").is_file()


def _full_mini_repo(tmp_path: Path) -> Path:
    """A mini repo with the core-bound manifest, so the custom stage runs."""
    root = _mini_repo(tmp_path, {"config": {"config": {"title": "Loxone"}}})
    core = root / "integration" / "loxone_miniserver"
    core.mkdir(parents=True)
    (core / "manifest.json").write_text('{"domain": "loxone_miniserver", "name": "Loxone"}\n', encoding="utf-8")
    return root


def test_build_rebuilds_the_custom_stage_after_a_failed_run(tmp_path: Path) -> None:
    """WP-P.19b (review M-4): a retry after a failed second stage finishes the chain.

    The first run merges the fragments and then build_custom fails (the
    same non-.py file in both source trees is a LayoutError). The retry
    has nothing left to write in the first stage; the old code then
    skipped the custom build and exited 0 while custom_components/ was
    still missing.
    """
    root = _full_mini_repo(tmp_path)
    overlay = root / "custom" / "overlay"
    overlay.mkdir(parents=True)
    (root / "integration" / "loxone_miniserver" / "README.md").write_text("core\n", encoding="utf-8")
    (overlay / "README.md").write_text("custom\n", encoding="utf-8")
    assert builder.main(["--root", str(root)]) == 2, "the collision must fail the build"
    shipped = root / "custom_components" / "loxone_miniserver"
    assert not shipped.is_dir()
    assert (root / "integration" / "loxone_miniserver" / "strings.json").is_file(), "stage one wrote"
    (root / "integration" / "loxone_miniserver" / "README.md").unlink()
    (overlay / "README.md").unlink()
    assert builder.main(["--root", str(root)]) == 0
    assert json.loads((shipped / "strings.json").read_text(encoding="utf-8")) == {"config": {"title": "Loxone"}}


def test_check_flags_stale_shipped_translations(tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    """WP-P.19b (review M-4): an edited shipped translations/en.json fails --check.

    The shipped files are build_custom's output, invisible to a
    fragments-only check; --check therefore delegates to
    `build_custom.py --check` on a full checkout, and a plain build heals it.
    The drift line is printed by that child process, so ``capfd`` (file
    descriptors, not ``sys.stdout``) captures it, and the capture is
    cleared after the setup build so its ``wrote …`` lines cannot satisfy
    the assertion (WP-P.19c, review P.19b minor 5).
    """
    root = _full_mini_repo(tmp_path)
    assert builder.main(["--root", str(root)]) == 0
    shipped_en = root / "custom_components" / "loxone_miniserver" / "translations" / "en.json"
    shipped_en.write_text(shipped_en.read_text(encoding="utf-8") + " \n", encoding="utf-8")
    capfd.readouterr()
    assert builder.main(["--check", "--root", str(root)]) == 1
    stale_line = "custom_components/loxone_miniserver: stale: translations/en.json"
    assert stale_line in capfd.readouterr().out.splitlines()
    assert builder.main(["--root", str(root)]) == 0
    assert builder.main(["--check", "--root", str(root)]) == 0
