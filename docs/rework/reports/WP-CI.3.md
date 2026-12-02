# WP-CI.3 — the `issues` translations satisfy hassfest (report)

Date 2026-12-01, branch `wp/CI.3-issues-schema` from main `c5711c1`,
library worktree `../aioloxone` at `e4ecd1f` (== `~/github/aioloxone@main`
== tag `v0.1.0`).

Baseline (`docker run --rm --platform linux/amd64 -v "$PWD:/github/workspace"
ghcr.io/home-assistant/hassfest`, re-captured at the end against a clean
`git archive` of the branch start, byte-identical strings):

```
Integrations: 1
Invalid integrations: 1

Integration loxone_miniserver - /github/workspace/custom_components/loxone_miniserver:
* [ERROR] [TRANSLATIONS] Invalid strings.json: not a valid option at 'issues.takeover_review.advice'. Got {...}
not a valid option at 'issues.takeover_review.group_area'. Got '{group} (area: {area})'
not a valid option at 'issues.takeover_review.kind'. Got {...}
not a valid option at 'issues.takeover_review.more'. Got 'and {count} more'
not a valid option at 'issues.takeover_review.services'. Got {...}
two or more values in the same group of exclusion 'fixable' at 'issues.takeover_finish.<fixable>'. Got None
two or more values in the same group of exclusion 'fixable' at 'issues.takeover_review.<fixable>'. Got None
two or more values in the same group of exclusion 'fixable' at 'issues.takeover_rollback.<fixable>'. Got None
two or more values in the same group of exclusion 'fixable' at 'issues.weak_password.<fixable>'. Got None
* [ERROR] [TRANSLATIONS] Invalid translations/en.json: <the same nine errors>
```

After this work package the same command reports `Integrations: 1 /
Invalid integrations: 0`.

Commits: `0240e11` fix (item 1: report texts to `common`), `0073054` fix
(item 2: description/fix_flow split + the adopt fixable contract +
CHANGELOG), `47f6f30` fix (item 5: subentry reconfigure texts),
`b8b1b34` docs (this report); review round 1: `91815ab` fix (M1),
`31275dd` fix (M2), `22e261f` docs (L1, L2) and the docs commit carrying
the round-1 section below; review round 2: `e2a063e` fix (item 1),
`d8a88ac` fix (item 2), `a8653ce` fix (items 3 and 4) and the docs commit
carrying the round-2 section below.

## What Home Assistant actually does (verified, not from memory)

`script.hassfest` is **not importable** from the installed wheel
(`ModuleNotFoundError: No module named 'script'`), so the schema was read
out of the hassfest image itself
(`docker run --rm --platform linux/amd64 --entrypoint cat
ghcr.io/home-assistant/hassfest /usr/src/homeassistant/script/hassfest/translations.py`):

1. one issue entry is `has_at_least_one_key("description", "fix_flow")`
   plus `Required title`, `Optional short_title`, with
   `vol.Exclusive("description", "fix_flow", group="fixable")` both ways —
   an issue with both keys is the `two or more values in the same group of
   exclusion 'fixable'` error — and every other key is rejected.
2. the top-level categories are a fixed list; `common` is
   `{cv.slug: text}` (line 680 of that file). `exceptions` requires a
   `{message}` shape per slug and `selector` carries selector labels, so
   `common` is the only allowed flat text category for runtime texts.
   Core itself reads it at runtime — `media_source/models.py:108-112`
   (`async_get_cached_translations(hass, lang, "common", "media_source")`);
   81 core integrations ship a `common` section.

The frontend (fetched 2026-12-01 from `home-assistant/frontend` dev):

* `src/panels/config/repairs/ha-config-repairs.ts:136` — a fixable issue
  opens the fix-flow dialog directly; the list row shows the `title`.
