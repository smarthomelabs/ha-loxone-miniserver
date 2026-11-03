#!/usr/bin/env bash
# Whole-history gitleaks scan with proof that it actually read history.
#
# Finding J-12 (WP-G.3): the gitleaks-history hook entry was the bare
# `gitleaks git ...` command and CI passed on its exit code alone - a scan
# that read zero commits (shallow or empty checkout) logged "0 commits
# scanned." and went green. The aioloxone repository closed the same hole by
# grepping the "N commits scanned" line out of the log (its owner patch 12,
# finding L-15); this script is this repository's version of that proof, so
# the hook entry can stay `language: golang` with the pinned gitleaks on
# PATH (docs/provenance/owner-patches/G.3-gitleaks-history-floor.patch).
#
# Behaviour:
#   - runs `gitleaks git --config .gitleaks.toml --redact --no-banner "$@"`
#     (extra arguments pass through, e.g. --log-opts="--all");
#   - prints gitleaks' full log, so findings stay visible;
#   - fails when the log holds no "N commits scanned" line with N >= 1, or
#     when `git rev-list --all --count` finds no commits to read - either
#     way the scan proved nothing;
#   - otherwise exits with gitleaks' own exit code (a leak is still red).
#
# Used by the manual-stage `gitleaks-history` hook; CI's secrets job runs
# `prek run gitleaks-history --hook-stage manual --all-files` on a
# fetch-depth: 0 checkout. Run from the repository root.
set -u

log=$(mktemp)
trap 'rm -f "$log"' EXIT

gitleaks git --config .gitleaks.toml --redact --no-banner "$@" >"$log" 2>&1
status=$?
# The findings must stay visible even though we also parse the log.
cat "$log"

# Strip ANSI colours (gitleaks colourises on a TTY), then demand the
# progress line: "N commits scanned." with a non-zero N.
if ! sed "s/$(printf '\033')\[[0-9;]*m//g" "$log" | grep -Eq '[1-9][0-9]* commits scanned'; then
  echo "gitleaks-history: the log holds no 'N commits scanned' line with N >= 1 - the scan read no commits (J-12)" >&2
  exit 1
fi

commits=$(git rev-list --all --count 2>/dev/null) || commits=0
if [ "${commits:-0}" -lt 1 ]; then
  echo "gitleaks-history: git rev-list --all --count reports ${commits:-0} commits - nothing to scan (J-12)" >&2
  exit 1
fi

exit "$status"
