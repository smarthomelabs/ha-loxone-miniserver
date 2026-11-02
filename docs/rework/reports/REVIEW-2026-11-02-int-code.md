# Integration code review — ha-loxone-miniserver @ 504ca59 (2026-11-02)

5 blocking-for-B.3, 7 major, 6 minor. Checked in a throwaway worktree (pytest 78 passed / 24 skipped,
ruff, mypy strict, prek green locally) and against CI runs 41356865129 / 41445356815 (both red).

| id | severity | where | finding | package |
|---|---|---|---|---|
| I-1 | blocking-for-B.3 | `.github/workflows/ci.yaml:41-46, 65-70, 93-98, 208-213, 238-243, 290-295` | library checkout to `path: ../aioloxone` is refused by actions/checkout ("Repository path … is not under …"); 8 of 12 jobs die before `uv sync`; library repo is private (default token cannot read it); env var misspelt `AILOXONE_*` | F.2 |
| I-2 | blocking-for-B.3 | `manifest.json`, `strings/en/config.json` → `strings.json`/`translations/en.json`, `__init__.py:26` | hassfest: manifest keys not sorted (domain, name, then alphabetical); strings.json lacks `config.step`; `config.abort.not_implemented` is an object, not a string (UI shows a raw key); CONFIG_SCHEMA missing | F.1 |
| I-3 | blocking-for-B.3 | `pyproject.toml:27`, `uv.lock` (HA 2026.10.4) vs `WP-B.3…md:113-116,133`, `tests/quality_scale/checks.py:758-767` | B.3 mandates 2026.11 APIs (None-returning setup, `async_unload_platforms_or_raise`) the locked HA cannot run; no pytest-homeassistant-custom-component release for 2026.11 yet (0.13.375 pins 2026.10.4) | F.3 |
| I-4 | major | `ci.yaml:90-133`, `requirements/ha-min.txt:6` | min/latest/beta rows all run 2026.10.4; floor and beta never tested in CI; AGENTS.md and docs/development.md claim otherwise | F.3 |
| I-5 | blocking-for-B.3 | `pyproject.toml:53`, `docs/development.md:18-22` | `../aioloxone` resolves via `~/github/wt/aioloxone` to the shared checkout, which sits on a WIP branch — local tests run against an unmerged library | F.3 |
| I-6 | blocking-for-B.3 | `tests/quality_scale/checks.py:216-230, 299-313` | runtime-data / test-before-setup checks take any module-level `async_setup_entry` as the entry setup; B.3's delegating `__init__.py` and every platform module fail; annotated assignment not recognised | F.4 |
| I-7 | major | `.github/workflows/release.yml:36-46`, `README.md:19-20` | release zip starts with `loxone_miniserver/…`; HACS extracts into `custom_components/<domain>` → one level too deep | F.2 |
| I-8 | major | `ci.yaml:232-249` | gitleaks runs `--pre-commit --staged`; CI stages nothing, so it scans no content (planted token passes) | F.2 |
| I-9 | major | `ci.yaml:192-199` | HACS action cannot validate a private repo; once public it fails on missing repository topics | F.2 |
| I-10 | major | `scripts/guard/_lib.sh:10-11` | guards cite branch protection, CODEOWNERS and a DCO check as binding gates; none exists (no CODEOWNERS, no DCO workflow, protection API 403 on a private free repo) | F.2 |
| I-11 | major | `tests/test_quality_scale.py:160-170` | `data_description` check never reaches reauth/reconfigure/DHCP forms (flows started without an entry/discovery data; bare `except Exception: continue`) | F.4 |
| I-12 | major | `docs/quality-scale.md:37-41` | doc says no rule flips without its check passing; 15 rules have no check (B.3 flips async-dependency and log-when-unavailable) | F.4 |
| I-13 | minor | `tests/quality_scale/rulefile.py:91` | `len(line) > 3` drops 77 MDI names (fan, key, lan, hub, cog); 7370 load vs 7447; `mdi:fan` rejected (bites B.10) | F.4 |
| I-14 | minor | `docs/integration.md:45-66` | platform → WP numbering off by one or two | F.5 |
| I-15 | minor | `scripts/guard/guard_bash.sh:30, 42`, `.claude/settings.json` | `git --no-pager push`, `git -P push`, `git --git-dir=.git --no-replace-objects push`, `git -C . tag v1` pass the guard | F.5 |
| I-16 | minor | `WP-B.3…md:27, 93, 126` | names `ConnectionEvent` (library exports `ConnectionChanged`); "read first" incident doc exists in neither repo (behaviour now in aioloxone `docs/spec/transport.md` §7.5) | F.3 |
| I-17 | minor | `AGENTS.md:32-34, 51, 59-60` | repo map predates B.3's `entry.py`/`runtime.py`; says `uv run pytest` runs the coverage gate; CI matrix claim false (I-4) | F.5 |
| I-18 | minor | `docs/development.md:10, 67, 69`, `README.md:12` | non-existent `build_strings` hook; wrong venv name; interpreter from another checkout; Apache-2.0 called "MIT-family" | F.3 / F.5 |

Checked and sound: hacs.json, manifest HACS keys/category, brand art, the 54 rule ids, check_coverage.py,
translated-exception pattern, prove_nonvacuous.sh.
