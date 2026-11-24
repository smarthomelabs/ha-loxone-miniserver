# Screenshots

The migration guide (`docs/migration.md`) references these screenshots by
path. The files in this folder are **1×1 placeholders** so `mkdocs build
--strict` passes; the owner replaces each one with a real screenshot taken on
a test Home Assistant **after Home Assistant 2026.11.1** (research 06 §6.6:
screenshots must show *Settings → Devices & Services → Marketplace*, which
that release and later show — not HACS).

| File | Shot to take | Shown in |
|---|---|---|
| `migration-00-old-entry.png` | The old `loxone` entry in Settings → Devices & Services, showing its integration name and title | migration guide §1 |
| `migration-01-marketplace.png` | The Marketplace search for "Loxone Miniserver" with the install button | migration guide §2 |
| `migration-02-menu.png` | Add integration → Loxone Miniserver: the first step offering "Set up a Miniserver" and "Take over an existing Loxone configuration" | migration guide §3 |
| `migration-03-confirm.png` | The "Take over …" summary step (credentials confirmed, old entry disabled not removed, dry-run findings) | migration guide §3 |
| `migration-04-review.png` | The repair issue "Review the taken-over Loxone configuration" with a few listed items | migration guide §4 |
| `migration-05-compat-option.png` | The options step "Legacy compatibility" with "Keep the old Loxone actions and events" | migration guide §4 |
| `migration-06-finish.png` | The repair issue "The takeover is done: finish it by removing the old entry" | migration guide §5 |
| `migration-07-rollback.png` | The repair issue "The old Loxone entry is still there: you can roll the takeover back" | migration guide §6 |

Rules for the real shots:

- **Do not deploy the site before every placeholder is replaced** — the live
  pages would otherwise show blank images (WP-C.9 review, LOW).

- Redact before committing: no credentials, no real serial, no cloud/LoxLIVE
  URL, no house name, no local IP address, no MAC (`AGENTS.md` rule 2).
- PNG, trimmed to the dialog or card where practical.
- Screenshots belong to the documentation site only; they never enter
  fixtures or tests.
