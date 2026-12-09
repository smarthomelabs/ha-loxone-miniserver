# WP-I.7 — the session is consumed as the MiniserverSession protocol wherever the surface allows

* Branch `wp/I.7-session-protocol`, made from `main` at `54c6861` (the I.6
  merge); `main` then moved one commit (`fd96a58`, the P.19 owner patches and
  the release-skill re-vendor) and was merged in — a fast-forward, no overlap
  with this package's files. Nothing was rebased, amended, reset or pushed,
  and no commit carries a trailer of any kind. The sibling `../aioloxone` is
  detached at `6e595040` (main): read, never edited.
* No network, no hardware, no owner contact. Every `uv` command carried
  `--frozen`.

## 1. Commits

| Commit | Subject | Item |
|---|---|---|
| `83991f8` | `types: the legacy event bridge reads the session through MiniserverSession` | 1 |
| `49d6b68` | `tests: a FakeClient where _build_session builds carries setup and push` | 2 |
| this commit | `docs: report the I.7 run` | 4 |

## 2. Item 1 — the protocol retype, and where it cannot land

What the protocol is, measured, not read: `dir(MiniserverSession)`
(`aioloxone.contract`, a `Protocol`) yields exactly `close`, `command`,
`connect`, `fetch_file`, `https_status`, `secured_command`, `secured_details`,
`snapshot`, `start_updates`, `state`, `stats`, `structure`, `subscribe`,
`subscribe_connection`, `subscribe_events`, `subscribe_structure_changed`,
`sys_info`, `target`, `token_rights`. `MiniserverClient`
(`aioloxone.transport.session`) and `aioloxone.testing.FakeClient` are
supersets; the six members only the client has (measured as
`dir(MiniserverClient) - dir(MiniserverSession)`) are `client_uuid`,
`kill_token`, `probe`, `run()`, `token` and `wait_ended`. The integration uses
four of them today: `probe`, `run()`, `token` and `kill_token`.

Retyped (`83991f8`):

* `LegacyEventBridge._setup_reader` — `session: MiniserverClient` →
  `MiniserverSession`. Its body touches only `subscribe`, `snapshot` and
  `secured_command`. Edited in the source of truth `custom/overlay/compat/
  takeover/shims.py`; the `custom_components/` mirror was rebuilt with
  `scripts/build_custom.py`, never hand-edited (the generated-file gate
  caught a first attempt that edited the mirror directly).

Deliberately not retyped, with the evidence:

* `LoxoneRuntime.session` (`integration/loxone_miniserver/runtime.py:105`)
  stays `MiniserverClient`. Retyping the field was tried: mypy --strict
  then reported exactly two errors, `diagnostics.py:224` and `sensor.py:1191`,
  both `session.probe`. The field feeds the client-only sites below, so the
  protocol retype lands at the consumers, not the holder. The field's
  docstring now states the relationship (the contract's
  `MiniserverSession`, built by `aioloxone.transport.MiniserverClient`).
* Every construction site keeps the client type, because it constructs a
  client: `entry.py:120` (`_build_session -> MiniserverClient`), `entry.py:142`,
  `config_flow.py:393/407`, `replaced.py:170/187`.

No behaviour changed anywhere: the diff is two annotation lines, one docstring
and their generated mirrors.

## 3. Item 2 — the FakeClient carries a real setup end to end

