# REVIEW-G.13 pass 2: re-review of `wp/G.13-align-b3-b16` at `6c93865`

Re-reviewed from a fresh detached worktree of `6c93865` (base `b921ae5`;
pass-1 review `851b70a` and re-run commits `410546a`, `dd03744`, `b730684`,
`77fb346`, `fcd7e1f`, `6c93865`). Library facts read with
`git -C ~/github/aioloxone show main:<path>` and a `git archive` extract of
library `main` placed next to the review worktree (shared library checkout
untouched, still on its own branch). `REVIEW-G.13.md` itself is unchanged
between `851b70a` and the tip; the six fix commits touch exactly the five
finding files plus the run report.

## Verdict

**MERGED.** Both PROBLEMs are carried correctly, all four non-blocking
findings are fixed, the report's honesty fix is accurate, and the full
pass-1 battery re-runs green here. Merged with `--no-ff` onto `main`
`1bcb5b4` as **`6ec1102`** (see *Merge* below).

## Pass-1 findings — fix verification

1. **[PROBLEM 1 — fixed]** `WP-B.13-binary-sensor.md:7` `Depends on` now
   reads "WP-B.5, WP-A.9, WP-A.10 (merged) · **WP-B.12 merged first** —
   queue order per `RUN-B.13` (nothing of B.12's output is consumed; the
   order is the queue's, not a data dependency)" — matches the merged
   `docs/rework/queue/RUN-B.13.md:3` ("depends on B.5, A.9, A.10; B.12
   merged first", read from `main`). `:182` now says "this package does not
   read B.12's outputs; it still merges after B.12 per the `RUN-B.13` queue
   order" — the "does not wait for" contradiction is gone and the
   no-consumption nuance is exactly the half the package prompt preserves.
2. **[PROBLEM 2 — fixed]** `WP-B.16-event.md:7` names the gate with the
   canonical `foundation.md` §11 wording: "**and the library gate CG-F12-8,
   applied to `contract.md` and implemented on library `main`** (`lastid`
   added to ordering guarantee 5 — not "WP-F.12 merged": `foundation.md`
   §11; until it lands, `services-and-events.md` §2's credential-shim rule
   applies)" — same shape as B.3:7, and §11's "a prompt's 'Depends on' line
   names the items, not the package" is satisfied. The body marker at
   `:105-108` is correct in both halves, re-verified at library `main`:
   `credential_state_uuids` is shipped (`structure/index.py:116`; interface
   `docs/provenance/interface/aioloxone/structure/index.pyi:18`), and
   ordering guarantee 5 of `docs/contract.md` still names only `lastcode`,
   `lasttag`, `events` — no `lastid`, so CG-F12-8 is genuinely **pending**,
   as marked.
3. **[fixed]** `WP-B.12-sensor-energy.md`: `supply_time_remaining` added to
   the "Code from earlier WPs" `aioloxone.controls.energy` list (`:125`)
   and named in the `supplyTimeRemaining` row (`:169`) with "on library
   `main`; do not re-implement the conversion". Shipped: library `main`
   `src/aioloxone/controls/energy.py:489` and
   `docs/provenance/interface/aioloxone/controls/energy.pyi:110`
   (`supply_time_remaining(supply_time: int | None) -> datetime | None`, in
   `__all__`; `docs/controls/energy.md:52` Unix seconds, `0` = unknown).
4. **[fixed]** `WP-B.11-sensor-core.md:184` cites "the library's WP-F.12
   **public-API row** … (interface regeneration, per `sensor.md` §1)" — the
   phantom §13 pointer is gone (`§13` no longer appears in the file) and
   merged `sensor.md` §1 really pins the interim behaviour to "the interface
   regeneration pending the library's WP-F.12 public-API row — the shipped
   interface file still exports the sentinel and `analog_value` still maps
   −1 to 'no reading'". The row now carries the `foundation.md` §6 positive
   rule "inherits the decoder and adds **no −1 rule of its own**" — §6 says
   verbatim "The integration inherits the decoder and adds no −1 rule of
   its own."
5. **[fixed]** `WP-B.3-entry-runtime-harness.md:182-183`: the
   `hub_device_info` field list ends "**no `suggested_area`** (areas arrive
   via the option in B.4/B.5)".
6. **[fixed]** `WP-G.13.md` Verification (`:71-77`) now states the truth —
   the `citations.py docs/rework/prompts --report-only` run is **vacuous**
   (the tool skips `docs/` except `docs/spec/`), the pass-1 probe claim is
   explicitly retracted, the grep battery is named as the substantive check,
   and the owner follow-up (same dead line in G.14's package prompt) is
   recorded. Real coverage reported honestly: `citations.py docs/spec
   --report-only` = 1 hit, `docs/spec/entities/storage-layout.md:17` —
   re-verified here: the `PyLoxone` title row is present at merge-base
   `b921ae5`, unchanged, and the branch touches zero `docs/spec/` files.

## Battery re-run (fresh worktree of `6c93865`)

- Scope `b921ae5...6c93865 --stat`: 27 files = the 14 prompts WP-B.3…B.16,
  the 11 `RUN-B.*` cards (hunks still only line-3 / Prerequisites / item-5
  lines — re-inspected), `WP-G.13.md`, `REVIEW-G.13.md`. Zero `docs/spec/`,
  zero code/tests, zero B.17+/C.* files. The six fix commits alone touch
  only the five finding files plus the run report.
- Package greps over the 14 prompts: invented `LC-B.*` **0**; bare issue
  `#NNN` **0** (the `F#<n>` live-check ids are the sanctioned spelling);
  hash-like literals: only `4d53676c-…` (`WP-B.11:73`), the frozen takeover
  unique id already present and accepted at pass-1 tip — not a git hash;
  `upstream` **0**; `R1 §` **0**; `MiniserverClient`/`fake_miniserver`/
  `sent_commands`/`drop_connection`/`feed(` **0**;
  `L=~/github/aioloxone/src` **0**; forbidden words (`fork`/`PyLoxone`/
  `JoDehli`) **0**; `NEW_SUFFIXES` only in B.5.
- `uv run --frozen prek run --all-files` in the review worktree (library
  resolved through the fresh `git archive` extract of library `main`):
  **16/16 hooks Passed**, `mypy --strict` and the fast pytest subset
  included.
- Trailers: `git log b921ae5..6c93865 --format=%B | grep -iE
  'co-authored-by|assisted-by|signed-off-by'` → **nothing**.
- Secrets grep over the diff: rule prose only ("token_store", "killtoken",
  "format tokens"); the only serial is the synthetic `504F94000001`.

## Merge

- Test-merge onto **current** `main` `1bcb5b4` (G.14 merged at `a2c34e0`,
  night-log commits after; `merge-base --is-ancestor a2c34e0 main` true):
  `git merge-tree --write-tree` **clean**.
- Semantic disjointness: `main`'s changes since `b921ae5` and the branch's
  file set have **zero overlap** — `main` edits `RUN-B.20…B.29` (G.14's
  lanes), the branch edits the B.3…B.16 prompts and `RUN-B.3…B.16` cards.
- Merged `--no-ff` in a detached scratch worktree of `1bcb5b4` as
  **`6ec1102`**; this file committed on top; `main` advanced by
  compare-and-swap (`update-ref refs/heads/main <tip> 1bcb5b4`) — landing
  tip recorded in the main-branch log below.

MERGED
