# `smartmacherei` - hand-built marker fixture

Built by `scripts/record_takeover_fixtures.py` from the smartmacherei markers
of `docs/rework/research/08-domain-switch-workplan.md` §2.3 (options
`udp_port` / `auto_configure_udp`, entities `...-udp_status` /
`...-ha_connected`, devices keyed by a hardware `dev_key` rather than control
uuids) and `docs/spec/entities/storage-layout.md` §1 (a v4-shape entry:
`data == {}`, credentials in `options`). It is **not** a recording of a real
smartmacherei install: no volunteer's redacted `.storage` exists yet, which is
exactly the open question `LC-C.1-1` asks. When that recording lands and the
markers differ, the script and this folder change with it.

The takeover refuses this variant in 1.0 (`refusal_reason`), so the fixture
only needs the classifier to recognise it.