* `src/dialogs/.../dialog-repairs-issue.ts:100-114` — the top-level
  `description` is rendered **only** by the non-fixable dialog. For a
  fixable issue the dialog body is `fix_flow.step.<id>.description`
  (plus `fix_flow.abort.<reason>`), formatted with the issue's
  `translation_placeholders`. The four issues whose exclusions hassfest
  flagged are all fixable (their creators set `is_fixable=True` and the
  fix flows are registered), so their top-level `description` was dead
  text no owner could reach.
* `src/panels/config/entities/subentry/ha-config-sub-entry-row.ts`
  localizes `component.<domain>.config_subentries.<type>.initiate_flow.reconfigure`
  with a plain "Configure" fallback; core offers the menu entry when the
  handler has `async_step_reconfigure`
  (`homeassistant/config_entries.py:684`), which
  `custom_components/loxone_miniserver/subentry_flow.py:136` implements.
  21 core integrations ship that text ("Reconfigure <entry type>").

## Item 1 — the review's report texts move to `common` (commit `0240e11`)

The 29 report pieces per language (`kind`, `advice`, `services`, `more`,
`group_area` of `issues.takeover_review`) moved to top-level `common` as
flat slugs `takeover_review_<part>` (dotted report keys flatten:
`kind.service` → `takeover_review_kind_service`). No text was rewritten.

* Fail-before: `uv run --frozen pytest -q -p no:cacheprovider
  tests/test_issues_schema.py` on the branch start — **10 failed**
  (5 files × 2 rules; rule 1 named `{takeover_review: advice, group_area,
  kind, more, services}` in every file). After the move rule 1 is green
  for all five files.
* Leaf-identity proof: the move was done as a transform and checked by
  comparing every leaf value of the tree before and after, with the moved
  paths renamed — `identical after move: True | leaves: 48` for en, de,
  nl and cs. A second compare proved each fragment equals
  `git show HEAD:<fragment>` minus the moved paths, re-added under
  `common`: `en OK de OK nl OK cs OK`.
* Reader: `takeover/scanner.py` `_async_issue_translations` became
  `_async_report_texts` (category `common`, same domain-bounded caching),
  `_t` reads `component.loxone_miniserver.common.takeover_review_<slug>`;
  the two hand-built catalogs in `tests/takeover/test_scanner.py` were
  re-pointed to the same keys (the body test
  `test_the_review_lists_the_findings_as_markdown_and_rebuilds_on_reload`
  was NOT touched and still passes against the real translations).