`tests/test_fake_client_session.py::test_fake_client_carries_setup_and_push`
patches `custom_components.loxone_miniserver._core._build_session` (the
import-time binding in `_core/__init__.py`, not the `entry` module's) to
return an `aioloxone.testing.FakeClient`, then drives the real integration:

* the entry loads (`ConfigEntryState.LOADED`) and `entry.runtime_data.session
  is fake`;
* the switch entity, found through the registry by `unique_id ==
  SWITCH_ACTION_UUID` (the registry keys entities on the control's action
  uuid — a first draft that looked for `SWITCH_UUID` found nothing), reads
  its seeded state `"off"` from the fake's snapshot;
* `fake.push(SWITCH_STATE_UUID, 1.0)` + `async_block_till_done()` moves it to
  `"on"`.

The push is the oracle: it only lands if the integration subscribed through
the session and the fake delivered an event into a real entity — no wire, no
`run_harness`, no mocked Home Assistant API, and a stand-in that does not
deliver cannot pass. `FAKE_SERIAL` is imported from `aioloxone.testing.device`
(it is in that module's `__all__` but is not re-exported by
`aioloxone.testing`); the serial lands in the entry's `unique_id` so the
fake's own probe answer matches the entry.

Non-vacuity proof (hard rule 5), run twice, the second time after a cosmetic
import-sort the format hook applied:

```
bash .agents/skills/ha-testing/scripts/prove_nonvacuous.sh /tmp/i7-defect.patch \
  tests/test_fake_client_session.py::test_fake_client_carries_setup_and_push
# Non-vacuous: ... fails with i7-defect.patch applied (1 failed ...),
# passes without it (1 passed ...).
```

The defect patch replaces the one `session.subscribe(...)` call in
`entity.py::_subscribe` with `lambda: None` — the subscription the push
travels. With it: the entity never changes, the final assert fails. Without
it: the test passes. The patch touched no `tests/` file and no uncommitted
production file.

## 4. Item 4 — gates

* `uv run --frozen mypy` — clean, 224 source files, strict.
* `uv run --frozen pytest` — 2431 passed, 7 skipped, 472 snapshots passed
  (7:58). This is the post-merge run; the pre-merge run of the same suite had
  three failures, all branch staleness or generation, none of them in I.7's
  code: two generated-file gates (the mirror edited directly — fixed by moving
  the edits to the sources and rebuilding) and
  `tests/meta/test_agent_files.py::test_vendored_skills_match_the_library[release]`
  (main's `fd96a58` had already re-vendored the release skill to the library
  main; merging main fixed it, no owner patch was needed and no protected
  file was edited).
* `uv run --frozen prek run --all-files` — every hook Passed, including
  guard parity, protected files, agent files and the fast pytest subset.
* No CHANGELOG entry: the change is annotations, a docstring and a test;
  nothing user-visible ships. (The I.6 internal text rounds set the same
  precedent.)

## 5. P.22 input — the sites that must stay MiniserverClient

Client-only members, by site, in the source trees (the `custom_components/`
mirrors carry the same code under `_core/` with a small line offset):

| Member | Site | Why it is client-only |
|---|---|---|
| `.probe` | `integration/loxone_miniserver/__init__.py:145` | `cast("ApiKeyInfo", session.probe)` — the setup refusal path reads the probe answer |
| `.probe` | `integration/loxone_miniserver/__init__.py:178` | `if (refused_by := session.probe) is not None` |
| `.probe` | `integration/loxone_miniserver/diagnostics.py:224` | redaction reads `probe.serial`, `probe.local`, `probe.version` |
| `.probe` | `integration/loxone_miniserver/sensor.py:1191` | the firmware-version sensor reads `probe.version` |
| `.probe` | `integration/loxone_miniserver/system_health.py:45` | health reads the probe |
| `.probe` | `integration/loxone_miniserver/config_flow.py:416` | reauth/validation reads `session.probe` |
| `.run()` | `integration/loxone_miniserver/entry.py:190` | `_async_run_session(session: MiniserverClient)` awaits `session.run()`; the protocol has no `run` (connect + `start_updates` are separate calls on it) |
| `.token` | `integration/loxone_miniserver/replaced.py:196` | the token-replacement flow reads `session.token` |
| `.token` | `integration/loxone_miniserver/config_flow.py:417` | same, in the flow |
| `.kill_token` | `integration/loxone_miniserver/__init__.py:252` | the entry-removal path revokes the token |

Annotations that hold the client because they construct or store it:
`entry.py:120/142` (`_build_session`), `__init__.py:248`, `config_flow.py:393/407`,
`replaced.py:170/187`, `runtime.py:105` (the field, §2).

Not session members, listed so P.22 does not chase them: `validated.token`
(`config_flow.py:290/317/436`) and `event.token` (`entry.py:229`) are the
flow's and the reauth event's tokens, not the client's.

What P.22 would have to settle to move any of these: either the protocol
grows `probe`/`run`/`token` (a library change — the protocol is
`aioloxone.contract`'s, and the brief keeps it read-only), or these code
paths take the client as an explicitly narrower dependency than the runtime
field, or the data these sites read moves behind members the protocol
already has. The protocol cannot stand in for the client-only reads as they
are: `token_rights` is the raw `tokenRights` bitmap (`int | None`,
`contract.py:294`), while both `.token` flows consume the whole `TokenData`
(`replaced.py:215` stores `token.to_mapping()`; the config flow stores the
same mapping in the entry data), and the protocol has no `run` at all —
`connect` and `start_updates` are separate calls there. The runtime field
can only be retyped once every `.probe`/`.run`/`.token` site above no
longer reaches through it.
