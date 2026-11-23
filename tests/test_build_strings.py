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
    strings = json.loads(targets[tmp_path / "custom_components/loxone_miniserver/strings.json"])
    assert strings == {
        "config": {"abort": {"bad": {"reason": "no"}}},
        "exceptions": {"boom": {"message": "ow"}},
    }
    english = json.loads(targets[tmp_path / "custom_components/loxone_miniserver/translations/en.json"])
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
    english = root / "custom_components/loxone_miniserver/translations/en.json"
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
