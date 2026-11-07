"""The HACS release zip installs where HACS puts it (WP-F.2, finding I-7).

HACS unpacks a release asset with ``extractall`` **into**
``<config>/custom_components/loxone_miniserver/``, so the archive must hold
the integration's own files at its root. These tests build the zip with
``scripts/build_release_zip.py``, extract it the way HACS does, and load the
extracted copy as a custom integration on the real ``hass`` fixture. The
non-vacuity proof (reintroducing the old ``relative_to("custom_components")``
layout makes the extract and load tests fail) is recorded in the commit body.
"""

from __future__ import annotations

import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant import loader
from homeassistant.core import HomeAssistant

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "build_release_zip.py"
JUNK = ("__pycache__", ".mypy_cache", ".ruff_cache", ".pytest_cache", ".DS_Store")


def _run(*argv: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(SCRIPT), *argv], capture_output=True, text=True, check=False)


def _build(tmp_path: Path) -> Path:
    zip_path = tmp_path / "loxone_miniserver.zip"
    result = _run(str(zip_path))
    assert result.returncode == 0, result.stderr
    return zip_path


def _hacs_extract(zip_path: Path, config_dir: Path) -> Path:
    """Unpack the asset the way HACS does: ``extractall`` into custom_components/<domain>."""
    dest = config_dir / "custom_components" / DOMAIN
    dest.mkdir(parents=True)
    with zipfile.ZipFile(zip_path) as archive:
        archive.extractall(dest)
    return dest


def test_zip_roots_the_integration_for_hacs(tmp_path: Path) -> None:
    extracted = _hacs_extract(_build(tmp_path), tmp_path)
    manifest = json.loads((extracted / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["domain"] == DOMAIN
    assert not (extracted / DOMAIN).exists(), "the zip nests the integration one directory too deep (I-7)"


def test_zip_ships_no_caches(tmp_path: Path) -> None:
    with zipfile.ZipFile(_build(tmp_path)) as archive:
        names = archive.namelist()
    assert "manifest.json" in names  # the checkout really has files to ship
    for junk in JUNK:
        assert not any(junk in name for name in names), f"{junk} leaked into the release zip"


def test_zip_is_deterministic(tmp_path: Path) -> None:
    assert _build(tmp_path / "a").read_bytes() == _build(tmp_path / "b").read_bytes()


def test_check_version_rejects_a_mismatched_tag(tmp_path: Path) -> None:
    fake = tmp_path / "repo"
    integration = fake / "custom_components" / DOMAIN
    integration.mkdir(parents=True)
    (integration / "manifest.json").write_text(json.dumps({"domain": DOMAIN, "version": "0.1.0"}), encoding="utf-8")
    bad = _run(str(tmp_path / "out.zip"), "--root", str(fake), "--check-version", "v0.1.1")
    assert bad.returncode != 0
    assert "0.1.1" in bad.stderr
    assert "0.1.0" in bad.stderr
    assert not (tmp_path / "out.zip").exists(), "a rejected tag must not leave a zip behind"
    good = _run(str(tmp_path / "out.zip"), "--root", str(fake), "--check-version", "0.1.0")
    assert good.returncode == 0, good.stderr
    with zipfile.ZipFile(tmp_path / "out.zip") as archive:
        assert archive.namelist() == ["manifest.json"]  # relative to the integration, I-7


async def test_extracted_copy_loads_as_a_custom_integration(
    hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    extracted = _hacs_extract(_build(tmp_path), tmp_path)
    # The loader takes custom integrations from ``custom_components`` packages
    # on sys.path (first directory holding the domain wins). Put the extracted
    # HACS layout first, drop the package import caches and the loader cache -
    # the same switch the plugin's enable_custom_integrations fixture uses - and
    # Home Assistant sees the extracted copy. Nothing is mocked.
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    monkeypatch.setattr(sys, "path", [str(tmp_path), *list(sys.path)])
    monkeypatch.delitem(sys.modules, "custom_components", raising=False)
    monkeypatch.delitem(sys.modules, f"custom_components.{DOMAIN}", raising=False)
    monkeypatch.delitem(sys.modules, f"custom_components.{DOMAIN}.const", raising=False)
    try:
        integration = await loader.async_get_integration(hass, DOMAIN)
    finally:
        hass.data.pop(loader.DATA_CUSTOM_COMPONENTS, None)  # never leak the tmp copy into later tests
    assert integration.file_path == extracted
    repo_manifest = json.loads((REPO_ROOT / "custom_components" / DOMAIN / "manifest.json").read_text(encoding="utf-8"))
    assert integration.version == repo_manifest["version"]
