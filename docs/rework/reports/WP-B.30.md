# WP-B.30 — Release gate: parity complete, translations, coverage, quality scale

Branch `wp/B.30-release-gate` (rebased onto `main` at `95d1e94`; the original
first round sits on the backup branch `backup/wp-b30-c10` — see §5), worktree
`~/github/wt/B.30/ha-loxone-miniserver`. Home Assistant **2026.11.0** (the pin
in `uv.lock`; the floor venv `pytest-ha202611` runs the same floor),
`aioloxone==0.0.1` pinned in `manifest.json`, resolved from the sibling
checkout `../aioloxone`. 2026-11-24.

## 1. What changed

| File | One line |
|---|---|
| `strings/de/`, `strings/nl/`, `strings/cs/` (per-domain files) | every English key now exists in German, Dutch and Czech; `build_strings.py --check --require-complete` refuses a language with a missing key, so a new English string is a build failure, not English text on a German card; nothing was copied from another project's catalogs |
| `tests/parity/` (`test_parity.py`, `test_entity_contract.py`, `checks.py`, `entity_contract.json` new, `pending/` removed, `not_continued.yaml` new in round 2) | `pending/` is gone: 143 frozen records = 131 reproduced + the 12 never-pushed energy ids, which round 2 lists as **removals** in `not_continued.yaml` (owner decision Q2: "those are removals, not exceptions"); the new 136-row attribute contract pins unit, device class, state class, display precision, entity category and default-on state per delivered entity, each claim tagged by §3a — 39 rows reject on drift, 27 warn until `LC-I.F7-2`, 70 claim nothing (research 08 §2.1) |
| `climate.py`, `services.py`, `entry.py`, `takeover/adopt.py`, `exceptions.py` | the checker's grammar is literal: 30 raise sites now spell `translation_key`/`translation_domain` at the site (the `_refuse` helpers and the key-taking `AuthFailedError`/`TakeoverConflictError` hid it), the two uncalled classes are gone, the rest stay bare markers; one `_LOGGER.debug` that would have made the raise a log-and-raise was dropped |
| `tests/takeover/test_repairs_guards.py` (5 tests new) | the fix flows refuse a world changed mid-dialog: fix data without a usable entry id (never guessed, never formatted into a storage key), and `confirm` re-checking phase, legacy entry and snapshot at submit; `takeover/repairs.py` 100 % |
| `tests/platforms/test_camera.py` (10 tests new), `camera.py` (comments only) | first-frame reader edges (silent EOF, junk before the frame, flood past the cap with the frame only after it, half body, bounded wait), the 401 `alertImage` surfaced once, the relative alert with no host, re-add re-read with one read in flight, replies/refusals from a session replaced mid-flight dropped, whole URL streams without parts; the two `# pragma: no cover` lines first-round added for unreachable branches are deleted again in round 2 (`2be7f1a`) — both guards were dead code, removed |
| `config_flow.py` | `async_get_options_flow` annotates `LoxoneConfigEntry` — the last entry-taking function the entry-point check flagged |
| `quality_scale.yaml`, `tests/quality_scale/ownership.json` | eight rules → done (`test-coverage`, `entity-category`, `entity-device-class`, `entity-disabled-by-default`, `entity-translations`, `exception-translations`, `icon-translations`, `strict-typing`), the three without gated checks carrying real evidence node ids |
| `manifest.json` | `categories`: `hubs_protocols.building_automation`, `hubs_protocols.smart_home_hubs` (owner decision I-D2) |
| `docs/release-gate.md` (new), `CHANGELOG.md` | the gate as an executable checklist with per-row "who judges", the recorded verdicts, and the non-vacuity table |

Commits (`git log --oneline main..HEAD`; no merges, no pushes) — round 1;
review round 2 added the ten commits listed in §7:

```
8e27cab docs: make the release gate an executable checklist
d1144b4 quality: mark the rules WP-B.30 delivered done
e9eedee typing: annotate the options flow entry with the typed alias
bd612aa test(camera): guard the stream reader and the session rules it lives by
0d23175 test(takeover): guard the fix flows against a world changed mid-dialog
82c2311 exceptions: carry the translation key at every raise site
80bbdc9 test: cover the adoption guards, preview edges and camera refusals
b53456f test(parity): freeze the attribute contract and retire the pending lists
433d207 i18n: complete German, Dutch and Czech for every English key
```

## 2. Verification (each command, last lines, final tree)

