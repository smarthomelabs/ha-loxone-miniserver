# Night log — ha-loxone-miniserver WP-G queue, 2026-11-03

Orchestrator for the second-review packages WP-G.1…G.4, G.10…G.14
(`docs/rework/queue/G-QUEUE.md`), two Opus reviews of integration `main` at
`e9f551c` (J-findings code, K-findings spec). No R.3 lanes, no A/B/C packages.
Nothing pushed, tagged or PR'd; guards never worked around; no live Miniserver
or Home Assistant contact; owner patches merged as files only, never applied.
Base of the queue: `894fd6c`. Times from `git log`.

| Time | Package | Result | Artifact | Wave |
|---|---|---|---|---|
| ~21:0x | G.1,G.3,G.10,G.11,G.12 | wave 1 dispatched: 5 fresh runners, own worktrees (temp-dir fallback where the sandbox denies `~/github/wt` cwd), branch off `main` at `894fd6c`; G.2/G.4 (wave 3) and G.13/G.14 (wave 2) wait on dependencies; library WP-G.5 checked: does not exist as a branch on aioloxone yet — G.4's dependency noted | — | 1 |
| 21:48 | G.3 | reported green: `9c4b199` on `wp/G.3-ci-beta-and-history-floor` (5 commits); beta row `>=floor b0` dry-run proven (J-7), `scripts/gitleaks_history.sh` + 6 tests with GIT_*-scrubbed scratch repos, non-vacuity shown; 2 owner patches, 11-patch apply order documented | branch for review | 1 |
| 21:56 | G.10 | reported green: `6f8cebe` on `wp/G.10-spec-foundation-closure` (5 commits); closed id registry final (+`/confirm`,`-scene`,`-server_state`,`-client_state`, −lock-diagnostic), §3a parity oracle corrected, foundation §11 CG-F12 gate table, services aliases; LIVE-CHECKS.md untouched — LC-I renames/filings drafted for owner; `F.10` grep hits = the 4 verbatim `LC-F.10-4` citations (disclosed) | branch for review | 1 |
| 22:06 | G.1 | reported green: `6ee2039` on `wp/G.1-b3-harness-wiring` (4 commits); fake Miniserver under real `hass` via `pytest_plugins` + scoped `socket_enabled` splice (6 non-vacuity proofs); J-6 unload check resolves wrapper/re-export like setup; 111/25 on 2026.10.4, 112/24 on 2026.11.0b0; owner note for G.2: bare `uv run` re-locks `uv.lock` (always `--frozen`) | branch for review | 1 |
| 22:22 | G.3 | review green, MERGED `d5ddbbf` (+ review `683b13f`): rule-12 green on the branch tree, 11-patch order verified end-to-end in a scratch clone (G.3 patches refuse out of order), non-vacuity re-run, actionlint clean, b0 runner 106/24; nothing applied to the repo | `REVIEW-G.3.md` | 1 |
| 22:40 | G.10 | review green, MERGED `5f4dacc` (+ review `4d9b0a6`): 10 library spot-check groups confirmed at `df26724`; citation lint 5/3 vs baseline 7/3 (subset, no new); `LC-F.10-4` grep hits adjudicated ACCEPTED (library id cited verbatim); owner decisions O1/O2/O5/O7/O8 taken at defaults; non-blocking: foundation §6 present-tense wording pending library WP-F.12 marker removal | `REVIEW-G.10.md` | 1 |
| 22:4x | G.1 | review dispatched (incl. pyproject `-p no:aioloxone` authorization adjudication vs the never-rewrite rule, and CHANGELOG/development.md overlap with G.3) | — | 1 |
| 23:03 | G.11 | reported green: `96b8ea8` on `wp/G.11-spec-platforms-realign` (single commit); 19 platform files aligned to library `main` (sentinel retired, ventilation inventory rebuilt, `sound_pressure`, static enums, frozen health keys + B.29 timer, K-1 id-citations replaced); `LC-I.G11-1`/`LC-I.G11-2` filed, `LC-R.5a-17` retired; report flags cross-file residue in G.10's four files (allowed, G.10 merged) | branch for review | 1 |
| 22:56 | G.1 | review green, MERGED `7b68de0` (+ review `5a8c84c`): pyproject `-p no:aioloxone` **authorized** by the package's deliverable 1 (uv.lock zero-change verified); both non-vacuity proofs re-run (splice removal → 9× `HASocketBlockedError`; old unload body → exactly the 7 named selftests fail); CHANGELOG conflict resolved in the merge (both bullets survive), merged tree re-validated 117/25 + prek 16/16 before the CAS | `REVIEW-G.1.md` | 1 |