* Byte-identity of what the owner sees: new
  `test_the_review_renders_the_same_bytes_before_and_after_the_texts_move`
  renders exactly the fixable surface (list `title` + fix-flow step
  `description`, formatted with the live issue's placeholders) in en and
  de on a booted takeover house with a legacy automation reloaded, and
  compares sha256. The digests were **captured on a clean HEAD checkout**
  (`git archive` into a scratch tree, working-copy test file dropped in)
  and re-run in the moved tree — identical:
  `en 0c5a9fda4c5a9f2bc5823a050e489d99a80509b88063c070c4793f125bf20e9f`,
  `de 1b03978b320b26a524f356c8c4727f2d92e95dcfc0be0a831f548d21fe76e85c`.
  Non-vacuity: one character appended to the de `kind_service` leaf →
  `1 failed, 1 passed` (de), reverted, `2 passed`.

## Item 2 — one of description/fix_flow, never both (commit `0073054`)

`takeover_finish`, `takeover_review`, `takeover_rollback` and
`weak_password` lost their top-level `description` in all four languages
(frontend evidence above: that text is unreachable for a fixable issue).
The removed paragraphs are preserved verbatim in git history (the
deleted lines of the fix commit above); every
deleted file was re-compared against `git show HEAD:` and matches it
exactly except the deleted key (`cmp` of canonicalized JSON: all eight
`issues.json`/`c4_finish.json` fragments OK).

The one sentence no live text carried was the rollback card's restart
recovery (WP-C.4b finding M1: the fix-flow abort never reaches an owner
whose rollback died in a restart). It moved **verbatim** into the
rollback fix flow's `confirm` step `description` — the body the owner
reads before choosing Submit — in all four languages.
`test_the_rollback_card_itself_carries_the_restart_recovery` was
re-anchored to that location and now pins one exact fragment per
language. Fail-before (HEAD snapshot, new test):
`AssertionError: assert 'enable this entry again, never the old one' in
'This moves {entity_count} …'`; in the fixed tree: passed.

`takeover/adopt.py` had two creators still standing outside the contract
their own fix flows assume: the review placeholder
(`_replace_review_issue`) and the adoption's finish card were created
`is_fixable=False` and without `data`, while the issues' strings have no
top-level `description` (the owner would see a title and nothing) and
both fix flows read the entry from `data`. Both now create
`is_fixable=True` with `data={ISSUE_DATA_ENTRY_ID: entry.entry_id}`,
matching the owners (`scanner._async_apply_review`, `takeover/issues.py`).
Two new tests pin that (`test_the_adopted_review_placeholder_is_fixable_with_the_entry_in_data`,
`test_the_adoption_finish_card_is_fixable_with_the_entry_in_data` — the
second silences only C.4's end-of-setup refresh to observe the adoption's
own card). Fail-before against HEAD code: both `assert issue.is_fixable`
→ `AssertionError: assert False`.

`test_the_review_text_says_refusals_are_not_retried` (finding 4, WP-C.3
review r2) read its positive sentence out of the now-deleted dead
description; that sentence ("…these are not retried automatically…")
existed **only** there, and no step text may be rewritten in this work
package. The test became
`test_the_review_never_promises_a_retry_of_refusals`: the forbidden
promise (`keep that entry until this list is empty`) may not appear in
any shipped review text, and the dead `description` key is asserted
gone. The contract it guards — the review promises nothing that never
runs — is unchanged and now covers every text that ships.

* Fail-before: `tests/test_issues_schema.py` rule 2 on the branch start —
  `issues with both description and fix_flow: ['takeover_finish',
  'takeover_review', 'takeover_rollback', 'weak_password']` in each of
  the five generated files; green after.
* The full suite caught one more reader: `test_rollback.py:1097` (handled
  above). No other code or test read the removed keys.

## Item 5 — the subentry reconfigure menu entry is named (commit `47f6f30`)

`config_subentries.value_link.initiate_flow.reconfigure` added in all
four languages, worded after core's own translations of that key
(`de "… neu konfigurieren"`, `nl "… opnieuw configureren"`,
`cs "Přenastavit …"`, read from the installed core translations):
`Reconfigure value link` / `Werteverknüpfung neu konfigurieren` /
`Waardekoppeling opnieuw configureren` / `Přenastavit propojení hodnot`.
The existing test that asks HA's translation helper to resolve the
subentry texts now resolves this key too. Fail-before (HEAD snapshot,
new test): `KeyError:
'component.loxone_miniserver.config_subentries.value_link.initiate_flow.reconfigure'`.

## Verification (each the last line of the command)

| check | result |
|---|---|
| `uv run --frozen pytest` (full, pinned venv) | `2112 passed, 4 skipped, 7 warnings in 386.86s`, `472 snapshots passed` |
| floor row `scripts/check-aioloxone-ref.sh --path ../aioloxone` | `OK: aioloxone resolves to …e4ecd1f02160f0cd9a4196d3648641304d01b289 == …@main` |
| floor row `PYTHONPATH=../aioloxone/src:. pytest-ha202611 -q` | `2112 passed, 4 skipped, 8 warnings in 385.78s`, `472 snapshots passed` |
| `uv run --frozen mypy` | `Success: no issues found in 193 source files` |
| `uv run --frozen prek run --all-files` | all hooks Passed |
| `uv run --frozen python scripts/build_strings.py --check --require-complete` | `generated translations and icons are up to date` |
| `gen_entity_names.py --check` / `gen_supported.py --check` / `gen_compat.py --check` | `up to date` / `up to date` / `current` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 62 modules.` |
| hassfest rerun | `Integrations: 1`, `Invalid integrations: 0` |

## Owner questions (raised here; answered by review round 1 below)

1. **The review's fix-flow body shows only `{findings}`.** The fixable
   review's step description contains `{findings}` alone; the other four
   placeholders it carries (`dropped_options`, `dropped_groups`,
   `not_continued`, `not_moved`) fed the deleted top-level description
   and now reach no visible text — until now they never did either (the
   description was unreachable), but they are computed and stored, so the
   owner still cannot read those lists in the UI. Pre-existing WP-C.5
   gap; the fix (extending the step description to list them) is a text
   change out of scope for this work package.
   *Resolved: the owner approved showing the lists; review round 1 M2
   moved them into the step body.*

2. **`adopt.py`'s finish card is transient by design.** The C.4
   end-of-setup refresh (`takeover/issues.py:async_refresh_takeover_issues`)
   deletes the adoption's finish card whenever the review still stands
   (owner decision Q2), which is correct; the new finish-card test
   silences exactly that refresh to pin the creator's contract. Reported
   so the interaction is on record, not because it is broken. Review
   round 1 removed the transient creator entirely (M1): the adoption
   creates no finish card any more.

## Review round 1 (Opus: "merge after fixes")

Round-1 commits: `91815ab` fix (M1), `31275dd` fix (M2), `22e261f` docs
(L1 + L2). Each claim below was proven by hand on a clean `git archive`
of the pre-round branch head (`/tmp` tree, working test file copied in,
the branch's own venv), then re-run green in the branch.

### M1 — the finish waits for the review (`91815ab`)

Verified the premise first: `async_adopt_if_needed` writes the review
(`_create_review_issue`, adopt.py) **always** before its old
`takeover_finish` creator, and C.4's refresh
(`takeover/issues.py:async_refresh_takeover_issues`) creates the card
itself only when `not review_open` - so the adoption's own creator was
the only way a finish card could stand next to an open review, exactly
in the `LoxoneError` window between phase `done` (entry.py) and the
refresh (entry.py).

* (a) the adoption creates no `takeover_finish` at all now (its `ISSUE_KEY_FINISH`
  creator and key are gone; C.4's refresh owns the card).
* (b) `TakeoverFinishFlow.async_step_init` and `async_step_confirm` abort
  with a **new** reason `review_open` while `stale.takeover_review_open`
  holds, with `fix_flow.abort.review_open` in `strings/<lang>/c4_finish.json`
  ×4 (en, de, nl, cs) and regenerated shipped files.
* (c) `test_the_adoption_finish_card_is_fixable_with_the_entry_in_data`
  replaced by three real-hass tests:
  `test_the_adoption_leaves_the_finish_card_to_the_c4_refresh` (crash
  window simulated by silencing only the refresh: review stands, no card),
  `test_the_finish_flow_waits_for_the_review_and_works_after_it_closes`
  (card + open review → `abort review_open`, legacy untouched; after the
  review's own Submit closed it, the same dialog shows `confirm` and its
  submit removes the legacy entry), and
  `test_the_finish_confirm_refuses_when_the_review_reopened_under_it`
  (review recreated under an open dialog - what C.5's scan does - submit
  aborts, phase stays `done`).
  Fail-before against the pre-round head: **3 failed** - the two flow
  tests with `AssertionError: assert 'form' == 'abort'` (HEAD showed the
  confirm form over the unread review) and the adopt test with
  `assert ('loxone_miniserver', 'takeover_finish_01M8V11RJ…') not in {…}`
  (HEAD's adoption left the card).

### M2 — the fix-flow body shows the lists (`31275dd`)

The four list lines, the "not retried automatically" clause, the
legacy-compatibility warning period and "Nothing outside these lists was
removed." moved **verbatim** from the deleted description (taken from
`git show c5711c1:strings/<lang>/takeover.json`) into
`fix_flow.step.takeover_review.description` ×4 languages - but **not everything**: M2 left the old opening paragraph
("This entry took over your previous Loxone configuration; every moved
entity kept its entity id, and its history continues unless it is listed
below…") out of the body too, and the one sentence M2 did drop, the
closing "Choose Submit…" promise, is carried by the step's first
paragraph only as a **paraphrase**, not word for word (the extraction
script only asserted the dropped sentence contains the Submit verb).
Review round 2 item 1 moved the opening paragraph verbatim into the body
as well, before the lists, where the old description had it; the
paraphrased Submit sentence stays the single deliberate exception.
Placeholder coverage checked: the step body uses
exactly `findings`, `dropped_options`, `dropped_groups`,
`not_continued`, `not_moved`, and **both** creators
(`adopt._create_review_issue` and `scanner._async_apply_review`) fill
all five; the fix flow shows the form with `issue.translation_placeholders`.

Real-hass test `test_the_review_body_lists_every_list_and_says_what_is_removed_when`:
boots the takeover house with the legacy automation, renders the step
body through `async_get_translations` in **en and de** formatted with the
live issue's placeholders, and asserts every list line, every filled
value, both promises, and `"{" not in body` (no raw placeholder).
Fail-before on the pre-round tree: `AssertionError: assert '- Options
the takeover did not carry over (they are replaced or retired): ' in
'Fix the items … {findings}'`.

The digest-pinned render test was re-captured on purpose (the body
changed): first for M2 (en `96f0eee8…`, de `6009e1bc…`), then for the
round-2 opening move (en `0df2eb1e…`, de `999923e8…`); its comment says
why. The extended test asserts the opening paragraph appears in en and
de, before the list lines.

### L1 + L2 — truth and the retry sentence (`22e261f`)

The CHANGELOG entry no longer claims "nothing an owner can see changed"
or that only one sentence had no live carrier; it names the lists and
promises the review step now shows and the fact that finishing waits for
the review. L2 restored the positive half of the refusals contract:
`test_the_review_never_promises_a_retry_of_refusals` now also asserts
`"these are not retried automatically"` in the shipped step description.
Fail-before on the pre-round tree: `AssertionError: assert 'these are
not retried automatically' in 'Fix the items … {findings}'`.

### Review round 1 verification (each the last line)

| check | result |
|---|---|
| `uv run --frozen pytest` | `2115 passed, 4 skipped, 7 warnings in 383.79s`, `472 snapshots passed` |
| floor row `pytest-ha202611 -q` (+ `PYTHONPATH=../aioloxone/src:.`) | `2115 passed, 4 skipped, 8 warnings in 387.05s`, `472 snapshots passed` |
| `prek run --all-files` | all hooks Passed |
| `uv run --frozen mypy` | `Success: no issues found in 193 source files` |
| generators (`build_strings --check --require-complete`, `gen_entity_names/gen_supported/gen_compat --check`) | all up to date |
| `python scripts/check_coverage.py` | `Coverage gate passed for 62 modules.` |
| `DOCKER_HOST=unix://$HOME/.rd/docker.sock docker run --rm --platform linux/amd64 -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest` | `Integrations: 1`, `Invalid integrations: 0` |

## Review round 2 (Opus: "merge after small fixes")

Four items: one text that had not finished moving, one behaviour with a
missing step, two nits. Round-2 commits: `e2a063e` fix (item 1), `d8a88ac`
fix (item 2), `a8653ce` fix (items 3 and 4). Fail-befores again by hand on
a clean `git archive` of the pre-item head (`/tmp` tree, working test file
copied in, the branch's own venv), then green in the branch.

### Item 1 — the opening paragraph follows too (`e2a063e`)

M2 moved the lists but left the deleted description's **opening**
paragraph - "This entry took over your previous Loxone configuration;
every moved entity kept its entity id, and its history continues unless
it is listed below…" - in no shipped text, in any language. It now sits
verbatim (taken again from `git show c5711c1:strings/<lang>/takeover.json`)
at the top of `fix_flow.step.takeover_review.description` ×4 (en, de, nl,
cs), before the findings and lists, where the old description had it. The
render test gained two per-language anchors - that sentence, formatted as
shipped, appears in the body **and** before the first list line
(`body.index(opening) < body.index(list_lines[0])`). Fail-before on the
pre-round-2 tree: `AssertionError: assert 'This entry took over your
previous Loxone configuration; every moved entity kept its entity id,' in
'Fix the items … {findings}'`. The digests re-captured for the new body
(en `0df2eb1e…`, de `999923e8…`), reason in their comment. CHANGELOG and
the M2 paragraph above now tell the truth about what moved and what did
not: the dropped closing "Choose Submit" sentence is carried only as a
**paraphrase** by the step's own first paragraph.

### Item 2 — the scan's own close offers the finish (`d8a88ac`)

Closing the review lifts owner decision Q2, but only the fix flow's
Submit ran C.4's refresh afterwards. `async_schedule_review`'s task now
runs the apply through `_async_apply_review_and_offer_finish`: when no
item is open and the issue is gone afterwards - the same check
`TakeoverReviewFlow._review` uses, with the same local import for the
scanner↔issues ring - it calls `async_refresh_takeover_issues` there, so
a review the reload-triggered rebuild closes on its own (last finding
fixed in its file, notices accepted earlier) offers `takeover_finish`
without an entry reload.

Real-hass test `test_the_finish_card_appears_when_the_scan_closes_the_review_itself`
walks the whole journey: accept the notices (Submit offers the card), a
stale automation reopens the review and an entry reload's refresh stands
the card down again (Q2 holds), then fixing the automation in its file
and reloading closes the review **and** offers the card with no reload
in between. Fail-before on the pre-item head: the final assertion fails,
`tests/takeover/test_scanner.py:1616: AssertionError` - review closed,
`('loxone_miniserver', 'takeover_finish_01M8V4HRZZ…')` not in the
registry, which held only core's `integration_not_found.loxone`.

### Items 3 + 4 — the nits (`a8653ce`)

The Czech `takeover_finish` `review_open` abort ended "…dokončení teď by
odstranilo starou položku **podle nepřečteného hlášení**" - an item is
never removed "according to" a report and the case grammar does not carry
that reading either. It now ends "…dokončení teď by starou položku
odstranilo, přestože hlášení zůstává nepřečtené." (finishing would remove
the old entry even though the report stays unread); `strings/cs/c4_finish.json`
is the source, translations rebuilt. No test or doc quoted the old
phrase (`grep` over `strings/`, `custom_components/`, `tests/`,
`docs/integration.md`: the only hits were the source and the generated
file). The render test kept its stale name from the day it compared the
surface across the text move; since the digests were re-captured it pins
the digest of the **current** surface, so it is renamed
`test_the_review_surface_renders_the_pinned_digest_in_english_and_german`
and its docstring says so.

### Review round 2 verification (each the last line)

| check | result |
|---|---|
| `uv run --frozen pytest` | `2116 passed, 4 skipped, 7 warnings in 389.46s (0:06:29)`, `472 snapshots passed` |
| floor row `scripts/check-aioloxone-ref.sh --path ../aioloxone` | `OK: aioloxone resolves to …e4ecd1f02160f0cd9a4196d3648641304d01b289 == …@main` |
| floor row `PYTHONPATH=../aioloxone/src:. pytest-ha202611 -q` | `2116 passed, 4 skipped, 8 warnings in 384.38s (0:06:24)`, `472 snapshots passed` |
| `prek run --all-files` | all hooks Passed |
| `uv run --frozen mypy` | `Success: no issues found in 193 source files` |
| generators (`build_strings --check --require-complete`, `gen_entity_names/gen_supported/gen_compat --check`) | all up to date |
| `python scripts/check_coverage.py` | `Coverage gate passed for 62 modules.` |
| `DOCKER_HOST=unix://$HOME/.rd/docker.sock docker run --rm --platform linux/amd64 -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest` | `Integrations: 1`, `Invalid integrations: 0` |
