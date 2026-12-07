#!/usr/bin/env bash
# Run Home Assistant core's own checks on an exported loxone_miniserver tree (WP-P.21).
#
# Expects a core checkout into which scripts/export_core.py has written the
# integration (homeassistant/components/loxone_miniserver/) and its core-layout
# tests (tests/components/loxone_miniserver/).
#
# The venv (step `venv`, <core>/.venv-loxone by default) is built with uv,
# offline unless --online is given:
#   * pytest-homeassistant[bluetooth]==<core version>: the test plugin core's
#     tests are built on; it pins homeassistant==<core version> and brings
#     pytest, pytest-socket, syrupy, freezegun, respx and aiohasupervisor (the
#     [bluetooth] extra), which core's tests/components/conftest.py imports;
#   * from core's requirements files, at core's pins: tqdm (hassfest), ruff
#     (hassfest formats generated files with it), pylint, astroid,
#     pylint-per-file-ignores (core's pylint plugins), pytest-cov,
#     pytest-unordered, pytest-timeout;
#   * numpy and PyTurboJPEG at core's pins: the camera platform imports
#     homeassistant.components.stream, which needs them (av is not installed:
#     only the stream worker needs it);
#   * the integration's own requirements from the exported manifest.json, or
#     --aioloxone <path|spec> instead (an editable sibling checkout in
#     development).
# homeassistant itself is imported from the checkout, not from the wheel: every
# step runs from <core> with <core> first on sys.path, so the exported
# integration is a built-in component. The wheel's version must equal the
# checkout's, and both must equal this repository's pytest-homeassistant pin
# (--any-ha skips the second check).
#
# Steps: venv | hassfest | import | pylint | pytest | all (in that order).
# Exit codes: 0 ok, 1 a check failed, 2 usage or setup error (a bad option, an
# unreadable manifest, uv failing for any other reason, also online), 3 a package
# is not available offline (uv says it "needs to be downloaded"; the message names
# it), 4 no core tests were exported.
#
# --any-ha skips the check that the checkout's version equals this repository's
# pytest-homeassistant pin; the plugin is still installed at the checkout's
# version, so the checkout must be a released tag (a dev checkout has no
# matching pytest-homeassistant on the index).

set -euo pipefail

DOMAIN=loxone_miniserver
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CORE="${REPO_ROOT}/../core"
VENV=.venv-loxone
AIOLOXONE=""
ONLINE=0
ANY_HA=0
STEP=""
PYTEST_ARGS=()

usage() {
    sed -n '2,/^$/p' "$0" | sed 's/^# \{0,1\}//'
    echo "usage: $0 [--core DIR] [--venv NAME] [--aioloxone PATH|SPEC] [--online] [--any-ha] STEP [-- PYTEST_ARGS...]"
}

die() { echo "core_test: $1" >&2; exit "${2:-2}"; }

# The operand of option $1, or a usage error when there is none.
operand() {
    [[ $# -ge 2 && -n "$2" && "$2" != --* ]] || { usage >&2; die "$1 needs a value"; }
    echo "$2"
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --core) CORE="$(operand "$@")" || exit 2; shift 2 ;;
        --venv) VENV="$(operand "$@")" || exit 2; shift 2 ;;
        --aioloxone) AIOLOXONE="$(operand "$@")" || exit 2; shift 2 ;;
        --online) ONLINE=1; shift ;;
        --any-ha) ANY_HA=1; shift ;;
        -h|--help) usage; exit 0 ;;
        --) shift; PYTEST_ARGS=("$@"); break ;;
        venv|hassfest|import|pylint|pytest|all)
            [[ -z "$STEP" ]] || die "one step at a time (got $STEP and $1)"
            STEP="$1"; shift ;;
        *) usage >&2; die "unknown argument: $1" ;;
    esac
done
[[ -n "$STEP" ]] || { usage >&2; die "no step given"; }

[[ -d "$CORE/homeassistant/components" && -d "$CORE/script/hassfest" ]] \
    || die "$CORE is not a Home Assistant core checkout"
CORE="$(cd "$CORE" && pwd)"
COMPONENT="homeassistant/components/$DOMAIN"
TESTS="tests/components/$DOMAIN"

# The checkout's version, e.g. 2026.11.0.
core_version() {
    local const="$CORE/homeassistant/const.py" major minor patch
    major=$(sed -nE 's/^MAJOR_VERSION: Final = ([0-9]+)$/\1/p' "$const")
    minor=$(sed -nE 's/^MINOR_VERSION: Final = ([0-9]+)$/\1/p' "$const")
    patch=$(sed -nE 's/^PATCH_VERSION: Final = "([^"]+)"$/\1/p' "$const")
    [[ -n "$major" && -n "$minor" && -n "$patch" ]] || die "cannot read the version from $const"
    echo "$major.$minor.$patch"
}

# This repository's pinned Home Assistant (pytest-homeassistant==X pins homeassistant==X).
repo_pin() {
    sed -nE 's/^ *"pytest-homeassistant==([^"]+)".*/\1/p' "$REPO_ROOT/pyproject.toml" | head -n1
}

# name==version as core pins it in its requirement files.
core_pin() {
    local name="$1" line
    line=$(grep -ihE "^${name}==" "$CORE/requirements_test.txt" "$CORE/requirements_test_pre_commit.txt" \
        "$CORE/homeassistant/package_constraints.txt" "$CORE/requirements_all.txt" 2>/dev/null | head -n1 || true)
    [[ -n "$line" ]] || die "core pins no version of $name"
    echo "${line%%[[:space:]]*}"
}

