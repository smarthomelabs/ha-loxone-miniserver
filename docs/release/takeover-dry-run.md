# Rehearsing the takeover before the upgrade (C.10 release card)

`scripts/takeover_dry_run.py` answers one question on your own machine, before
the upgrade touches your install: **what will the takeover actually do to my
entities?** It boots a throwaway Home Assistant from a **copy** of your
`.storage`, serves your own structure export from a fake Miniserver on
loopback, runs the real takeover flow end to end and prints exactly what the
finished takeover reports: how many devices and entities continued, which
options were carried and which were dropped, the *not moved*, *collisions* and
*not continued* lists, and the review text you would see in the UI.

Nothing outside a temporary directory is written, and nothing but the loopback
fake is contacted. The real `.storage` is only read. The loopback promise is
enforced, not hoped for: every *other* `loxone`/`loxone_miniserver` entry in
the copy is disabled (and its host rewritten to loopback) before Home
Assistant loads the storage, a process-wide guard refuses every socket
connect, DNS lookup and multicast send that would leave `127.0.0.1`, and the
`http`/`network`/`zeroconf` integrations are never loaded — nothing listens
on your LAN and no mDNS responder appears. The run prints each entry it
disabled (masked).

## What you need

- a **backup** of your Home Assistant config (the whole folder, or at least
  `homeassistant/.storage`);
- your Miniserver's structure export `LoxAPP3.json`: the reliable way to get
  it is to open `http://<miniserver-address>/data/LoxAPP3.json` in a browser
  while logged in to the Loxone Config app or web interface; the export menu
  of the Loxone Config program produces the same file (its exact menu path is
  not verified in this repository - to be checked by the owner);
- this repository checked out at the release tag (the script runs the
  integration from the checkout, not from any installed copy).

## Run it

```bash
uv sync --frozen
uv run --frozen python scripts/takeover_dry_run.py \
    --storage-dir /path/to/backup/homeassistant/.storage \
    --structure-file /path/to/backup/LoxAPP3.json \
    --i-made-a-copy
```

`--i-made-a-copy` is a hard requirement, and the script also checks for the
shapes a live install is recognisable by. It refuses, before touching
anything: a `/config` or `/homeassistant` path, a `.ha_run.lock` that another
process holds (a Home Assistant is running on that folder), a `.HA_RESTORE`
marker (a restore is writing there right now), `core.*` documents written in
the last 10 minutes (`--allow-recent` accepts a copy you made moments ago),
and any symlink among the inputs (a link is not a copy - it points at the
original, live file). These checks only ever **refuse**; they cannot prove a
directory is a copy, so the flag stays load-bearing: the rehearsal disables
the legacy `loxone` entry inside the storage it reads, exactly as the real
takeover will, and pointing it at a live install the checks do not
recognise means rehearsing on the real thing. Point it at a copy; the flag
says you did.

Options:

| Flag | Meaning |
|---|---|
| `--storage-dir` | directory holding `core.config_entries`, `core.entity_registry`, `core.device_registry` (the live, suffix-less names or `.json` names both work) |
| `--structure-file` | your `LoxAPP3.json` structure export |
| `--legacy-entry-id` | which `loxone` entry to rehearse when the install holds more than one (the flow itself lets you pick; the dry run takes the first by default) |
| `--keep-temp` | keep the temp config dir (printed at the end) to inspect what the rehearsal wrote - the kept copy has the stored token and password removed from it (see below) |
| `--allow-recent` | accept `core.*` documents written in the last 10 minutes, for a copy made just now |

`--keep-temp` keeps the rehearsal's result for inspection, but the kept copy
is **stripped of the `password` and `token` fields** of every config entry
before it is printed (the run prints how many it removed): a folder you show
someone cannot leak your Miniserver credential.

## Reading the output

- `entry state` — `loaded` means the taken-over entry came up against your
  structure file. Anything else is the result to ask about **before** the
  upgrade, on the copy.
- `devices continued / entities continued` — what moved onto the new entry.
- `options carried / dropped options` — the carried-over settings, and the
  legacy options that have no equivalent and are named in the review.
- `not moved` — records the takeover refused to move (each names its reason).
- `collisions` — fresh entries that had to give way; the legacy record always
  wins (R8 §2.1).
- `not continued` — records that moved to the new entry but that this
  integration does not serve; they stay in the registry untouched, listed for
  you in the review (see
  [`docs/decisions/C.7-not-continued.md`](../decisions/C.7-not-continued.md)
  for why each class cannot be continued).
- `review findings` — the same text the repair issue shows in the UI after the
  real takeover. The scan is real: alongside `.storage` the rehearsal reads
  `configuration.yaml`, `automations.yaml`, `scripts.yaml`, `blueprints/`
  (includes and secrets resolved the way your machine resolves them) and the
  UI-automation storage documents from the backup, and loads the automation
  and script components over them. If one of them cannot load, the output
  says so explicitly instead of quietly showing no findings.

Hosts are masked **completely** on the console (the last characters of an IP
are still an address); serials and entry ids show their tail only. The
entity ids are yours — you are reading your own machine's output.

The rehearsal reads the whole context the real takeover runs on: besides the
three identity registries it copies the `automation`/`script` storage
documents, the area, label, floor and category registries and `core.config`
(the unit system), so areas and units in the report match the real
installation rather than a bare-registry approximation (review L5).
"entities continued (moved)" counts against the copied registry itself, so
the number is the same every run; freshly created entities are reported on
their own line.

## If something surprises you

The rehearsal ran on the copy, so nothing broke: fix the input (rename the
entity, delete the dead record, adjust the automation) and run it again. The
same change on the copy is what you do on the live system after the upgrade —
that is the point of rehearsing.
