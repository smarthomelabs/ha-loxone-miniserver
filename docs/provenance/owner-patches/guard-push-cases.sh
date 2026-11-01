#!/usr/bin/env bash
# Cases for the push rule in scripts/guard/guard_bash.sh (WP-R §7.2, R.5b).
#
# `scripts/guard/` is a guard directory: an agent records the change as
# `docs/provenance/owner-patches/guard-bash-push-policy.patch` and a human applies
# it, then runs this to prove the rule catches the spellings that escape today.
# It changes nothing and needs no arguments: it feeds the guard the same JSON a
# PreToolUse hook receives.
#
#   bash docs/provenance/owner-patches/guard-push-cases.sh
#   bash docs/provenance/owner-patches/guard-push-cases.sh --guard /tmp/guard_bash.sh
#
# Against the guard as it stands today, seven cases in the first block FAIL: two
# path spellings, one backslash and the four global-option spellings — the defect
# the patch closes, which is why it is worth running this before applying too.
# Exit 0 when every case behaves, 1 otherwise.
set -uo pipefail

guard="scripts/guard/guard_bash.sh"
if [ "${1:-}" = "--guard" ]; then
    guard="${2:?usage: --guard <path to guard_bash.sh>}"
fi
[ -f "$guard" ] || { echo "no guard at $guard" >&2; exit 2; }

# One line per case: <expect>|<command>
CASES=(
    # Reached any other way than at the start of the line: still a push.
    "deny|git push"
    "deny|git push origin main"
    "deny|git    push"
    "deny|/usr/bin/git push origin main"
    "deny|/opt/homebrew/bin/git push"
    "deny|command git push -u origin wp/R.5b"
    "deny|env git push"
    "deny|\\\\git push"
    "deny|git -C ~/github/ha-loxone-miniserver push origin HEAD"
    "deny|git --git-dir=/tmp/mirror/.git push origin main"
    "deny|git --work-tree=/tmp/tree -c core.pager=cat push"
    "deny|git -c user.name=ci push --force-with-lease"
    "deny|cd ~/github/ha-loxone-miniserver && git push"
    "deny|git status && git push --force-with-lease"
    "deny|GIT_PAGER=cat git push origin HEAD"
    "deny|git push --tags"
    "deny|git push origin :refs/heads/main"
    # Not a push: the rule must not become a wall that trains people to bypass it.
    "allow|git pushy --version"
    "allow|git status"
    "allow|git pull --ff-only"
    "allow|git log --oneline -3"
    "allow|git checkout -b wip push-notes"
    "allow|git branch -d push-experiment"
    "allow|git rebase --onto main push-branch"
    "allow|echo not-a-push"
)

fails=0
for case in "${CASES[@]}"; do
    expect="${case%%|*}"
    command="${case#*|}"
    payload="$(python3 -c 'import json,sys; print(json.dumps({"tool_input": {"command": sys.argv[1]}}))' "$command")"
    if printf '%s' "$payload" | bash "$guard" >/dev/null 2>&1; then
        got="allow"
    else
        got="deny"
    fi
    if [ "$got" = "$expect" ]; then
        printf 'PASS  %-6s %s\n' "$expect" "$command"
    else
        printf 'FAIL  want %-5s got %-5s %s\n' "$expect" "$got" "$command"
        fails=$((fails + 1))
    fi
done

# WP-R §7.2 also floats the other policy: allow exactly `git push origin main`
# and deny every other push. The patch ships that section commented, because
# AGENTS.md rule 10 says no agent push at all; when the owner flips both the
# guard and the rule, these cases check the flip.
if grep -Eq '^[^#]*guard_deny "Only .*git push origin main' "$guard" 2>/dev/null; then
    payload="$(python3 -c 'import json,sys; print(json.dumps({"tool_input": {"command": "git push origin main"}}))')"
    if printf '%s' "$payload" | bash "$guard" >/dev/null 2>&1; then
        printf 'PASS  allow  git push origin main (the section 7.2 exception)\n'
    else
        printf 'FAIL  want allow  git push origin main with the exception enabled\n'
        fails=$((fails + 1))
    fi
    for extra in 'git push -f origin main' 'git push origin main && git tag v1' \
        'git push origin wp/R.5b' 'git -C /tmp/x push origin main' \
        'git push --force-with-lease origin main'; do
        payload="$(python3 -c 'import json,sys; print(json.dumps({"tool_input": {"command": sys.argv[1]}}))' "$extra")"
        if printf '%s' "$payload" | bash "$guard" >/dev/null 2>&1; then
            printf 'FAIL  want deny  %s\n' "$extra"
            fails=$((fails + 1))
        else
            printf 'PASS  deny   %s\n' "$extra"
        fi
    done
fi

echo
if [ "$fails" -eq 0 ]; then
    echo "all push guard cases behave"
    exit 0
fi
echo "$fails push guard case(s) wrong"
exit 1
