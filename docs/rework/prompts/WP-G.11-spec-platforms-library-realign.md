# WP-G.11: Spec team — platform specs realigned with the library

| | |
|---|---|
| Repository | `ha-loxone-miniserver` (spec-team work: writes only the platform files in `docs/spec/entities/`, not foundation, storage-layout, services-and-events or README) |
| Branch | `wp/G.11-spec-platforms-realign` off `main` |
| Depends on | – (ids from G.10 by report; coordinate names, do not edit G.10's files) |
| Must merge before | WP-G.13, WP-G.14, and the B.6–B.24 runs |
| Runs in parallel with | G.10, G.12 |
| Size | M (≈ 1.5 days) |
| Owner | O3, O6 (defaults below) |

    R=~/github/ha-loxone-miniserver
    git -C $R worktree add ~/github/wt/ha-loxone-miniserver-G.11 -b wp/G.11-spec-platforms-realign main
    cd ~/github/wt/ha-loxone-miniserver-G.11

Read first:
- `AGENTS.md`;
- `docs/spec/entities/README.md`;
- the F.8/F.9 reports and reviews;
- this review's K-4, K-8–K-11, K-26–K-34, K-37, K-38, K-53 (scene part) and K-55;
- library `docs/spec/controls/*.md` and the `controls/*.pyi` stubs (`git -C ~/github/aioloxone show main:<path>`);
- `WP-F.12.md` §6/§7.

## Goal

Every platform rule agrees with the library spec as it now stands, and every library name cited exists with that spelling.

## Deliverables

1. **select.md §3 and cover.md:144 (K-4).** The sun-automation state is `autoActive` through `Jalousie.auto_state_uuid` / `jalousie_auto_mode`. `mode` is never read.
2. **light.md.**
   - Mood ids are opaque library tokens; LC-F.12-3 (K-9).
   - The on/off order is the library's: `[]` and missing are the same (K-11).
   - The `setBrightness/0` tag becomes [I] LC-A.9-2 (K-38).
3. **climate.md.**
   - `activeMode` is decoded through the library's 0x10 rule (K-10).
   - Step and offset wording, F#32 citation, "below" → "above" (K-37).
   - Heat/cool write targets (K-38).
   - Override duration per O6 (K-33).
4. **switch.md, sensor.md.**
   - −1 is not "no reading" (K-8).
   - Sound pressure class (K-38).
   - No literal `unknown` enum option (K-38).
   - sensor.md §2.8 becomes the one ventilation table (K-26): add `overwriteUntil`, `ventReason`, mode, limits and `controlInfo` with their flags; drop `speed` or the attribute; delete the stale `alarm/level` text.
   - Health keys frozen in an id module (K-51).
   - §8: firmware from the probe, not msInfo (K-19 platform half).
5. **fan.md.** The ownership loop points at sensor.md §2.8; presence is a binary_sensor; TURN_ON resolved one way (K-26, K-38).
6. **valve.md (K-27).** Library irrigation names (`command_select`, `irrigation_select_segment`, `irrigation_active_zone`, `IRRIGATION_ALL_ZONES`), one LC id [O3: LC-F.12-1], stale header deleted, legacy wording removed (lock.md too).
7. **text.md (K-28).** The library escapes; the entity passes raw text; legacy reference removed.
8. **event.md (K-29, K-30).** `NfcAccessEvent.allowed` / `NfcHistoryType` instead of `DENIED_NFC_TYPES`; unknown-type rule aligned or justified.
9. **media_player.md (K-29, K-38).** `media.pyi` names; no `unknown` option.
10. **weather.md, binary_sensor.md (K-29).** `WeatherServer.*` names; `access-security.md` path.
11. **camera.md, image.md (K-31, K-32).** `resolve_stream_url` with no host template; `globalStates.miniserverTime`; LC-F.12-5.
12. **number.md (K-38).** The library clamps.
13. **cover.md (K-55).** Window word, awnings, the `lamelle_command(position, jitter=0)` call.
14. **select.md, alarm_control_panel.md (K-34).** Cite foundation §8 for the shared set.
15. **scene.md §1 (K-53).** Mood scenes gated on `generate_scenes`; the `-scene` id cites storage-layout §3 (registered by G.10).
16. Every reference to "F.10" in these files is replaced by the decision itself (K-1).

## Owner questions (defaults in brackets)

O3 irrigation LC [LC-F.12-1]; O6 climate override duration [drop the option].

## Rules

- Write only the platform files. A foundation or storage-layout need goes to G.10 through your report.
- Every rule keeps an evidence tag. Library names as at `main`; spec-only names (no stub yet) marked "pending lane".
- No legacy references or wording. Never push, tag or open PRs. No AI attribution trailers, no `Signed-off-by`.

## Verification

    grep -n 'F\.10' docs/spec/entities/*.md                                  # nothing outside G.10's files
    grep -n 'DENIED_NFC_TYPES\|STREAM_NAMES\|command_play\|LOXONE_ERROR_VALUE' docs/spec/entities/*.md   # nothing
    grep -n "\`mode\` state" docs/spec/entities/select.md docs/spec/entities/cover.md   # only "never read"
    grep -niE 'f[o]rk|older project' docs/spec/entities/*.md                 # nothing
    uv run --no-sync python ~/github/aioloxone/scripts/provenance/citations.py docs/spec --report-only
    uv run prek run --all-files

## Report

A table "K-id → file§", every library name checked (stub or spec line), LC changes, and the hand-offs to G.10.
