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
| `tests/parity/` (`test_parity.py`, `test_entity_contract.py`, `checks.py`, `entity_contract.json` new, `pending/` removed, `declared_exceptions/sensor_energy.yaml` folded in) | `pending/` is gone: 143 frozen records = 131 reproduced + the 12 named exceptions only; the new 136-row attribute contract pins `device_class`, `state_class`, unit, icon and category per delivered entity — a unit or state-class drift is a red test here, before it is a statistics surprise in an owner's house (research 08 §2.1); `"source": "inferred"` rows warn, never reject, until `LC-I.F7-2` |
| `climate.py`, `services.py`, `entry.py`, `takeover/adopt.py`, `exceptions.py` | the checker's grammar is literal: 30 raise sites now spell `translation_key`/`translation_domain` at the site (the `_refuse` helpers and the key-taking `AuthFailedError`/`TakeoverConflictError` hid it), the two uncalled classes are gone, the rest stay bare markers; one `_LOGGER.debug` that would have made the raise a log-and-raise was dropped |
| `tests/takeover/test_repairs_guards.py` (5 tests new) | the fix flows refuse a world changed mid-dialog: fix data without a usable entry id (never guessed, never formatted into a storage key), and `confirm` re-checking phase, legacy entry and snapshot at submit; `takeover/repairs.py` 100 % |
| `tests/platforms/test_camera.py` (10 tests new), `camera.py` (comments only) | first-frame reader edges (silent EOF, junk before the frame, flood past the cap with the frame only after it, half body, bounded wait), the 401 `alertImage` surfaced once, the relative alert with no host, re-add re-read with one read in flight, replies/refusals from a session replaced mid-flight dropped, whole URL streams without parts; two `# pragma: no cover` lines name the library facts that make two branches unreachable (`session.py` raises on a no-object reply; the library always substitutes both placeholders) |
| `config_flow.py` | `async_get_options_flow` annotates `LoxoneConfigEntry` — the last entry-taking function the entry-point check flagged |
| `quality_scale.yaml`, `tests/quality_scale/ownership.json` | eight rules → done (`test-coverage`, `entity-category`, `entity-device-class`, `entity-disabled-by-default`, `entity-translations`, `exception-translations`, `icon-translations`, `strict-typing`), the three without gated checks carrying real evidence node ids |
| `manifest.json` | `categories`: `hubs_protocols.building_automation`, `hubs_protocols.smart_home_hubs` (owner decision I-D2) |
| `docs/release-gate.md` (new), `CHANGELOG.md` | the gate as an executable checklist with per-row "who judges", the recorded verdicts, and the non-vacuity table |

Commits (`git log --oneline main..HEAD`; no merges, no pushes):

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

```
$ uv run --frozen pytest -q
472 snapshots passed.
1992 passed, 4 skipped, 7 warnings in 321.42s (0:05:21)

$ uv run --frozen python scripts/check_coverage.py
100 % file diagnostics.py: enforced
Coverage gate passed for 62 modules.

$ PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q   # floor 2026.11.0
472 snapshots passed.
1992 passed, 4 skipped, 8 warnings in 322.33s (0:05:22)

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

- **hassfest / categories (I-D2):** the two slugs are the spec's choice but no
  local tool validates slug existence (hassfest needs Docker). If CI's
  hassfest rejects one, the recorded fallback is the single `hubs_protocols`
  slug — decision noted in `docs/release-gate.md` §4.
- **Native-speaker review wanted:** German, Dutch, Czech. The machine proves
  key completeness, not wording.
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
