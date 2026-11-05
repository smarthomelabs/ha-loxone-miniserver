# REVIEW-I.1 pass 4 — the filing repair, and the merge

Reviewed: `wp/I.1-ha-2026-11-alignment` at `f0ad76f`, merged into
`review/I.1-findings` as `c0561fd`. Four commits over `43639bc`
(`b6803f9` `1e48c41` `361dcef` `f0ad76f`), 6 paths, +225/−38, all prose.
Base `main@a103802`. Every count below is byte-level or scripted.

## Verdict

**MERGED.** Findings 1-7 and 11-14 — the whole blocking set — are closed. What
remains open are three nits that were never blocking (8, 9, 10): a live-check
template convention shared by all 30 entries, a `manifest.json` category the
specs still describe as pending while the manifest already carries it, and an
`AGENTS.md` calendar row that is a protected file. Neither the owner's ruling nor
its reason was weakened to satisfy the lint — §2 shows the reason got *more*
explicit, not less.

## 1. Finding 13 — the two numbers, measured here

`uv run --no-sync python ../aioloxone/scripts/provenance/citations.py … --report-only --all`
(`--report-only` exits 0 by design, so the counts are the result and the exit code
is not). Baseline measured in a throw-away worktree at `a103802`, not an archive.

| scan | `main` | round-3 tip `43639bc` | this tip `f0ad76f` |
|---|---|---|---|
| `docs/spec` | **1 hit in 1 file** (`storage-layout.md:17`, a legacy `.storage` key's spelling) | 23 (20 `file hit` + 3 `term hit`) | **1 hit in 1 file** — that same line |
| `custom_components tests docs/spec` | **56 hits in 24 files** | 78 in 27 files | **56 hits in 24 files** |

So the scanned surface is exactly back to the baseline, and the one surviving
`docs/spec` hit predates the branch. Byte-level checks of my own at this tip:

* `grep -rInE '[a-z_]+[.]py:[0-9]+' docs/spec` → **0** lines;
* the reference file names bare (`light.py`, `switch.py`, `dimmer.py`,
  `colorpickers.py`, `helpers.py`, `binary_sensor.py`, `climate.py`, `sensor.py`,
  `cover.py`) → **0** lines in `docs/spec`;
* project-name terms in `docs/spec` → only `storage-layout.md:17`
  (`PyLoxone`, twice) and `:489` (`smartmacherei`), **3 matches, identical at
  `main`** — both predate the branch, both are data a takeover must read;
* `[D —` citation tags under `docs/spec/`: `main` 7 → `43639bc` 22 → **`f0ad76f`
  22** — the filing repair removed no citation.

## 2. The judgement that matters: is the reason still stated?

Yes, and stated better. The pointer went, the argument stayed.

* `foundation.md` §1.2:107 heading `**owner decision I-D1** (**ruled by the owner
  2026-11-05**)`; the mechanism paragraph at `:109-115` keeps both HA quotes and
  its `[D — …child-devices/]` tag; the ruling paragraph at `:118-134` now reads
  "in both lineages of the legacy `loxone` domain a circuit's device *was* the
  controller's, so **the legacy `.storage` identifier under which a taken-over
  circuit entity's device is keyed is the controller's** and the circuit's own
  `uuidAction` keys only its entity (`storage-layout.md` §2 and §3)" — the claim
  is now made *in the spec*, in the spec's own vocabulary, instead of being
  delegated to a code pointer. It then says where the code lines live
  (`research/01` §4.2-§4.3 and §4.2.1, "whose conclusion is that entity-name
  oracle only a controller-named device can generate"), records the ruling in
  `WP-I.1.md` §12, and names the rule that moved them
  ("`docs/spec/` cites that project neither by name nor by file and line
  (`docs/provenance/README.md`)") — so a reader is not left wondering why the
  evidence is elsewhere. Child-device table row still scoped to a part that
  "**already has a device of its own in the legacy record** — **no Loxone part is
  in that case today**"; the riding row and "gets no device of its own" stay.
* `light.md` §1:40-62 keeps the whole chain: ruled 2026-11-05 → both lineages gave
  the circuit the controller's device → therefore a per-circuit device is a
  **device move** → "refused unless the owner explicitly asks for that device move
  *and* a live check confirms it" → `LC-I.I1-1` as the unobserved condition →
  the child path surviving only as a future move with ADR and tested migration.
* `storage-layout.md` §2:134 identifiers cell: "**No device of its own in the
  legacy domain**: the device its entity is keyed on is the **controller's**,
  whose identifier is the controller's `uuidAction` … only the entity unique id is
  the circuit's own", pointing at `research/01` §4.2-§4.3, §4.2.1. §4:425 is
  untouched by this round and keeps the create-and-re-home refusal plus "C.3
  therefore neither creates a per-part child device nor opens a `takeover_review`
  finding for the missing one".
* `README.md:161` I-D1 row: "**Ruled 2026-11-05: no.**" with the same identifier
  sentence, the audit-trail pointer, `LC-I.I1-1`, and the alternative spelled out
  as a deliberate device move.

Nothing here is hedged into "we think it might ride". The only thing lost is the
reader's ability to jump to a legacy source line from `docs/spec/` — which is what
the policy asks for.

## 3. The new research §4.2.1 — provenance framing and reachability

**Framing is accurate.** `research/01:3-6` fixes its own basis as
`alxzndr/PyLoxone master at 36ad1c2 (release 1.1.0)` with "File:line references
are to this commit." The new section says its numbers are *not* that commit: they
are the reviewer's reading of that checkout's working tree at manifest `1.1.1`,
that the WP-I.1 package never opened the checkout (WP-R §3) and does not re-verify
them, and to treat the numbers as a reading that may have moved and the
conclusion as the durable part. That carve-out is materially correct, and I
confirm the attribution: I read them, at a tree whose
`custom_components/loxone/manifest.json` says `"version": "1.1.1"`, HEAD `41fdd2a`
— a working tree, not `36ad1c2`. Without the carve-out the file's own blanket
sentence would have mis-covered the new lines.

**Reachability is right, and no clean-room rule bends.** `RUN-B.5.md:62-69` and
`RUN-C.3.md:65-72` list `docs/rework/research/*` as an allowed input, and
`WP-B.5-registry-and-entity.md:127-129` tells that runner exactly how to read what
it finds there: "Where a research copy cites another project's files, **read that
as provenance only: the spec owns the behaviour**." A spec pointer into research
therefore creates no obligation to open anything forbidden — the runner implements
the rule as stated in §2 above, and the legacy code stays behind prose history.

**Every checkable claim in §4.2.1 is true.** I re-opened the sources and checked
each one: `light.py:278` is the `"lightcontroller_id": light_controller.get("uuidAction")`
hand-off and `:283` passes `"device_info": new_light_controller._attr_device_info`;
`lights/switch.py:36-44`, `lights/dimmer.py:45-55`, `lights/colorpickers.py:161-164`
each call `device_info_for(config_entry, self._light_controller_id, controller_name, …)`;
the quoted comments are verbatim, including `lights/colorpickers.py:157`
"The device is the \*controller's\* device: name it after the …" and the CORE-26
note at `lights/switch.py:31-32`; `helpers.py:196-207` documents that argument as
the device identifier with the set built at `:225` (`"identifiers": {(DOMAIN, uuid)}`);
`lights/switch.py:25` is `self._attr_unique_id = self.uuidAction`, the circuit's own
uuid as *entity* id and nothing else. Upstream agrees at the cited ranges —
`lights/switch.py:35-44`, `lights/dimmer.py:42-51`, `lights/colorpickers.py:73-82`
at `JoDehli/PyLoxone master` all key `_attr_device_info` on `self._light_controller_id`.
`ce048d8` (2024-03-16) is indeed the first commit touching `lights/switch.py` and
already reads `identifiers={(DOMAIN, self._light_controller_id)}` at its line 31.
The oracle is real: the pinned `tests/snapshots/entity_names.json` contains
`light.kitchen_kitchen_light_controller_ceiling`, `…_counter`,
`light.bedroom_bedroom_light_controller_left`, and the standalone counter-examples
`light.bedroom_standalone_dimmer` and `light.bedroom_eib_dimmer`; `light.kitchen_ceiling`
is absent, exactly as the section argues.

## 4. Findings 1-14

| # | Subject | State |
|---|---|---|
| 1 | ten cited URLs 404 as written | **closed** — 27 distinct scheme-prefixed URLs in the 28 package paths, 26 × 200, the single non-200 being the report's own `<date>-<slug>.md` path **template**; 241 `[D —]` tags across the package paths, **0** of them carrying a hyphenated blog date |
| 2 | report §1 vouched for dead URLs | **closed** — §1 names the transcription error; §13 now also owns the lint it never ran |
| 3 | `I-D1` vs `light.md` two answers | **closed** — one answer everywhere; §1.2 sweeps unchanged this round |
| 4 | items 6/11 uncited rules | **closed** — those URLs still 200; citation tags unchanged at 22 |
| 5 | paraphrase quoted as page wording | **closed** — `foundation.md:60-62` unchanged, still page wording |
| 6 | core error string attributed to the wrong page | **closed** — unchanged; string confirmed in core in pass 3 |
| 7 | repairs claim overstated | **closed** — `services-and-events.md:204-211` unchanged |
| 7b | my pass-2 "exactly as today" point | **closed** — three shapes named at `foundation.md:184-193`, unchanged this round |
| 8 | new live checks omit two template labels | **open, non-blocking** — shared by all 30 entries; `LC-I.I1-1` at `LIVE-CHECKS.md:1250` still `Result: open` at `:1305`, `LC-I.I1-2` at `:1307`/`:1341`, neither marked passed |
| 9 | manifest already carries `hubs_protocols.building_automation` while the I-D2 row still tells B.30 to add `categories` | **open, non-blocking** — `manifest.json:4` unchanged; one-phrase fix in B.30/README for a later commit |
| 10 | `AGENTS.md` calendar row vs the post's 2027.10 | **open, non-blocking** — protected file, owner's edit; report §12 records it |
| 11 | false legacy-device premise | **closed** (pass 3), and its replacement is now filed where policy wants it |
| 12 | bare-apex Marketplace URL | **closed** — `WP-C.10:141` is `www.`, 200; the bare host at `:29` is link text whose href is the `www.` form |
| 13 | `file.py:NNN` pointers inside `docs/spec/` | **closed** — §1: 0 pointers, 0 bare reference names, `docs/spec` back to 1 hit and the scan back to 56 in 24, both equal to `main`; reason not weakened (§2) |
| 14 | I-D2 quote with no answering URL | **closed** — `README.md:162` now cites core's `homeassistant/generated/integration_categories.json` with its raw URL; I fetched it: **200**, and `hubs_protocols.description` is that sentence, identical up to the final full stop; the post stays cited for the two sentences that are on it |
| nit | decision-state vocabulary (`ruled` / `answered` / `RECORDED` vs the house word `confirmed`) | **open, non-blocking** — the runner declines it with a sound reason (it would cross four spec files, `I-QUEUE.md` and this report, one of them the orchestrator's) and offers it as a ten-line commit. I accept the reasoning; it is a real inconsistency, so order the commit rather than let it age |
| nit | report §12 heading collides with item 12 | **open, cosmetic** — note at `:799` explains it |

## 5. Gates, real numbers (`uv run --frozen`)

| command | result |
|---|---|
| `uv sync --frozen` | clean |
| `pytest tests/meta -q` | **30 passed** in 0.30s |
| `pytest -q` | **134 passed, 25 skipped, 2 warnings** in 4.97s |
| `pytest -q` at `main@a103802`, throw-away worktree | **134 passed, 25 skipped, 2 warnings** in 4.74s → **delta 0**; worktree removed and `git worktree prune` run |
| `prek run --all-files` | **18 hooks Passed, 0 Failed**, no `--bypass` |
| package forbidden-pattern grep (`docs/spec`, `docs/rework/prompts/WP-[BC].*.md`) | **6 lines in 4 files**, byte-for-byte the set from pass 3: `climate.md:285` and `WP-B.9:173-174` forbidding the removed `_attr_*` properties, `WP-B.4:107` quoting core's `return False` to forbid it, `WP-C.1:103-104` quoting the `last_states` removal notice. No new hit |
| trailer check `main..HEAD` (65 commits incl. my review commits; 4 new ones here) | **0** matches for `Co-authored-by`, `Assisted-by`, `Signed-off-by`, "generated with", model names |
| commit subjects | all 4 conform: `docs(rework): …`, `docs(spec): …`, `docs(research): …` |
| `git diff --name-only main...HEAD` | 31 paths (28 package + my 3 review reports); **0** under `custom_components/`, `tests/`, `.github/`, `pyproject.toml`, `uv.lock`, `docs/provenance/`, `AGENTS.md`, `CHANGELOG.md`, `manifest.json`, `quality_scale.yaml`, `hacs.json`, `docs/development.md`, `scripts/`; **0** owned by WP-I.2 |
| citation lint | §1 above — tip equals baseline on both scans |
| `scripts/check-aioloxone-ref.sh` | **FAIL**, unchanged environment drift (sibling `aioloxone` worktree `b3796a2`, library `main` `fd545dd`, this tree pinned to the ref `main` names). No override, no guard edit; not a branch defect |

## 6. Merge decision and what follows it

Merged `wp/I.1-ha-2026-11-alignment` at `f0ad76f` into `main` with `--no-ff` after
verifying `main` was clean, and this report is committed on `main` next to it.
Nothing pushed, no tag, no `--no-verify`, the runner's commits untouched,
`.wt-runbook/` untouched.

Three things this merge hands forward, none of them a blocker:

1. `LC-I.I1-1` stays open. The riding shape rests on the legacy audit trail and
   its entity-name oracle, not on observation; the run stays read-only and the
   fail path is written down. A taken-over circuit that carried its own area still
   has nowhere to keep it, and that gap is `LC-I.I1-1`'s fail branch.
2. The vocabulary sweep is a clean ten-line commit if the owner wants one word for
   a settled decision.
3. The citation lint still runs in no hook and CI keeps it `--report-only`, so a
   prose package can file a pointer into the reference tree again and see 18 green
   hooks. `docs/provenance/README.md:70` makes gating it the owner's step once the
   finding list empties; until then the report row is the only tripwire.
