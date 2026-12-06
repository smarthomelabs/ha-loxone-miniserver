# WP-T.2 — nl/de/cs translations for the new integration strings

Branch `wp/T.2-translations` from `main` `4f57c9d`. Role: docs-writer.
Only the source fragments `strings/{nl,de,cs}/{issues,exceptions,config}.json`
were edited; `custom_components/loxone_miniserver/translations/{nl,de,cs}.json`
were regenerated with `scripts/build_strings.py`. No English text, no Python,
no protected path changed.

## What was translated

1. Every key of `issues.miniserver_replaced` that still carried English in
   nl/de/cs (title, `fix_flow` abort, step, field, field description, the
   three errors carried over from P.3). The three errors P.2 already reused
   (`user_blocked`, `user_disabled`, `firmware_unsupported`) were translated
   before and are unchanged.
2. Two more real-text keys the identical-to-English sweep found, not listed in
   the P.2 report: `config.abort.unique_id_mismatch` and
   `exceptions.miniserver_replaced.message`.
3. `config.step.reconfigure.description`: the P.2 agent translations were
   reviewed and corrected (see "Review of the reconfigure description").

Terminology follows the reviewed strings already in the tree: entry = nl
*item*, de *Eintrag*, cs *položka*; repair = nl *reparatie*, de *Reparatur*,
cs *oprava* (as in `c4_finish.json`); value link = nl *waardekoppeling*, de
*Werteverknüpfung*, cs *propojení hodnot* (`value_links.json`); area = nl
*ruimte*, de *Bereich*, cs *oblast*; entity id = nl *entiteit-id*, de
*Entitäts-ID*, cs *ID entity*. "unknown" reuses the reviewed `config.error.unknown`
wording verbatim. Every placeholder (`{entry_id}`, `{new_serial}`,
`{old_serial}`, `{username}`) is byte-identical to English.

The English "Miniserver replaced repair" names no label the user can see (the
issue title reads "A different Miniserver answered …"), so the translations say
"the repair for a replaced Miniserver" instead of inventing a quoted name.

Traps from T.1 checked: no string implies the integration stores or logs a
password (the texts only say it is verified first, as the English does); no
cs *automaty*; no nl *behang*.

## Strings (owner: read the nl column)

