# B.1 — DHCP matchers (D3-related, hardware question open)

Status: applied with one matcher active, one documented as comment-only.

The manifest declares `dhcp: [{"macaddress": "504F94*"}]`. OUI `50:4F:94`
is registered to Loxone and matches Miniserver Gen 2/Go/Weather stations
observed in the fork and the community **[O, R4 §2.2]**.

`EE:E0:00` shows up in community reports for **Gen 1** Miniserver units
**[I, R4 §2.2]** — inferred, never confirmed on the owner's hardware. It is
therefore **not** enabled. When it is, it is added as a second entry:

```jsonc
// docs/research 04 §2.2: Gen 1 may answer with this OUI [I]; enable only
// after LC-B.1-1 comes back positive:
// {"macaddress": "EEE000*"}
```

Live check **LC-B.1-1** (see `LIVE-CHECKS.md`, open): the owner reads the
house Miniserver's MAC prefix from the router (read-only). Pass: prefix is
`50:4F:94` — keep the manifest as is, close the entry. Fail: prefix is
`EE:E0:00` (or anything else) — add the matcher above to `manifest.json`
and re-run hassfest.