Recorded on the final tree of review round 2 (the §7 commits; round 1's
record of 1992 is this file's history):

```
$ uv run --frozen pytest -q
472 snapshots passed.
1998 passed, 4 skipped, 7 warnings in 320.86s (0:05:20)

$ uv run --frozen python scripts/check_coverage.py
100 % file diagnostics.py: enforced
Coverage gate passed for 62 modules.

$ PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q   # floor 2026.11.0
472 snapshots passed.
1998 passed, 4 skipped, 8 warnings in 326.30s (0:05:26)

$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date
$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date
$ uv run --frozen python scripts/gen_entity_contract.py --check   # exit 0
$ uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date

$ uv run --frozen prek run --all-files
(18 hooks) — all Passed
$ uv run --frozen mypy
Success: no issues found in 185 source files
```

The 4 skips are the by-design `require()` skips of rules still `todo`.

## 3. Non-vacuity (hard rule 5)

Every new guard test was proven by breaking its guard and watching it fail —
per test, recorded in the commit bodies of `80bbdc9`, `0d23175` and `bd612aa`.
In addition, the four gate proofs in §3 of `docs/release-gate.md`: contract
unit flip → contract test red; `de` key rename → strings gate exit 1; dynamic
`translation_key=k` → checker test red; **deleting the four new
`test_repairs_guards` tests → `check_coverage.py` exits 1 naming
`90.26 % takeover/repairs.py`**, restored → 1992 pass, gate green.

One guard no test can see is said rather than hidden: the relative-`alertImage`
guard in `camera.py` behaves identically without itself (the absolute-URL
check two lines below refuses the same input); its test pins the observable
half — no dial, no image.

## 4. Judgement left to the owner

- **hassfest / categories (I-D2):** settled locally (round 2, T2): HA
  2026.11's `homeassistant/generated/integration_categories.json` lists both
  slugs and 50 core manifests already pair two subcategories of one
  category. hassfest (CI, Docker) still has the last word; if it refuses,
  the recorded fallback is the single `hubs_protocols.building_automation`
  slug — card, `tests/test_bootstrap.py` and `docs/release-gate.md` §4 agree.
- **Native-speaker review wanted (owner question Q5):** German, Dutch,
  Czech. The machine proves key completeness, not wording. Review round 2
  fixed every wording defect the reviewer's spot-check found (M5, §7), but
  a full native read of the three catalogs is the owner's to commission.
- **CI proposal (workflows are owner-maintained, unchanged here):** add
  `python scripts/build_strings.py --check --require-complete` to the lint job.
- **`LC-I.F7-2`** must land before the inferred contract rows can stop
  warning (they never reject until then).

## 5. History incident

The first round of this WP (translations + contract) was committed onto a
worktree whose branch base went stale while `main` moved; recovery rebased
the three first-round commits (translations, contract, guards) onto the new
`main` `95d1e94`. The pre-rebase state is kept on `backup/wp-b30-c10` in this repository until the owner prunes it.
Nothing was pushed; `main` was never touched.

## 6. Deliberately not done

- No CI file edits (owner-maintained per the card).
- No push, PR, or issue interaction (hard rule 10).
- `gen_parity_pending.py` still has no `--check` mode; it regenerates nothing
  anymore because `pending/` is gone — removing the script is C-work.

## 7. Review round 2 (MERGE-WITH-FIXES verdict, all findings fixed)

The review (`~/github/wt/B.30/B.30-review.md`, verdict MERGE-WITH-FIXES,
`main` unmoved at `95d1e94` so no rebase) found H1–H2, M1–M6, L1–L4. Four
owner questions were answered first and their decisions are marked below.
Ten commits, one item (or one language) each:

```
958b6fe parity: make the phantom energy ids removals and pin the named exceptions
4e365d2 test(parity): reject on the energy claims WP-B.12 enforced, warn on totalNeg
e97bb2f test(parity): enforce the category and default-on claims §3a names
005ed91 quality: the icon rule also sees the class-attribute spelling
75acc38 translations: fix the Czech meaning errors of review round 2
fa21fe8 translations: fix the German meaning and grammar errors of round 2
20603ab translations: fix the Dutch meaning errors of review round 2
296a364 build: require-complete without --check errors, orphans now flagged
2be7f1a camera: delete the two unreachable guards and their pragmas
ab5a1d2 docs: state what round 2 measured, and pin the helper's key set
```

| Finding | Fix and decision | Proof (real failing line, defect reinserted) |
|---|---|---|
| **H1** contract looser than B.12 | Q1: period totals f105–f10c, storage f112, bare-currency prices f165/f166 tagged `D` again — the contract may never be looser than what it replaced; `entity_id` remains covered by `test_parity` | the reviewer's P3b (`total{period}` role → `EnergyRole.POWER`): `sensor …f105: device_class is None, the contract claims 'energy'` — 1 failed (before the fix: green) |
| **H2** category/default claims enforced nothing | contract now claims `entity_category`/`enabled_by_default` for the rows §3a names (a402, a403, hub keep-alive), `D` because they are new-side ship states K-22 does not guard; counters claim nothing ("mixed" names no per-id value) | dropping `diagnostic=True` on the comfort temperature: `entity_category is None, the contract claims 'diagnostic'` — 1 failed; shipping keep-alive enabled: `enabled_by_default is True, the contract claims False` — 1 failed |
| **M1** "no dynamic key" overstated | wording corrected (AST rule sees raises only; helpers are `Literal`-typed and `test_every_command_error_key_has_text` now demands every member of both key sets from the catalog) | renaming `command_timeout` in `strings/en/entry.json`: `assert 'component.loxone_miniserver.exceptions.command_timeout.message' in {…}` — 1 failed |
| **M2** `totalNeg` tagged `O` against §3a | Q4: §3a:350 tags it `[I]` — tag back to `I`, warn-only (K-22) | flipping the register: warning line `entity contract (inferred claim): sensor …f104: device_class is None…` while the test passes — warns, never rejects |
| **M3** named exceptions repurposed, regex open | Q2: the twelve phantom ids become removals in `not_continued.yaml` (card Goal 1: "those are removals, not exceptions"); Q3: `NAMED_EXCEPTIONS` frozen to the card's three, `sensor.reset_counter_state_class` restored to its §3a meaning, counters lose the wrong link | deleting the f153 removal: `'sensor 00000000-0000-0000-000000000000f153 is neither excused nor produced'` — 1 failed; a fourth named exception: `sensor.invented_fourth is not one of the card's named exceptions (…)`; a removal that is still produced: `sensor …a402 is not continued but is produced` |
| **M4** icon checker blind to class-body `_attr_icon` | `class_level_attr_stores` in `ast_helpers`, consulted by `check_icons` | `_attr_icon = "mdi:flash"` on `LoxoneHubSensor`: `assert not ['sensor.py: line 1003 sets _attr_icon (use icons.json)']` — 1 failed |
| **M5** translation meaning errors (cs/de/nl) | three commits, one per language; wrong words quoted from HA's own catalogs — frontend **20261028.8** shipped `static/translations/` (cs `Opravy`, nl `Jaloezieën`/`zonweringen`/`Rolluik`/`poorten`, de `Entitäten` 43× vs `Entities` 0×, nl `je` 90× vs `uw` 0×) and core **2023.1.0** (`alarm_control_panel/translations/cs.json`: `Zabezpečeno/Zabezpečování/Odbezpečování`; `cover/translations/nl.json` for the cover vocabulary); every flagged string fixed plus the obvious same-file slips | prose fix; gate is `build_strings --check --require-complete` green and the three commits' per-string assertions (counts in the commit bodies) |
| **M6** card deliverables | `docs/release-gate.md` §4: judgment lines for all 16 ungated done rules, the repair-issues re-verification against the final 14-issue set, the categories question settled locally (HA 2026.11 `integration_categories.json` lists both slugs; 50 core manifests pair subcategories) and the fallback unified to `hubs_protocols.building_automation` everywhere | — (docs); `tests/test_bootstrap.py` pins the manifest and the strings gate |
| **L1** two `# pragma: no cover` | both guards deleted (library substitutes unconditionally; the session contract answers or raises); `resolved_stream_url` takes `SecuredDetails | None` | without the None fold: `AttributeError: 'NoneType' object has no attribute 'stream_url'` — 1 failed; `camera.py` carries no pragma and its 45 tests pass |
| **L2** doc accuracy | wrong test paths, the stale `sensor_energy.yaml` pointer, "12 named exceptions" wording, the stale README pending table, the report rows above | — |
| **L3** `--require-complete` silently ignored | argparse rejects the combination; `orphan_languages` reports keys a language carries without an English counterpart | guard removed: `Failed: DID NOT RAISE <class 'SystemExit'>` — 1 failed; orphan reporting disabled: `assert 0 == 1` — 1 failed |
| **L4** CHANGELOG credited old behaviour | the finish/rollback re-checks and the camera stale-session drop now read as predating B.30, whose addition is the guard tests | — |

Open for the owner: **Q5** (a native-speaker pass over de/nl/cs — round 2
fixed every defect the review's spot-check found, but the full native read
was never commissioned) and the §4 judgement list unchanged otherwise.
