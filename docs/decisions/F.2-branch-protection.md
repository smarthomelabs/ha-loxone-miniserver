# F.2 — Branch protection does not exist while the repository is private (I-10)

Status: **owner's choice**, default applied (local-only gates until public).

## Finding

`scripts/guard/_lib.sh` named "branch protection, CODEOWNERS and the DCO
check" among the binding gates behind the agent guard scripts. WP-F.2 audited
all three (finding I-10 in `docs/rework/reports/REVIEW-2026-11-02-int-code.md`):
none existed. And while `smarthomelabs/ha-loxone-miniserver` is a private
repository on the free plan, GitHub does not let it exist either — verified
read-only with `gh api` on 2026-11-02, both endpoints answer:

    {"message":"Upgrade to GitHub Pro or make this repository public to
     enable this feature.","status":"403"}

(branch protection: `/repos/smarthomelabs/ha-loxone-miniserver/branches/main/protection`;
rulesets: `/repos/smarthomelabs/ha-loxone-miniserver/rulesets`.)

## Options for the owner

1. **Make the repository public** — branch protection and rulesets become
   available; CODEOWNERS and required reviews start biting; HACS validation
   and its topics check also become meaningful (WP-F.2's HACS patch says how
   to avoid the second red). This is also the HACS prerequisite of WP-F.5's
   docs and the queue's owner step 2.
2. **Upgrade the plan** — protection on the private repository, visibility
   unchanged.
3. **Accept local-only gates until then** (default, already true): the gates
   that exist today are `prek` (commit hooks incl. `--all-files` in CI), the
   CI workflows, and a human who reviews and merges each branch knowing no
   server-side check stopped anything. The guard comment patch of this
   package states exactly this, so no tool claims a gate that is not there.

## What WP-F.2 did

* `docs/provenance/owner-patches/F.2-codeowners.patch` — declares the owner
  (`* @alxzndr`, matching `manifest.json` `codeowners`) so the file is in
  place the day protection becomes possible.
* `docs/provenance/owner-patches/F.2-dco.patch` — a `pull_request` DCO
  workflow; it costs nothing now and enforces `Signed-off-by` as soon as
  pull requests flow. Pushes to `main` are out of its scope by design — with
  no protection, GitHub shows no way to gate them.
* `docs/provenance/owner-patches/F.2-guard-gates-comment.patch` — the guard
  comment now states what is in force today instead of listing gates that
  are not.

The DCO signature itself was already policy (AGENTS.md rule 11: the human
signs, agents never add the trailer); this finding was the gate being
claimed but absent, and this page is where its real state is recorded.