| Key | English | nl | de | cs |
|---|---|---|---|---|
| `issues.miniserver_replaced.title` | A different Miniserver answered than this entry belongs to ({entry_id}) | Er antwoordde een andere Miniserver dan die van dit item ({entry_id}) | Ein anderer Miniserver hat geantwortet als der, zu dem dieser Eintrag gehört ({entry_id}) | Odpověděl jiný Miniserver než ten, ke kterému patří tato položka ({entry_id}) |
| `…fix_flow.abort.already_configured` | Serial {new_serial} belongs to another configured entry. Remove or reconfigure that entry first; nothing was changed here. | Serienummer {new_serial} hoort bij een ander geconfigureerd item. Verwijder dat item eerst of configureer het opnieuw; hier is niets gewijzigd. | Die Seriennummer {new_serial} gehört zu einem anderen konfigurierten Eintrag. Entferne diesen Eintrag zuerst oder konfiguriere ihn neu; hier wurde nichts geändert. | Sériové číslo {new_serial} patří jiné nastavené položce. Nejdříve tuto položku odeberte nebo ji přenastavte; zde se nic nezměnilo. |
| `…fix_flow.abort.entry_not_found` | This entry no longer exists, so there is nothing to re-key. | Dit item bestaat niet meer, er valt dus niets over te zetten. | Dieser Eintrag existiert nicht mehr, es gibt also nichts umzustellen. | Tato položka již neexistuje, není tedy co převést. |
| `…fix_flow.step.confirm.title` | Adopt the new Miniserver | Nieuwe Miniserver overnemen | Neuen Miniserver übernehmen | Převzít nový Miniserver |
| `…fix_flow.step.confirm.description` | The Miniserver answering at this entry's address reports serial {new_serial} instead of {old_serial}. Enter the password of user {username} on that device: Home Assistant verifies it before anything changes, then moves the entry's identity to the new serial — entity ids, history, areas and value links stay. | De Miniserver die op het adres van dit item antwoordt, meldt serienummer {new_serial} in plaats van {old_serial}. Voer het wachtwoord van gebruiker {username} op dat apparaat in: Home Assistant controleert het voordat er iets verandert en zet daarna de identiteit van het item over naar het nieuwe serienummer — entiteit-ids, geschiedenis, ruimtes en waardekoppelingen blijven behouden. | Der Miniserver, der unter der Adresse dieses Eintrags antwortet, meldet die Seriennummer {new_serial} statt {old_serial}. Gib das Passwort des Benutzers {username} auf diesem Gerät ein: Home Assistant prüft es, bevor sich etwas ändert, und überträgt dann die Identität des Eintrags auf die neue Seriennummer — Entitäts-IDs, Verlauf, Bereiche und Werteverknüpfungen bleiben erhalten. | Miniserver, který odpovídá na adrese této položky, hlásí sériové číslo {new_serial} místo {old_serial}. Zadejte heslo uživatele {username} na tomto zařízení: Home Assistant jej ověří dříve, než se cokoli změní, a poté přenese identitu položky na nové sériové číslo — ID entit, historie, oblasti a propojení hodnot zůstanou zachovány. |
| `…fix_flow.step.confirm.data.password` | Password | Wachtwoord | Passwort | Heslo |
| `…fix_flow.step.confirm.data_description.password` | Verified first: nothing changes unless the Miniserver accepts it. | Wordt eerst gecontroleerd: er verandert niets tenzij de Miniserver het accepteert. | Wird zuerst geprüft: Nichts ändert sich, solange der Miniserver es nicht akzeptiert. | Nejprve se ověří: nic se nezmění, dokud jej Miniserver nepřijme. |
| `…fix_flow.error.cannot_connect` | Could not reach a Miniserver at the entry's address. Check the device and the address; nothing was changed. | Op het adres van het item is geen Miniserver bereikbaar. Controleer het apparaat en het adres; er is niets gewijzigd. | Unter der Adresse des Eintrags war kein Miniserver erreichbar. Prüfe das Gerät und die Adresse; es wurde nichts geändert. | Na adrese položky není dosažitelný žádný Miniserver. Zkontrolujte zařízení a adresu; nic se nezměnilo. |
| `…fix_flow.error.invalid_auth` | The new Miniserver refused that user name and password; nothing was changed. | De nieuwe Miniserver weigerde die gebruikersnaam en dat wachtwoord; er is niets gewijzigd. | Der neue Miniserver hat diesen Benutzernamen und dieses Passwort abgelehnt; es wurde nichts geändert. | Nový Miniserver toto uživatelské jméno a heslo odmítl; nic se nezměnilo. |
| `…fix_flow.error.unknown` | Unexpected error. The Home Assistant log has the details. | Onverwachte fout. Het Home Assistant-logboek bevat de details. | Unerwarteter Fehler. Das Home-Assistant-Log enthält die Details. | Neočekávaná chyba. Podrobnosti najdete v protokolu Home Assistantu. |
| `exceptions.miniserver_replaced.message` | A different Miniserver answered at this entry's address. Use the Miniserver replaced repair offered on this entry to move it onto the new device. | Op het adres van dit item antwoordde een andere Miniserver. Gebruik de reparatie voor een vervangen Miniserver die bij dit item wordt aangeboden om het naar het nieuwe apparaat over te zetten. | Unter der Adresse dieses Eintrags hat ein anderer Miniserver geantwortet. Verwende die Reparatur für einen ausgetauschten Miniserver, die dieser Eintrag anbietet, um ihn auf das neue Gerät umzustellen. | Na adrese této položky odpověděl jiný Miniserver. Pomocí opravy pro vyměněný Miniserver, kterou tato položka nabízí, ji přesuňte na nové zařízení. |
| `config.abort.unique_id_mismatch` | A different Miniserver answered at that address: it is not the one this entry belongs to. Fix the address if the old Miniserver is still in service. If you replaced the hardware, keep this entry: it will offer a Miniserver replaced repair that moves it to the new device. | Op dat adres antwoordde een andere Miniserver: niet degene waar dit item bij hoort. Corrigeer het adres als de oude Miniserver nog in gebruik is. Heb je de hardware vervangen, houd dit item dan: het biedt een reparatie voor een vervangen Miniserver aan die het naar het nieuwe apparaat overzet. | Unter dieser Adresse hat ein anderer Miniserver geantwortet: nicht der, zu dem dieser Eintrag gehört. Korrigiere die Adresse, wenn der alte Miniserver noch in Betrieb ist. Hast du die Hardware ausgetauscht, behalte diesen Eintrag: Er bietet eine Reparatur für einen ausgetauschten Miniserver an, die ihn auf das neue Gerät umstellt. | Na této adrese odpověděl jiný Miniserver: není to ten, ke kterému patří tato položka. Pokud je starý Miniserver stále v provozu, opravte adresu. Pokud jste hardware vyměnili, ponechte tuto položku: nabídne opravu pro vyměněný Miniserver, která ji přesune na nové zařízení. |
| `config.step.reconfigure.description` | Change the address or the encryption of the connection. The Miniserver at the new address must be the same one; if a different Miniserver answers, the flow stops and nothing changes. A replaced Miniserver is taken over through its repair card instead. | Wijzig het adres of de versleuteling van de verbinding. De Miniserver op het nieuwe adres moet dezelfde zijn: als een andere Miniserver antwoordt, stopt het proces en verandert er niets. Een vervangen Miniserver neem je in plaats daarvan over via de reparatie die dit item daarvoor aanbiedt. | Ändere die Adresse oder die Verschlüsselung der Verbindung. Der Miniserver unter der neuen Adresse muss derselbe sein: Antwortet ein anderer Miniserver, bricht der Vorgang ab und nichts ändert sich. Einen ausgetauschten Miniserver übernimmst du stattdessen über die Reparatur, die dieser Eintrag dafür anbietet. | Změňte adresu nebo šifrování připojení. Miniserver na nové adrese musí být tentýž: pokud odpoví jiný Miniserver, průvodce se ukončí a nic se nezmění. Vyměněný Miniserver místo toho převezmete přes opravu, kterou k tomu tato položka nabízí. |

