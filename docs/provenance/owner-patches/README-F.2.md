# Owner patches from WP-F.2 (CI that runs, a release zip HACS can install, gates that exist)

Eight patches for the protected files WP-F.2 was not allowed to edit
(`.github/workflows/`, `.pre-commit-config.yaml`, `.github/CODEOWNERS`,
`scripts/guard/`, `.gitleaks.toml` — the owner-maintained list of
`scripts/guard/guard_paths.sh`). Each is a `git diff` cut to apply on `main`
as it is today; each survives the commit hooks (`git apply --check` passes
after `trailing-whitespace` and `end-of-file-fixer` have run, verified).
Apply as with the patches above:

```bash
git apply docs/provenance/owner-patches/<name>.patch
git diff                      # read it
```

**Apply `F.2-ci-checkout.patch` first.** WP-F.3's HA-matrix patch is
generated on top of it, so the order checkout → (F.3) → the rest is the one
that never conflicts — when you also apply the F.3 patches, insert
`F.3-ci-matrix.patch` directly after `F.2-ci-checkout.patch` (see
`README-F.3.md` for the full sequence);
`F.2-gitleaks-allowlist.patch` goes before or with
`F.2-secrets-history.patch` because without it the history scan is red on
two documentation lines. All patches apply on clean `main` individually,
and the full documented order applies cleanly end to end (report
`docs/rework/reports/WP-F.2.md`).

## The patches

1. **`F.2-ci-checkout.patch`** (`.github/workflows/ci.yaml`, finding I-1) —
   the CI on `main` is red in eight of twelve jobs because the second
   `actions/checkout` (`path: ../aioloxone`) is outside the runner workspace
   and the library is private. In every job that runs `uv`, the integration
   now checks out into `ha-loxone-miniserver/`, `smarthomelabs/aioloxone`
   beside it into `aioloxone/` (uv's `../aioloxone` source resolves against
   the sibling), steps run with `working-directory: ha-loxone-miniserver`,
   `setup-uv` looks there, artefact paths gain the prefix, `AILOXONE_*`
   becomes `AIOLOXONE_*`, and a failed library checkout prints a `::error::`
   naming the missing secret instead of the bare checkout failure.
   **Owner step 1:** create a read-only credential for `smarthomelabs/aioloxone`
   (a fine-grained personal access token limited to that repository with
   *Contents: Read-only* is enough) and store it as the **repository secret
   `AIOLOXONE_READ_TOKEN`** on `smarthomelabs/ha-loxone-miniserver`. While
   the secret is unset the checkout falls back to `github.token`, which is
   all the job needs the day the library is public — then delete the secret.
   A read-only deploy key (`ssh-key`) works too; this patch picks the token
   so no SSH plumbing enters the workflow.
2. **`F.2-gitleaks-allowlist.patch`** (`.gitleaks.toml`) — the honest
   history scan is red on day one for a known reason: two documentation
   lines about the key bootstrap read like `key: <value>` to
   `generic-api-key` (matched strings `jdev/sys/getcertificate` and
   `RSA-PKCS1v1.5-encrypt` — an endpoint path and an algorithm name, commit
   `a82e92a`). The patch lets exactly those two secret strings through and
   nothing else; the planted-token proof runs with this patch applied.
3. **`F.2-secrets-history.patch`** (`ci.yaml` + `.pre-commit-config.yaml`,
   finding I-8) — `prek run gitleaks --all-files` scanned nothing (the hook
   entry is `--pre-commit --staged`). Adds a manual-stage hook
   `gitleaks-history` (`gitleaks git`, whole history, pinned v8.28.0 equal
   to the `rev` above it — bump together) and makes the `secrets` job run
   `prek run gitleaks-history --hook-stage manual --all-files` on its
   `fetch-depth: 0` checkout. The `--all-files` is not decoration: without
   it a clean checkout gives "no files to check" and the hook skips — the
   same vacuity the patch removes.
4. **`F.2-hacs-private.patch`** (`ci.yaml`, finding I-9) — the `hacs` job
   reads whether the repository is private and prints
   `::notice::HACS validation skipped: repository is private` instead of
   failing; once public it runs `hacs/action` exactly as before.
   **Owner step 2, before going public:** add repository topics — HACS
   validates them next (`home-assistant`, `hacs`, `loxone`,
   `homeassistant-integration` are the obvious set; Settings → About).
5. **`F.2-release-zip.patch`** (`.github/workflows/release.yml`, finding
   I-7) — replaces the inline zip builder, which nested the integration one
   directory too deep for HACS's `extractall` layout, with the call
   `python scripts/build_release_zip.py loxone_miniserver.zip
   --check-version "${GITHUB_REF#refs/tags/v}"`. The script itself is a
   normal file of this package (not protected): `scripts/build_release_zip.py`,
   tested by `tests/test_release_zip.py` (HACS-style extraction and loading
   the extracted copy as a custom integration on the real `hass` fixture).
6. **`F.2-codeowners.patch`** (new `.github/CODEOWNERS`) — `* @alxzndr`,
   matching `manifest.json` `codeowners`. Enforceable the day protection
   exists (`docs/decisions/F.2-branch-protection.md`), a declaration today.
7. **`F.2-dco.patch`** (new `.github/workflows/dco.yml`) — fails a pull
   request whose commits lack a `Signed-off-by:` naming the author (name or
   e-mail, case-insensitive; no third-party actions). Pushes to `main` are
   out of its scope by design, see the decision page. Agents never add the
   trailer (AGENTS.md rule 11).
8. **`F.2-guard-gates-comment.patch`** (`scripts/guard/_lib.sh`, finding
   I-10) — the comment claimed gates that did not exist; it now states what
   is in force (prek, CI), what binds once applied (this README's items 6–7)
   and why branch protection is absent (HTTP 403 on a private free-plan
   repository). Comment only.
   **Cross-repository note:** `scripts/guard/_lib.sh` is byte-identical in
   `aioloxone` (F-QUEUE, 2026-11-02: guard scripts stay identical). Apply
   the same edit there — the text names paths as they exist here, so the
   clean options are to carry this comment verbatim (one repository owns the
   docs, the other points) or to regenerate one copy from the other.

## What this leaves for the owner beyond the patches

* Secrets and topics as inline above (steps 1 and 2).
* Making the repositories public — not a patch, a decision; several HACS
  and protection gates are simply unavailable until then
  (`docs/decisions/F.2-branch-protection.md`).
* When bumping gitleaks: `rev` in `.pre-commit-config.yaml` and
  `additional_dependencies` of `gitleaks-history` move together.
