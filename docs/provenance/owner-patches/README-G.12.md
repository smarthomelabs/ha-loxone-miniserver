# Owner patches from WP-G.12 (queue, README, skills, owner patches)

Four patches for files an agent may not edit: the two integration-owned skills
(findings K-45, K-18, K-20, K-23, K-46, K-53, K-12), `LIVE-CHECKS.md` (K-36,
owner decision O8), and one line block in the **merged** `WP-B.1` prompt (K-57).
Everything else WP-G.12 was told to change — `docs/rework/queue/*`,
`docs/rework/prompts/README.md`, the C.8 prompt rename — is ordinary commits on
the `wp/G.12-queue-readme-skills` branch, not here.

## Apply

Apply with `git apply` in any order among the four (disjoint files), then
commit the way `docs/provenance/README.md` §"Patches for protected files"
describes (owner-only), and re-run `uv run prek run --all-files` — the
agent-files hooks re-check the skill tree.

**Prerequisites:** the LIVE-CHECKS patch quotes WP-G.10's `LC-I.G10-1` draft
and follows G.10's filing list — **apply it after G.10 merges** (G.10 merged
in `5f4dacc`), and keep G.10's final text if it differs from the quoted
draft. Its big hunk inserts the `## Filed from other packages' reports …`
section at the **same point** as G.11's `LC-I.G11-*` block: **apply it AFTER
any G.11 LIVE-CHECKS changes** — G.11 merged in `6581dd2`, and the hunk then
lands cleanly after the `LC-I.G11-*` section (offset-applied, verified); if
LIVE-CHECKS moves again, refresh that hunk's context before applying. Each
patch passes `git apply --check` on `main` (re-verified for the re-run at
`main` = `63d0d12`, 2026-11-03, and at `4927e31` when the patches were
regenerated; the three regenerated patches — takeover-migration,
ha-integration-dev, live-checks — carry the pass-2 fixes of
`REVIEW-G.12.md`).

## 1. `G.12-takeover-migration-skill.patch`

* **Options carry-over** (K-53): hard rule 3 and the confirm step now copy the
  carry-over options of `storage-layout.md` §2, not credentials only.
* **Legacy device wins** (K-12): the algorithm's collision branch no longer
  removes the legacy device; the fresh device's entities move onto the legacy
  one, the fresh device goes, the legacy record is then rewritten; the
  snapshot records full identifier sets.
* **Alias targets** (K-23): every legacy alias gets a defined target
  (`reload` → reload the entry; `sync_areas` → the area pass honouring
  `create_areas`; `refresh_token` → no-op + scanner finding per owner default
  O5), with `services-and-events.md` §1 (G.10's table) as the source of truth.
* **Five credential states** (K-20): the compat shim strips `lastcode`,
  `lasttag`, `events`, `lastid`, `nfcLearnResult` (SR-7.1), not three.
* **Serial-bearing ids** (K-46, re-run fix): the "Miniserver replaced"
  bullet now states `storage-layout.md` §4's merged decision verbatim-aligned
  — **replace the entry, never re-key an id**; the serial read at
  `takeover_confirm` becomes the new entry's unique id and the hub device
  identifier, every serial-bearing id on disk moves verbatim, and a mismatched
  embedded serial is a `takeover_review` finding, never a silent rewrite. The
  id list is **not** duplicated here — §4 owns it.

## 2. `G.12-ha-integration-dev-skill.patch`

* **Hub device per foundation §1.2** (K-18): no MAC or IP connection — the old
  "MAC `connections`" line contradicted the spec and the corrected Q2
  rationale.
* **Two-phase bootstrap** (K-3): the setup snippet shows `connect()` → hub
  device → forward platforms → `start_updates()` (gated on CG-F12-1; seed
  from `snapshot()` on attach until that gate is met).
* **Contract names** (K-6, K-45): `MiniserverSession` (no
  `aioloxone.Miniserver`/`MiniserverClient` exists), the callback receives one
  `StateValue`, error hierarchy per `errors.py` — `LoxoneTimeoutError` is a
  `LoxoneConnectionError`, `LoxoneLockedError` a `LoxoneCommandError` mapped
  to `ServiceValidationError` — with the except order fixed accordingly.
* **Library redaction instead of `TO_REDACT`** (K-20): the name list is
  SR-7.1's (five names), the helper is CG-F12-9 (`aioloxone.redaction`), and
  `client.diagnostics()` — which does not exist — is gone from the pattern.
* **One replace-or-abort rule** (K-46, re-run fix): plain reconfigure
  (host, port, TLS) aborts on `_abort_if_unique_id_mismatch()`; the takeover
  path **replaces the entry, never re-keys an id** — §4 owns the list and the
  decision and this skill adds no rule of its own.
* **`session.stats` citation** (re-run fix): the diagnostics pattern cites
  the real source — the `SessionStats` docstring in the library's
  `contract.py` (public session counters, safe for diagnostics) — not a
  contract quote, which does not exist.

## 3. `G.12-live-checks-integration-entries.patch`

Files the integration's unfiled live checks under the O8 prefix (K-36):
renames the already-filed `LC-B.1-1`/`LC-F.8-1…3` to `LC-I.B1-1`/`LC-I.F8-1…3`,
retires `LC-I.F7-1` into library `LC-F.10-4` (K-8), files `LC-I.F7-2/3` and
`LC-I.F9-1…6` from the F.7/F.9 report drafts, and files `LC-I.G10-1` (quoted
from WP-G.10's report — apply after G.10 merges). The intro's credential list
becomes the five SR-7.1 names. Spec citations are rewritten to `LC-I.*` by
G.10/G.11/G.13/G.14, not by this patch.

## 4. `G.12-wp-b1-venv-line.patch`

`WP-B.1`'s verification block runs a venv from the legacy checkout and the
legacy-named cache path (K-57, E-11 residual): replaced by the pinned library
worktree `L=` and the floor venv per `docs/development.md`, matching
`docs/rework/prompts/README.md` §4.6 as WP-G.12 rewrote it.

## Owner question raised (carried from the package prompt)

**O4** — does C.10 keep named people in its announcement texts? Default
stands: **no**, neutral wording, names live only in the private NOTICE
thread. The RUN-C.10 card now states this default; C.10's prompt body (whose
announcement drafts carry the names) is G.14's to align — flagged there in
this package's report.