### Review of the reconfigure description (P.2 agent translations)

| Lang | Was | Changed because |
|---|---|---|
| nl | "… stopt de flow …", "via zijn herstelkaart" | "flow" is developer jargon in Dutch UI text; *herstelkaart* is not the term the tree uses for a repair (*reparatie*, `c4_finish.json`). |
| de | "Adresse oder Verschlüsselung der Verbindung ändern." / "über seine Reparaturkarte" | Infinitive where the English and the rest of the de strings address the user (*du*); *Reparaturkarte* aligned with *Reparatur*. |
| cs | "přes jeho kartu opravy" | Aligned with *oprava* as a repair; "card" is not a Czech HA UI term. |

### Identical-to-English values left as they are

The sweep (`translations/<lang>.json` value == `en.json` value) leaves only
labels that are the correct word in the target language as well: `Host`,
`Port`, `flow_title` (`Miniserver {serial} ({host})`), `Online`, `Offline`,
`OK`, `Info`, `Alarm`, `Auto`, `Turbo`, `LAN`, `Miniserver`, nl `Camera`,
`Open`, `Dummy`, de `Link`, `Position`, `Text`, cs `Stop`, `Text`. No real
sentence remains in English.

## The "none" placeholder (backlog item) — not done, see Q1

Where it is rendered: `NONE_TEXT = "none"`
(`custom_components/loxone_miniserver/takeover/__init__.py:122`) fills the
`{findings}`, `{dropped_options}`, `{dropped_groups}`, `{not_continued}` and
`{not_moved}` placeholders of `issues.takeover_review` when a list is empty
(`takeover/scanner.py:442, 910, 1038-1042, 1069, 1071`;
`takeover/adopt.py:253, 255, 308, 309`). It is a Python literal, not a
translation key, and `adopt.py:914` also **persists** it in the entry's
takeover record (`TAKEOVER_KEY_DROPPED_OPTIONS`), which `scanner.py:1070-1071`
reads back and shows. The scanner already has the plumbing for translated
pieces (`_async_report_texts`, `_t` → `common.takeover_review_*`,
`scanner.py:789-803, 1124-1131`).