HA_VERSION="$(core_version)"
if [[ "$ANY_HA" -eq 0 ]]; then
    PIN="$(repo_pin)"
    [[ "$PIN" == "$HA_VERSION" ]] \
        || die "core checkout is $HA_VERSION but this repository pins pytest-homeassistant==$PIN (--any-ha to run anyway)"
fi
PY="$CORE/$VENV/bin/python"

step_venv() {
    local offline=(--offline) reqs=() name
    [[ "$ONLINE" -eq 1 ]] && offline=()
    reqs+=("pytest-homeassistant[bluetooth]==$HA_VERSION")
    for name in tqdm ruff pylint astroid pylint-per-file-ignores pytest-cov pytest-unordered pytest-timeout numpy PyTurboJPEG; do
        reqs+=("$(core_pin "$name")")
    done
    if [[ -n "$AIOLOXONE" ]]; then
        if [[ -d "$AIOLOXONE" ]]; then reqs+=(-e "$AIOLOXONE"); else reqs+=("$AIOLOXONE"); fi
    else
        [[ -f "$CORE/$COMPONENT/manifest.json" ]] || die "no exported $COMPONENT/manifest.json (run export_core.py first)"
        # A command substitution, not a process substitution: its status is checked,
        # so a manifest that does not parse stops here, before anything is installed.
        local manifest_reqs
        manifest_reqs=$(python3 -c '
import json, sys
reqs = json.load(open(sys.argv[1])).get("requirements", [])
if not isinstance(reqs, list) or not all(isinstance(r, str) for r in reqs):
    sys.exit("requirements is not a list of strings")
print("\n".join(reqs))' "$CORE/$COMPONENT/manifest.json" 2>&1) \
            || die "cannot read the requirements of $COMPONENT/manifest.json: ${manifest_reqs##*$'\n'}"
        while IFS= read -r req; do [[ -n "$req" ]] && reqs+=("$req"); done <<<"$manifest_reqs"
    fi
    echo "core_test: venv $CORE/$VENV (Home Assistant $HA_VERSION${offline:+, offline})"
    local out
    if ! out=$(uv venv ${offline[@]+"${offline[@]}"} --allow-existing --python 3.14 "$CORE/$VENV" 2>&1); then
        echo "$out" >&2
        die "cannot create the venv at $CORE/$VENV"
    fi
    echo "$out"
    if ! out=$(uv pip install ${offline[@]+"${offline[@]}"} --python "$PY" "${reqs[@]}" 2>&1); then
        echo "$out" >&2
        if [[ "$ONLINE" -eq 0 ]] && grep -q "needs to be downloaded" <<<"$out"; then
            die "the venv cannot be built offline - the packages named above are not in the uv cache" 3
        fi
        die "the venv cannot be built - uv failed (see above)"
    fi
    echo "$out" | tail -n 3
}

need_venv() { [[ -x "$PY" ]] || die "no venv at $CORE/$VENV (run the venv step first)"; }
need_component() { [[ -f "$CORE/$COMPONENT/manifest.json" ]] || die "no exported $COMPONENT (run export_core.py first)"; }

step_hassfest() {
    need_venv; need_component
    local path=""
    [[ -d "$CORE/packages/hassfest" ]] && path="packages/hassfest"
    (cd "$CORE" && PYTHONPATH="$path" "$PY" -m script.hassfest --integration-path "$COMPONENT") || return 1
}

step_import() {
    need_venv; need_component
    (cd "$CORE" && "$PY" - "$DOMAIN" <<'PY') || return 1
import importlib, pathlib, sys
sys.path.insert(0, ".")
domain = sys.argv[1]
import homeassistant
origin = pathlib.Path(homeassistant.__file__).resolve().parent
if origin != pathlib.Path("homeassistant").resolve():
    sys.exit(f"homeassistant imported from {origin}, not from the checkout")
modules = sorted(pathlib.Path("homeassistant/components", domain).glob("*.py"))
for path in modules:
    suffix = "" if path.stem == "__init__" else f".{path.stem}"
    importlib.import_module(f"homeassistant.components.{domain}{suffix}")
print(f"core_test: imported {len(modules)} modules of homeassistant.components.{domain}")
PY
}

step_pylint() {
    need_venv; need_component
    (cd "$CORE" && PYTHONPATH="packages/pylint-home-assistant" "$PY" -m pylint "$COMPONENT") || return 1
}

step_pytest() {
    need_venv; need_component
    [[ -d "$CORE/$TESTS" ]] || die "no core tests at $TESTS (export_core.py exported none for this PR)" 4
    (cd "$CORE" && "$PY" -m script.translations develop --integration "$DOMAIN") || return 1
    (cd "$CORE" && "$PY" -m pytest "$TESTS" -p no:cacheprovider ${PYTEST_ARGS[@]+"${PYTEST_ARGS[@]}"}) || return 1
}

case "$STEP" in
    venv) step_venv ;;
    hassfest) step_hassfest || exit 1 ;;
    import) step_import || exit 1 ;;
    pylint) step_pylint || exit 1 ;;
    pytest) step_pytest || exit 1 ;;
    all)
        step_venv
        for step in step_hassfest step_import step_pylint step_pytest; do
            "$step" || exit 1
        done
        ;;
esac
