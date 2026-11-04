# Owner patches from WP-G.2 (a lock that is never rewritten, a pin that cannot be stale)

Two patches for protected files (`AGENTS.md` and `.pre-commit-config.yaml` —
owner-maintained lists in `scripts/guard/`). Everything else WP-G.2 delivered
is ordinary repo content on the branch: the per-package worktree layout
(prompts README §4.1, `docs/development.md` "Setup", all 39 integration RUN
cards), `scripts/check-aioloxone-ref.sh --path`, `scripts/check_uv_sources.py`
with its tests, the floor-runner ref checks, and the J-13 doc corrections.

```bash
git apply docs/provenance/owner-patches/G.2-agents-md.patch
git apply docs/provenance/owner-patches/G.2-prek-uv-sources.patch
git diff                      # read it
uv run --frozen prek run --all-files    # the new uv-sources hook fires on the owner's commit that stages pyproject.toml
```

Apply in any order relative to the other pending patches; both bases are
`main` at `b218f02`:

* **`G.2-agents-md.patch`** (`AGENTS.md` + generated
  `.github/copilot-instructions.md`) — **supersedes `F.5-agents-md.patch`**,
  which this branch deletes. It carries F.5's three changes verbatim
  (repository map, coverage gate split, honest CI sentence — verified by
  diffing the two patches' results) and adds what F.5 could not know: every
  uv line in the Commands block carries `--frozen` (finding J-3, measured on
  a fresh worktree: plain `uv sync` **and** plain `uv run <cmd>` both silently
  rewrite the protected `uv.lock` while the library dev-group drift is open;
  `uv sync --locked` fails outright). Known remainder: prose in rule 12 still
  names bare `uv run ...`; those sentences become true again when the phcc
  switch-over refreshes `uv.lock` (`F.3-uv-lock.patch`) — reword them in the
  next AGENTS.md round if you want the interim honest too.
* **`G.2-prek-uv-sources.patch`** (`.pre-commit-config.yaml`) — adds the
  `uv-sources` local hook (`files: ^pyproject\.toml$`) running
  `scripts/check_uv_sources.py`, which refuses a staged
  `[tool.uv.sources] aioloxone` path other than `../aioloxone` (finding J-4:
  the retired worktree recipe rewrote exactly that, guarded by nothing).
  Base: plain `main` — the G.3 prek patch (`G.3-gitleaks-history-floor.patch`,
  gitleaks section) and WP-G.4's are **not** applied to `main`, so no
  stacking was possible; the hunk sits in the `repo: local` list between
  `protected-files` and `agent-files` and was verified to apply both on
  plain `main` and after `F.2-secrets-history.patch` +
  `G.3-gitleaks-history-floor.patch` in the README-F.2/README-G.3 order.
  `uv run --no-sync` pins the interpreter like the other local hooks (a bare
  `python3` entry would run the host interpreter, which may be too old for
  `tomllib`).

## Owner steps beyond the patches

* **Retire `F.5-agents-md.patch`** — deleted on this branch; `README-F.5.md`
  says why (its guard-case half is untouched and still meaningful).
* **`G.12-wp-b1-venv-line.patch` is superseded** — it retargeted `WP-B.1`'s
  `L=` line to `~/github/wt/aioloxone-main/src`; WP-G.2 rewrote that whole
  floor block to `scripts/check-aioloxone-ref.sh --path ../aioloxone` +
  `L=../aioloxone/src`. Do not apply it; retire or delete at your leisure.
* **The persistent library links** (G-QUEUE owner step 3): `~/github/wt/aioloxone`
  (currently the shared checkout, on a WIP branch) and
  `~/github/wt/aioloxone-main` (196 commits behind) can be repaired or
  deleted — nothing in the documented flow uses them any more; the
  per-package layout replaced them.
* **For WP-B.3 reviewers:** the package's step 0 (`uv sync --frozen` +
  `scripts/check-aioloxone-ref.sh`) is green on the new layout from a fresh
  worktree of `main` with no rewrite of `pyproject.toml` or `uv.lock` —
  measured in the WP-G.2 worktree and recorded in `docs/rework/reports/WP-G.2.md`.