So no strings-only change can translate it: it needs Python in two modules,
a read-side fallback for records that already store `"none"`, and test
updates (tests assert `== 'none'` in `tests/takeover/test_scanner.py`,
`test_adopt.py`, `test_e2e.py`, `test_repairs_guards.py`). The brief limits
this package to the source strings and the docs-writer role does not edit
Python, hence Q1. Proposed text, ready to drop in as
`common.takeover_review_none`: en *none*, nl *geen*, de *keine*, cs *žádné*.

## Needs a native reader

- nl `issues.miniserver_replaced.title`: "Er antwoordde een andere Miniserver dan die van dit item" — a literal "… dan die waar dit item bij hoort" is heavier; the owner may prefer it.
- nl/de/cs `entry_not_found`: "re-key" rendered as *overzetten* / *umstellen* / *převést* (move over), not a literal "re-key".
- de title: the "als der, zu dem …" comparison is grammatical but long; "Ein anderer Miniserver als der dieses Eintrags hat geantwortet" is an alternative.
- cs `already_configured`: *přenastavte* matches `value_links.json` ("Přenastavit"); HA cs core sometimes uses *překonfigurovat*.
- nl: the takeover review (already reviewed, not touched) calls an area *gebied* while every other nl string, including these, uses *ruimte* (HA nl "Ruimtes"). Worth aligning in a later round.

## Gates (run in this session)

Run after the string edits; the CHANGELOG line and this report were added
afterwards (text only, no effect on the suite), and prek ran after them.

```text
$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date
$ uv run --frozen pytest -q -p no:cacheprovider
472 snapshots passed.
2169 passed, 7 skipped, 7 warnings in 422.95s (0:07:02)
$ uv run --frozen prek run --all-files
check yaml / json / toml / symlinks / large files / private key ....... Passed
fix end of files / trim trailing whitespace ........................... Passed
ruff check / ruff format / gitleaks / mypy --strict ................... Passed
protected files / aioloxone uv source / guard parity .................. Passed
agent files in sync / agent files meta test ........................... Passed
pytest (fast subset, no network) ...................................... Passed
```

Not run: `gen_supported --check`, `gen_compat --check` (no control or
compatibility data touched; prek's fast subset covers the generated-file
tests).

## Questions

**Q1 — the untranslated "none" placeholder.** It is a Python constant persisted
in entry data, not a string, so the brief's "edit only the source strings"
cannot fix it.

- **A. Separate int-builder package (recommended).** Add
  `common.takeover_review_none` (en/nl/de/cs above), render it through `_t`
  at display time in `scanner.py`/`adopt.py`, store an empty string instead of
  `"none"` and treat a stored `"none"` as empty on read; update the four test
  files and prove non-vacuity. Cost: one small builder package plus review.
- **B. Let this docs-writer package make that Python change.** Same work, but
  outside the role's scope and the brief's file limit.
- **C. Leave it.** English "none" keeps appearing in nl/de/cs review issues.
