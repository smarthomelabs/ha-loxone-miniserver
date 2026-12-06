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

## T.2b — fix round for the Codex review (FIX FIRST, items 1–9)

Review: `~/github/wt/P.0/reports/T.2-review.md`. The orchestrator answered
Q1 above with option B: this package makes the Python change for "none".

### Item 1: "none" in the owner's language

- New runtime text `common.takeover_review_none` (en *none*, nl *geen*,
  de *keine*, cs *žádné*), in `strings/<lang>/takeover.json`.
- The scanner renders it for all five empty placeholders
  (`takeover/scanner.py:442, 910, 1038-1042`, helper `_none` at `:1139`,
  `async_render_none` at `:1129`). The C.3 writer in `adopt.py` is now
  `_async_create_review_issue` (`adopt.py:279`) and fills `dropped_options`,
  `not_continued` and `not_moved` from `async_render_none` (`:301-310`).
- New records store an empty dropped-options text, not a language-bound word
  (`adopt.py` `_dropped_options` returns `""`).
- Old records: `NONE_TEXT` became `LEGACY_NONE_TEXT` (`takeover/__init__.py:126`).
  The scanner reads a stored `"none"` as empty and shows the translated word
  (`scanner.py:1076`). The stored record is never rewritten.
- Test: `tests/takeover/test_scanner.py:1197`
  `test_an_empty_review_list_reads_none_in_the_owners_language_also_from_an_old_record`
  (Dutch hass; asserts the stored `""`, the scanner rebuild, the adopt writer
  directly, and an old record holding `"none"` that renders *geen* and stays
  `"none"`). Existing English assertions (`== "none"`) still hold: en renders
  the en string.
- The German review digest in
  `test_the_review_surface_renders_the_pinned_digest_in_english_and_german`
  was re-pinned (`999923e8…` → `e3ed5a92…`). Proof that nothing else moved:
  mapping the three `keine` placeholders back to `none` reproduced
  `999923e8cda1368f3130a3a90f7f0a51a1d6d92ed2c673e8cc71518d99658b92` exactly
  (one-off debug run, reverted). English digest unchanged.

Non-vacuity (each defect reintroduced by hand, the new test run, file restored
and `cmp`-checked):

| Defect | Result |
|---|---|
| D1 scanner shows a stored `"none"` verbatim | `AssertionError: dropped_options` / `assert 'none' == 'geen'` |
| D2 scanner `_none` returns English | `AssertionError: findings` / `assert 'none' == 'geen'` |
| D3 adopt stores `"none"` again | `assert 'none' == ''` |
| D4 adopt writer uses English `none` | `assert 'none' == 'geen'` (a first version of the test passed here because the scanner overwrites the adopt issue at once; the test now calls the adopt writer directly) |
| clean | `1 passed` |

### Items 2–9: texts

The review's proposed text is used unless listed here.

Deviations:

- Item 2, confirm description. The review's nl "Voer het wachtwoord in van het
  account {username} op de nieuwe Miniserver" and cs "Zadejte heslo k účtu
  {username} na novém Miniserveru" can still attach "op/na de nieuwe
  Miniserver" to the verb, the ambiguity the item is about. Now: nl "Voer in
  dit formulier het wachtwoord in van het account {username} van de nieuwe
  Miniserver", de "Gib in diesem Formular das Passwort ein, das zum
  Benutzerkonto {username} auf dem neuen Miniserver gehört", cs "Do tohoto
  formuláře zadejte heslo k účtu {username} nového Miniserveru" (genitive binds
  to the account). "In this form" says the password goes into Home Assistant.
- Item 3, reconfigure. de "übernimm das neue Gerät" → "übernimm den neuen
  Miniserver", cs "převezměte nový" → "převezměte nový Miniserver": the item asks
  to name the new Miniserver as the destination.
- Item 8: backticks around `device` and `entity_id` kept as proposed (style
  guide §7: code in backticks), although the English source has none.

Beyond the review, same rule as items 7 and 9:

- nl "gebied" for a Home Assistant area also stood in `options.json` (areas
  step title, menu, field, field description, step description) and in three
  action descriptions (`disable_sun_automation`, `enable_sun_automation`,
  `quick_shade`). All now *ruimte*; where a Loxone room shares the sentence the
  Home Assistant side is named (style guide §7, "say which side you mean").
  `health.json` *startgebied* is not an area and is unchanged.
- nl `issues.firmware_unsupported.description` had the same implicit "Werk hem
  bij" as item 7: now "Werk de firmware bij".
- `CHANGELOG.md` Unreleased: one Fixed entry for the localised "none", the nl
  area term and the clearer password text.

Not changed, for the owner: the English confirm description ("Enter the
password of user {username} on that device: …") has the same ambiguity item 2
fixed in nl/de/cs. Not in this brief (English text), worth a one-line change.

### Needs a native reader (T.2b)

- nl options field "Als dit uit staat, komen apparaten alleen in ruimtes die al
  in Home Assistant bestaan" (rewritten, not from the review).
- cs "nového Miniserveru" genitive after "účtu {username}": correct, slightly
  formal.
- de "Reparatur für den Miniserver-Wechsel" (review text, kept).

### Changed strings (generated catalogs, every key that changed in T.2b)

| Key | English | nl | de | cs |
|---|---|---|---|---|
| `common.takeover_review_none` | none | geen | keine | žádné |
| `config.step.reconfigure.description` | Change the address or the encryption of the connection. The Miniserver at the new address must be the same one; if a different Miniserver answers, the flow stops and nothing changes. A replaced Miniserver is taken over through its repair card instead. | Wijzig het adres of de versleuteling van de verbinding. Op het nieuwe adres moet dezelfde Miniserver antwoorden. Als een andere Miniserver antwoordt, stopt het proces en verandert er niets. Heb je de Miniserver vervangen? Neem de nieuwe Miniserver over via de reparatie bij dit item. | Ändere die Adresse oder die Verschlüsselung der Verbindung. Unter der neuen Adresse muss derselbe Miniserver antworten. Antwortet ein anderer Miniserver, wird der Vorgang abgebrochen und es ändert sich nichts. Wenn du den Miniserver ausgetauscht hast, übernimm den neuen Miniserver über die Reparatur zu diesem Eintrag. | Změňte adresu nebo šifrování připojení. Na nové adrese musí odpovědět stejný Miniserver jako dosud. Pokud odpoví jiný Miniserver, průvodce se ukončí a nic se nezmění. Pokud jste Miniserver vyměnili, převezměte nový Miniserver pomocí opravy u této položky. |
| `issues.miniserver_replaced.fix_flow.step.confirm.description` | The Miniserver answering at this entry's address reports serial {new_serial} instead of {old_serial}. Enter the password of user {username} on that device: Home Assistant verifies it before anything changes, then moves the entry's identity to the new serial — entity ids, history, areas and value links stay. | De Miniserver die op het adres van dit item antwoordt, meldt serienummer {new_serial} in plaats van {old_serial}. Voer in dit formulier het wachtwoord in van het account {username} van de nieuwe Miniserver. Home Assistant controleert dit wachtwoord voordat er iets verandert. Daarna koppelt Home Assistant de identiteit van dit item aan het nieuwe serienummer. Entiteit-ids, geschiedenis, ruimtes en waardekoppelingen blijven behouden. | Der Miniserver, der unter der Adresse dieses Eintrags antwortet, meldet die Seriennummer {new_serial} statt {old_serial}. Gib in diesem Formular das Passwort ein, das zum Benutzerkonto {username} auf dem neuen Miniserver gehört. Home Assistant prüft das Passwort, bevor sich etwas ändert. Danach überträgt Home Assistant die Identität des Eintrags auf die neue Seriennummer. Entitäts-IDs, Verlauf, Bereiche und Werteverknüpfungen bleiben erhalten. | Miniserver, který odpovídá na adrese této položky, hlásí sériové číslo {new_serial} místo {old_serial}. Do tohoto formuláře zadejte heslo k účtu {username} nového Miniserveru. Home Assistant heslo ověří, než provede jakékoli změny. Poté přenese identitu položky na nové sériové číslo. ID entit, historie, oblasti a propojení hodnot zůstanou zachovány. |
| `config.abort.unique_id_mismatch` | A different Miniserver answered at that address: it is not the one this entry belongs to. Fix the address if the old Miniserver is still in service. If you replaced the hardware, keep this entry: it will offer a Miniserver replaced repair that moves it to the new device. | Op dat adres antwoordde een andere Miniserver dan degene die bij dit item hoort. Corrigeer het adres als de oude Miniserver nog in gebruik is. Heb je de hardware vervangen? Behoud dit item. Bij dit item verschijnt een reparatie waarmee je het item kunt overzetten naar het nieuwe apparaat. | Der Miniserver, der unter dieser Adresse geantwortet hat, gehört nicht zu diesem Eintrag. Korrigiere die Adresse, wenn der alte Miniserver noch in Betrieb ist. Wenn du die Hardware ausgetauscht hast, behalte diesen Eintrag. Für diesen Eintrag wird eine Reparatur angeboten. Damit stellst du den Eintrag auf das neue Gerät um. | Na této adrese odpověděl jiný Miniserver než ten, ke kterému patří tato položka. Pokud je starý Miniserver stále v provozu, opravte adresu. Pokud jste hardware vyměnili, ponechte tuto položku. U položky se zobrazí oprava. Pomocí této opravy převedete položku na nové zařízení. |
| `exceptions.miniserver_replaced.message` | A different Miniserver answered at this entry's address. Use the Miniserver replaced repair offered on this entry to move it onto the new device. | Op het adres van dit item antwoordde een andere Miniserver. Bij dit item staat een reparatie voor de vervanging van de Miniserver. Gebruik die om het item over te zetten naar het nieuwe apparaat. | Unter der Adresse dieses Eintrags hat ein anderer Miniserver geantwortet. Verwende die Reparatur für den Miniserver-Wechsel, die für diesen Eintrag angeboten wird. Damit stellst du den Eintrag auf das neue Gerät um. | Na adrese této položky odpověděl jiný Miniserver. U položky je k dispozici oprava po výměně Miniserveru. Pomocí této opravy převeďte položku na nové zařízení. |
| `issues.miniserver_replaced.title` | A different Miniserver answered than this entry belongs to ({entry_id}) | De Miniserver die antwoordde, hoort niet bij dit item ({entry_id}) | Der Miniserver, der geantwortet hat, gehört nicht zu diesem Eintrag ({entry_id}) | Odpověděl jiný Miniserver než ten, ke kterému patří tato položka ({entry_id}) |
| `issues.miniserver_replaced.fix_flow.error.cannot_connect` | Could not reach a Miniserver at the entry's address. Check the device and the address; nothing was changed. | Er kon geen verbinding worden gemaakt met een Miniserver op het adres van dit item. Controleer het apparaat en het adres. Er is niets gewijzigd. | Unter der Adresse des Eintrags war kein Miniserver erreichbar. Prüfe das Gerät und die Adresse; es wurde nichts geändert. | Na adrese této položky se nepodařilo připojit k žádnému Miniserveru. Zkontrolujte zařízení a adresu. Nic se nezměnilo. |
| `config.error.firmware_unsupported` | The Miniserver runs firmware older than {minimum_firmware}, which this integration does not support. Update it with Loxone Config first. | De Miniserver draait firmware die ouder is dan {minimum_firmware}. Deze integratie ondersteunt die firmware niet. Werk de firmware eerst bij met Loxone Config. | Der Miniserver läuft mit einer älteren Firmware als {minimum_firmware}, die diese Integration nicht unterstützt. Aktualisiere sie zuerst mit Loxone Config. | Miniserver má firmware starší než {minimum_firmware}, který tato integrace nepodporuje. Nejdříve jej aktualizujte pomocí Loxone Configu. |
| `issues.miniserver_replaced.fix_flow.error.firmware_unsupported` | The Miniserver runs firmware older than {minimum_firmware}, which this integration does not support. Update it with Loxone Config first. | De Miniserver draait firmware die ouder is dan {minimum_firmware}. Deze integratie ondersteunt die firmware niet. Werk de firmware eerst bij met Loxone Config. | Der Miniserver läuft mit einer älteren Firmware als {minimum_firmware}, die diese Integration nicht unterstützt. Aktualisiere sie zuerst mit Loxone Config. | Miniserver má firmware starší než {minimum_firmware}, který tato integrace nepodporuje. Nejdříve jej aktualizujte pomocí Loxone Configu. |
| `issues.firmware_unsupported.description` | This Miniserver refuses connections because its firmware is below the supported minimum of 10.2. Update it with Loxone Config, then reload this integration entry.<br><br>Entry: `{entry_id}` | Deze Miniserver wijst verbindingen af omdat zijn firmware onder het ondersteunde minimum van 10.2 ligt. Werk de firmware bij met Loxone Config en herlaad dit integratie-item.<br><br>Item: `{entry_id}` | Dieser Miniserver verweigert Verbindungen, weil seine Firmware unter dem unterstützten Minimum von 10.2 liegt. Aktualisiere sie mit Loxone Config und lade diesen Integrations-Eintrag neu.<br><br>Eintrag: `{entry_id}` | Tento Miniserver odmítá spojení, protože jeho firmware je pod podporovaným minimem 10.2. Aktualizujte jej pomocí Loxone Configu a znovu načtěte tuto položku integrace.<br><br>Položka: `{entry_id}` |
| `config.error.user_disabled` | This Miniserver user is disabled or has expired. Enable it in Loxone Config, then try again. | Deze Miniserver-gebruiker is uitgeschakeld of verlopen. Schakel hem in Loxone Config in en probeer het opnieuw. | Dieser Miniserver-Benutzer ist deaktiviert oder abgelaufen. Aktiviere ihn in Loxone Config und versuche es erneut. | Tento uživatelský účet na Miniserveru je zakázán nebo mu vypršela platnost. Povolte jej v Loxone Configu a zkuste to znovu. |
| `issues.miniserver_replaced.fix_flow.error.user_disabled` | This Miniserver user is disabled or has expired. Enable it in Loxone Config, then try again. | Deze Miniserver-gebruiker is uitgeschakeld of verlopen. Schakel hem in Loxone Config in en probeer het opnieuw. | Dieser Miniserver-Benutzer ist deaktiviert oder abgelaufen. Aktiviere ihn in Loxone Config und versuche es erneut. | Tento uživatelský účet na Miniserveru je zakázán nebo mu vypršela platnost. Povolte jej v Loxone Configu a zkuste to znovu. |
| `services.send_command.fields.device.description` | Deprecated spelling kept during the deprecation period; the legacy device field named an entity of the old integration, so an entity id is accepted here. Its use raises a repair pointing at entity_id. | Deze verouderde veldnaam blijft beschikbaar tijdens de uitfaseringsperiode. Het veld `device` verwees naar een entiteit van de oude integratie. Daarom kun je hier een entiteit-id opgeven. Gebruik van dit veld leidt tot een reparatiemelding die naar `entity_id` verwijst. | Veraltete Schreibweise, während der Veraltensfrist beibehalten; das alte Feld device nannte eine Entität der alten Integration, daher wird hier eine Entitäts-ID akzeptiert. Seine Nutzung erzeugt eine Reparaturmeldung, die auf entity_id verweist. | Tento zastaralý název je k dispozici po dobu postupného ukončování podpory. Pole `device` odkazovalo na entitu staré integrace. Proto zde můžete zadat ID entity. Při použití tohoto pole se zobrazí oprava s odkazem na `entity_id`. |
| `services.send_secured_command.fields.device.description` | Deprecated spelling kept during the deprecation period; the legacy device field named an entity of the old integration, so an entity id is accepted here. Its use raises a repair pointing at entity_id. | Deze verouderde veldnaam blijft beschikbaar tijdens de uitfaseringsperiode. Het veld `device` verwees naar een entiteit van de oude integratie. Daarom kun je hier een entiteit-id opgeven. Gebruik van dit veld leidt tot een reparatiemelding die naar `entity_id` verwijst. | Veraltete Schreibweise, während der Veraltensfrist beibehalten; das alte Feld device nannte eine Entität der alten Integration, daher wird hier eine Entitäts-ID akzeptiert. Seine Nutzung erzeugt eine Reparaturmeldung, die auf entity_id verweist. | Tento zastaralý název je k dispozici po dobu postupného ukončování podpory. Pole `device` odkazovalo na entitu staré integrace. Proto zde můžete zadat ID entity. Při použití tohoto pole se zobrazí oprava s odkazem na `entity_id`. |
| `common.takeover_review_advice_group` | The new integration creates no automatic groups: the Loxone room is the device's area, and an area or a group you make yourself replaces the saved view. | De nieuwe integratie maakt geen automatische groepen aan. De Loxone-ruimte wordt de ruimte van het apparaat in Home Assistant. Een ruimte of een zelfgemaakte groep vervangt de opgeslagen weergave. | Die neue Integration legt keine automatischen Gruppen an: der Loxone-Raum ist der Bereich des Geräts, und ein Bereich oder eine von dir selbst angelegte Gruppe ersetzt die gespeicherte Ansicht. | Nová integrace nevytváří automatické skupiny: místnost Loxone je oblastí zařízení, a oblast nebo skupina, kterou vytvoříte sami, nahrazuje uložený pohled. |
| `common.takeover_review_group_area` | {group} (area: {area}) | {group} (ruimte: {area}) | {group} (Bereich: {area}) | {group} (oblast: {area}) |
| `common.takeover_review_services_loxone_sync_areas` | rooms become areas automatically; the entry's options say whether to create them | Loxone-ruimtes worden automatisch ruimtes in Home Assistant als de opties van dit item dat aangeven | Räume werden automatisch zu Bereichen; die Optionen des Eintrags sagen, ob sie angelegt werden sollen | místnosti se automaticky stávají oblastmi; volby položky říkají, zda se mají vytvářet |
| `issues.takeover_review.fix_flow.step.takeover_review.description` | Fix the items in the automation and script editors, then choose Submit: the list is rebuilt from your current automations and scripts, Submit accepts the "not continued" records and the dropped groups while the scan list is empty, and this report closes when every list on it runs empty. Items still on the scan list are decided by the scan alone: fix them and Submit again.<br><br>This entry took over your previous Loxone configuration; every moved entity kept its entity id, and its history continues unless it is listed below as having changed type or stayed behind. What still needs doing, rebuilt whenever the automations or scripts reload:<br><br>{findings}<br><br>- Options the takeover did not carry over (they are replaced or retired): {dropped_options}.<br>- Records the new integration does not continue (they were kept, not deleted; the reason for each is listed): {not_continued}.<br>- Records the takeover could not move - these are not retried automatically: they stay linked to the old Loxone entry, and removing that entry removes them while the control itself keeps being served by a fresh record of the new integration - or fresh records it had to remove so the taken-over ones could continue (what you lose is only the duplicate, never the history): {not_moved}.<br>- The automatic groups the takeover dropped (it creates none: the Loxone room is the device's area; the area is named when all member devices of a group share one): {dropped_groups}.<br><br>While this entry's legacy compatibility option is on, the old service names keep answering and the old loxone events replay; the integration never switches them off by itself: one Home Assistant minor release after this takeover a repair issue asks you to rename them, and only a later integration release removes them. Fix the lists above while that warning period still covers you. Nothing outside these lists was removed. | Herstel de punten in de automatiserings- en scripteditors en kies dan Verzenden: de lijst wordt opgebouwd uit je huidige automatiseringen en scripts, Verzenden accepteert de "niet voortgezette" records en de weggevallen groepen zolang de scanlijst leeg is, en dit rapport sluit als elke lijst erop leeg loopt. Punten die nog op de scanlijst staan worden alleen door de scan beslist: herstel ze en kies opnieuw Verzenden.<br><br>Dit item heeft je vorige Loxone-configuratie overgenomen; elke verplaatste entiteit behield haar entiteit-id, en haar geschiedenis gaat door tenzij ze hieronder staat vermeld als van type veranderd of achtergebleven. Wat er nog te doen is, opnieuw opgebouwd telkens als de automatiseringen of scripts herladen worden:<br><br>{findings}<br><br>- Opties die de overname niet heeft overgenomen (ze zijn vervangen of uitgefaseerd): {dropped_options}.<br>- Records die de nieuwe integratie niet voortzet (ze zijn behouden, niet verwijderd; de reden van elk wordt vermeld): {not_continued}.<br>- Records die de overname niet kon verplaatsen - deze worden niet automatisch opnieuw geprobeerd: ze blijven aan het oude Loxone-item gekoppeld, en als je dat item verwijdert, worden ze mee verwijderd, terwijl de aansturing zelf bediend blijft door een nieuw record van de nieuwe integratie - of nieuwe records die ze moest verwijderen zodat de overgenomen verder konden (wat je verliest is alleen het duplicaat, nooit de geschiedenis): {not_moved}.<br>- Automatische groepen die de overname niet meeneemt. De overname maakt geen groepen aan. De Loxone-ruimte wordt de ruimte van het apparaat in Home Assistant. De ruimte wordt genoemd als alle apparaten in een groep dezelfde ruimte delen: {dropped_groups}.<br><br>Terwijl de optie terugwaartse compatibiliteit van dit item aan staat, blijven de oude servicenamen antwoorden en worden de oude loxone-events nagespeeld; de integratie zet ze nooit zelf uit: één Home Assistant-minorversie na deze overname vraagt een melding onder Reparaties je om ze te hernoemen, en pas een latere integratieversie verwijdert ze. Werk de lijsten hierboven af zolang die waarschuwingsperiode je nog dekt. Buiten deze lijsten is er niets verwijderd. | Behebe die Punkte in den Automatisierungs- und Skript-Editoren und wähle dann Absenden: Die Liste wird aus deinen aktuellen Automatisierungen und Skripten neu aufgebaut, Absenden akzeptiert die „nicht fortgeführten“ Datensätze und die aufgelösten Gruppen, solange die Scanliste leer ist, und dieser Bericht schließt, wenn jede Liste auf ihm leer läuft. Punkte, die noch auf der Scanliste stehen, entscheidet allein der Scan: behebe sie und wähle erneut Absenden.<br><br>Dieser Eintrag hat deine bisherige Loxone-Konfiguration übernommen; jede verschobene Entität behielt ihre Entitäts-ID, und ihr Verlauf setzt sich fort, außer sie ist unten als typgeändert oder zurückgelassen aufgeführt. Was noch zu tun ist, jedes Mal neu aufgebaut, wenn die Automatisierungen oder Skripte neu geladen werden:<br><br>{findings}<br><br>- Optionen, die die Übernahme nicht übernahm (sie sind ersetzt oder entfallen): {dropped_options}.<br>- Datensätze, die die neue Integration nicht fortführt (sie wurden behalten, nicht gelöscht; der Grund ist je angegeben): {not_continued}.<br>- Datensätze, die die Übernahme nicht verschieben konnte - für diese gibt es keinen automatischen neuen Versuch: sie bleiben mit dem alten Loxone-Eintrag verknüpft, und wenn du ihn entfernst, werden sie mit entfernt, während die Steuerung selbst weiter von einem neuen Datensatz der neuen Integration bedient wird - oder neue Datensätze, die sie entfernen musste, damit die übernommenen weiterlaufen konnten (was du verlierst, ist nur das Duplikat, nie der Verlauf): {not_moved}.<br>- Die automatischen Gruppen, die die Übernahme auflöste (sie legt keine an: der Loxone-Raum ist der Bereich des Geräts; der Bereich wird benannt, wenn alle Geräte einer Gruppe einen teilen): {dropped_groups}.<br><br>Während die Option zur Kompatibilität mit der alten Integration dieses Eintrags an ist, antworten die alten Dienstnamen weiterhin, und die alten loxone-Ereignisse werden nachgespielt; die Integration schaltet sie nie selbst ab: Eine Home-Assistant-Minor-Version nach dieser Übernahme fordert dich ein Reparaturhinweis auf, sie umzubenennen, und erst eine spätere Integrationsversion entfernt sie. Arbeite die Listen oben ab, solange diese Warnfrist dich noch deckt. Außerhalb dieser Listen wurde nichts entfernt. | Opravte položky v editorech automatizací a skriptů a pak zvolte Odeslat: seznam se sestaví z vašich aktuálních automatizací a skriptů, Odeslat přijme záznamy „nepokračované“ a zrušené skupiny, dokud je seznam skenu prázdný, a tato zpráva se zavře, jakmile se každý seznam v ní vyprázdní. O položkách, které jsou stále na seznamu skenu, rozhoduje pouze sken: opravte je a zvolte Odeslat znovu.<br><br>Tato položka převzala vaši předchozí konfiguraci Loxone; každá přesunutá entita si ponechala své ID entity, a její historie pokračuje, pokud níže není uvedena jako entita se změněným typem nebo jako entita, která zůstala pozadu. Co ještě je třeba udělat, znovu sestaveno pokaždé, když se automatizace nebo skripty znovu načtou:<br><br>{findings}<br><br>- Volby, které převzetí nepřevzalo (jsou nahrazeny nebo vyřazeny): {dropped_options}.<br>- Záznamy, v nichž nová integrace nepokračuje (byly ponechány, ne smazány; důvod každého je uveden): {not_continued}.<br>- Záznamy, které převzetí nemohlo přesunout - u nich se přesun automaticky neopakuje: zůstávají propojeny se starou položkou Loxone, a odstraněním této položky se odstraní i ony, zatímco sám prvek zůstává obsluhován novým záznamem nové integrace - nebo nové záznamy, které muselo odstranit, aby převzaté mohly pokračovat (co ztrácíte, je pouze duplikát, nikdy historie): {not_moved}.<br>- Automatické skupiny, které převzetí zrušilo (nevytváří žádné: místnost Loxone je oblastí zařízení; oblast je pojmenována, když všechna zařízení skupiny sdílejí jednu): {dropped_groups}.<br><br>Zatímco je volba zpětné kompatibility této položky zapnuta, staré názvy služeb stále odpovídají a staré události loxone se přehrávají; integrace je nikdy sama nevypne: jedno vedlejší vydání Home Assistantu po tomto převzetí vás oprava v sekci Opravy vyzve k jejich přejmenování, a teprve pozdější vydání integrace je odstraní. Opravte seznamy nahoře, dokud vás toto varovné období ještě kryje. Mimo tyto seznamy nic odstraněno nebylo. |
| `options.step.areas.title` | Areas | Ruimtes | Bereiche | Oblasti |
| `options.step.areas.description` | Devices follow their Loxone room into the matching Home Assistant area until you move them yourself. | Apparaten volgen hun Loxone-ruimte naar de bijbehorende ruimte in Home Assistant totdat je ze zelf verplaatst. | Geräte folgen ihrem Loxone-Raum in den passenden Home-Assistant-Bereich, bis du sie selbst verschiebst. | Zařízení následují svou místnost Loxone do odpovídající oblasti Home Assistant, dokud je nepřesunete sami. |
| `options.step.areas.data.create_areas` | Create missing areas | Ontbrekende ruimtes aanmaken | Fehlende Bereiche anlegen | Vytvářet chybějící oblasti |
| `options.step.areas.data_description.create_areas` | Create a Home Assistant area for a Loxone room that has none. When this is off, devices only join areas that already exist. | Maak in Home Assistant een ruimte aan voor elke Loxone-ruimte die er nog geen heeft. Als dit uit staat, komen apparaten alleen in ruimtes die al in Home Assistant bestaan. | Einen Home-Assistant-Bereich für einen Loxone-Raum anlegen, der noch keinen hat. Wenn dies aus ist, treten Geräte nur Bereichen bei, die bereits existieren. | Vytvořit oblast Home Assistant pro místnost Loxone, která žádnou oblast nemá. Když je toto vypnuto, zařízení se připojují pouze k oblastem, které již existují. |
| `options.step.init.menu_options.areas` | Areas | Ruimtes | Bereiche | Oblasti |
| `services.disable_sun_automation.description` | Switches the Jalousie's sun automation off. The shown state follows what the Miniserver reports back. A named cover without the automatic is refused; covers the action cannot do are skipped silently when they only came with an area, a device or 'all'. | Schakelt de zonautomatisering van de jaloezieën uit. De getoonde toestand volgt wat de Miniserver terugmeldt. Een benoemde jaloezie zonder de automatisering wordt geweigerd; jaloezieën die de actie niet kunnen, worden stilzwijgend overgeslagen als ze alleen met een ruimte, een apparaat of 'all' meekwamen. | Schaltet die Sonnenautomatik der Jalousie aus. Der angezeigte Zustand folgt dem, was der Miniserver zurückmeldet. Ein benannter Behang ohne die Automatik wird abgelehnt; Behänge, die die Aktion nicht unterstützen, werden stillschweigend übersprungen, wenn sie nur mit einem Bereich, einem Gerät oder 'all' kamen. | Vypne sluneční automatiku žaluzie. Zobrazený stav sleduje, co Miniserver vrátí. Pojmenovaný clonící prvek bez automatizace je odmítnut; prvky, které akce nedokáže, se tiše přeskočí, přišly-li pouze s oblastí, zařízením nebo 'all'. |
| `services.enable_sun_automation.description` | Switches the Jalousie's sun automation on. The shown state follows what the Miniserver reports back. A named cover without the automatic is refused; covers the action cannot do are skipped silently when they only came with an area, a device or 'all'. | Schakelt de zonautomatisering van de jaloezieën in. De getoonde toestand volgt wat de Miniserver terugmeldt. Een benoemde jaloezie zonder de automatisering wordt geweigerd; jaloezieën die de actie niet kunnen, worden stilzwijgend overgeslagen als ze alleen met een ruimte, een apparaat of 'all' meekwamen. | Schaltet die Sonnenautomatik der Jalousie ein. Der angezeigte Zustand folgt dem, was der Miniserver zurückmeldet. Ein benannter Behang ohne die Automatik wird abgelehnt; Behänge, die die Aktion nicht unterstützen, werden stillschweigend übersprungen, wenn sie nur mit einem Bereich, einem Gerät oder 'all' kamen. | Zapne sluneční automatiku žaluzie. Zobrazený stav sleduje, co Miniserver vrátí. Pojmenovaný clonící prvek bez automatizace je odmítnut; prvky, které akce nedokáže, se tiše přeskočí, přišly-li pouze s oblastí, zařízením nebo 'all'. |
| `services.quick_shade.description` | Moves the blind once to its shade position, blinds with slats only. A named cover that cannot do it is refused with an error that says why; covers that only came with an area, a device or 'all' are skipped silently. | Beweegt de jaloezie één keer naar haar schaduwpositie, alleen jaloezieën met lamellen. Een benoemde jaloezie die dat niet kan, wordt geweigerd met een fout die zegt waarom; jaloezieën die alleen met een ruimte, een apparaat of 'all' meekwamen, worden stilzwijgend overgeslagen. | Fährt die Jalousie einmal in ihre Schattenposition, nur Jalousien mit Lamellen. Ein benannter Behang, der das nicht kann, wird mit einer Fehlermeldung abgelehnt, die den Grund nennt; Behänge, die nur mit einem Bereich, einem Gerät oder 'all' kamen, werden stillschweigend übersprungen. | Přesune žaluzii jednou do stínicí polohy, pouze žaluzie s lamelami. Pojmenovaný prvek, který to nedokáže, se odmítne chybovou hláškou s uvedením důvodu; prvky, které přišly pouze s oblastí, zařízením nebo 'all', se tiše přeskočí. |

### Gates (T.2b, run in this session)

`nl.json` got one more string (`issues.firmware_unsupported.description`)
while the full suite was running; no test pins that nl text, and the strings
check, docs tests, `tests/takeover/test_scanner.py` and prek ran on the final
tree.

```text
$ uv run --frozen pytest -q -p no:cacheprovider        # full suite, with coverage
472 snapshots passed.
2170 passed, 7 skipped, 7 warnings in 431.33s (0:07:11)
$ uv run --frozen python scripts/check_coverage.py
Coverage gate passed for 60 modules.
$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date
$ uv run --frozen python scripts/gen_supported.py --check ; gen_compat.py --check
docs/supported-controls.md is up to date
docs/compatibility.md is current
$ uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/docs tests/test_docs.py tests/test_build_strings.py
41 passed, 1 skipped, 5 warnings in 0.50s
$ uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/takeover/test_scanner.py
53 passed, 5 warnings in 7.28s
$ uv run --frozen prek run --all-files
first run: ruff check Failed (1 fixed: an unneeded PLR0913 noqa on the new test), all else Passed
second run: every hook Passed (check yaml/json/toml ... ruff check, ruff format, gitleaks,
mypy --strict, protected files, guard parity, agent files, pytest fast subset)
```

## T.2c — fix round for the second review (FIX FIRST, items 1–4)

Review: `~/github/wt/P.0/reports/T.2b-review.md`. Items 3 and 4 are text;
items 1 and 2 need code, so this round also touches
`takeover/scanner.py` and two tests. Nothing else moved.

### Item 1: the regression observes the adoption through the flow

`tests/takeover/test_scanner.py:1268`
`test_an_empty_review_list_reads_none_in_the_owners_language_also_from_an_old_record`
no longer calls `adopt._async_create_review_issue` with synthetic values.
Before `_load` it registers a `@callback` on
`issue_registry.EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED`
(`homeassistant/helpers/issue_registry.py:312` fires it with
`action="create"`), copies the placeholders of this entry's review at that
moment, and asserts all five lists on the copy - the first issue the real
setup publishes - then the scan's rebuild and the stored record as before.

The adoption's write stays separable from the scan's: the adoption passes
`not_continued=()` (`takeover/adopt.py:930`) and the rebuild fills that list
from the record (`takeover/scanner.py:1044`), so a "geen" there only comes
from the adoption. A silenced writer leaves the capture empty, or holding the
scan's own `create`, whose `not_continued` reads `switch.intercom_mute:
no_plan_row`. Both branches fail the test (proof below).

### Item 2: no English prose left in a populated line

Four catalog strings replace words the renderer built itself:

| Where | Was | Now |
|---|---|---|
| `scanner._render_line` | `f" at \`{path}\`"` | `common.takeover_review_at_path` |
| `scanner._source_file` | `"entity registry"` | `common.takeover_review_source_registry` |
| `scanner._source_file` | `"Home Assistant groups"` | `common.takeover_review_source_groups` |
| `scanner._yaml_sensor_findings` + `_detail` | `f"loxone YAML {domain} entity"` | `common.takeover_review_yaml_detail` |

`_yaml_sensor_findings` now stores the record's domain alone
(`scanner.py:711`, `detail=record.domain`) and `_detail`
(`scanner.py:1125`) renders the translated sentence around it, so no English
prose is frozen into a finding - a language switch or a re-render after a
restart shows the owner's language. `_source_file` and `_render_line` take
the catalog they already had in reach (`translations`).

Tests:

- `tests/takeover/test_scanner.py:484`
  `test_a_populated_review_line_speaks_the_owners_language`, four params
  (en, nl, de, cs), uses the real `translation` files through
  `async_get_translations` and pins two whole populated lines per language:
  a service finding with an action path (`at`/`bij`/`unter`/`na cestě`) and
  the YAML record without an edit link (the registry and YAML fragments).
- `tests/takeover/test_scanner.py:673` pins the neutral detail
  (`detail == "sensor"` for the `sensor:` leftover), the other half of the
  YAML sentence.
- `tests/test_build_strings.py` `REVIEW_REPORT_TEXTS` carries the four new
  slugs, so `--require-complete` and that test both require them in every
  generated file.

Digest: the German review digest was re-pinned
`e3ed5a92…cf6fbf` -> `bee9f1b0…ce39c`; English is **unchanged**
(`0df2eb1e…5353`), which is the same proof from the other side - the English
fragments were English before and after. Mapping the three German fragments
back to the English words (`unter` -> `at`, `Entitätsregistrierung` ->
`entity registry`, the YAML sentence -> its English words) reproduces
`e3ed5a92fc0f183b1ac0d3f95e4e2150d1c9fa91e8d9f9d7b8847471cbcf6fbf` exactly
(one-off debug run, reverted), so nothing *else* in the German render moved.
The digest test's third spot check now names the path fragment per language.

Still English, and deliberately not in this round: the
`loxone.refresh_token` detail appends `(call fields: …)` / `(no fields)` at
scan time (`scanner.py:633`), before any language is read, because
`scan_config` is a pure walk with no `hass`. Translating it means handing the
catalog to `scan_config` and making `Finding.detail` language-bound. Proposed
for a later package rather than smuggled into this one; every other prose word
in a populated line is translated now.

### Item 3: the reviewer's lighter phrasings, verbatim

- nl `options.step.areas.data_description.create_areas`: "Maak voor een
  Loxone-ruimte zo nodig een bijbehorende ruimte aan in Home Assistant. Staat
  deze optie uit? Dan worden apparaten alleen aan bestaande ruimtes
  toegewezen." (was the two-sentence rewrite listed under T.2b "needs a
  native reader").
- cs `issues.miniserver_replaced.fix_flow.step.confirm.description`: "Zadejte
  do tohoto formuláře heslo k účtu {username}, který je nastavený na novém
  Miniserveru." (replaces the genitive "nového Miniserveru", the second T.2b
  native-reader entry).

### Item 4: the English confirmation names the form and the account

`issues.miniserver_replaced.fix_flow.step.confirm.description` (en): the
serial comparison stays first, then "Enter the password for the account
{username} in this form. Use the account on the new Miniserver.", then the
verification and the identity transfer unchanged. nl, de and cs already said
this since T.2b and are untouched.

### Changed strings (T.2c)

| Key | English | nl | de | cs |
|---|---|---|---|---|
| `common.takeover_review_at_path` (new) | at `{path}` | bij `{path}` | unter `{path}` | na cestě `{path}` |
| `common.takeover_review_source_registry` (new) | entity registry | entiteitenregister | Entitätsregistrierung | registr entit |
| `common.takeover_review_source_groups` (new) | Home Assistant groups | Home Assistant-groepen | Home-Assistant-Gruppen | skupiny Home Assistant |
| `common.takeover_review_yaml_detail` (new) | loxone YAML {domain} entity | Loxone-entiteit van het domein {domain}, ingesteld via YAML | Loxone-Entität der Domäne {domain}, über YAML konfiguriert | Entita Loxone v doméně {domain}, nastavená v YAML |
| `issues.miniserver_replaced.fix_flow.step.confirm.description` (en + cs) | The Miniserver answering at this entry's address reports serial {new_serial} instead of {old_serial}. Enter the password for the account {username} in this form. Use the account on the new Miniserver. Home Assistant verifies it before anything changes, then moves the entry's identity to the new serial — entity ids, history, areas and value links stay. | De Miniserver die op het adres van dit item antwoordt, meldt serienummer {new_serial} in plaats van {old_serial}. Voer in dit formulier het wachtwoord in van het account {username} van de nieuwe Miniserver. Home Assistant controleert dit wachtwoord voordat er iets verandert. Daarna koppelt Home Assistant de identiteit van dit item aan het nieuwe serienummer. Entiteit-ids, geschiedenis, ruimtes en waardekoppelingen blijven behouden. | Der Miniserver, der unter der Adresse dieses Eintrags antwortet, meldet die Seriennummer {new_serial} statt {old_serial}. Gib in diesem Formular das Passwort ein, das zum Benutzerkonto {username} auf dem neuen Miniserver gehört. Home Assistant prüft das Passwort, bevor sich etwas ändert. Danach überträgt Home Assistant die Identität des Eintrags auf die neue Seriennummer. Entitäts-IDs, Verlauf, Bereiche und Werteverknüpfungen bleiben erhalten. | Miniserver, který odpovídá na adrese této položky, hlásí sériové číslo {new_serial} místo {old_serial}. Zadejte do tohoto formuláře heslo k účtu {username}, který je nastavený na novém Miniserveru. Home Assistant heslo ověří, než provede jakékoli změny. Poté přenese identitu položky na nové sériové číslo. ID entit, historie, oblasti a propojení hodnot zůstanou zachovány. |
| `options.step.areas.data_description.create_areas` (nl) | Create a Home Assistant area for a Loxone room that has none. When this is off, devices only join areas that already exist. | Maak voor een Loxone-ruimte zo nodig een bijbehorende ruimte aan in Home Assistant. Staat deze optie uit? Dan worden apparaten alleen aan bestaande ruimtes toegewezen. | Einen Home-Assistant-Bereich für einen Loxone-Raum anlegen, der noch keinen hat. Wenn dies aus ist, treten Geräte nur Bereichen bei, die bereits existieren. | Vytvořit oblast Home Assistant pro místnost Loxone, která žádnou oblast nemá. Když je toto vypnuto, zařízení se připojují pouze k oblastem, které již existují. |

`CHANGELOG.md` Unreleased gains one Fixed entry for the localized line
fragments (the nl and cs text tweaks only reword what that section already
covers).

### Needs a native reader (T.2c)

- nl "Home Assistant-groepen" and de "Home-Assistant-Gruppen": hyphen joined
  like the existing "Home Assistant-ruimte" / "Home-Assistant-Bereich"; cs
  uses the appositive form "skupiny Home Assistant", which the nl and de
  strings do not use. Worth one look by a native reader each.
- The nl area text and the cs form sentence are the reviewer's own words and
  are used verbatim, so the two T.2b entries in that list are closed.

### Non-vacuity (each defect reintroduced by hand, the test run, the file
restored and `cmp`-checked)

The skill's `prove_nonvacuous.sh` runs `uv run pytest` without `--frozen`,
which this brief forbids (AGENTS.md J-3), so the mutations were applied by
hand and the restore verified with `cmp` against a copy:

| Defect | Test | Result |
|---|---|---|
| adoption's `_async_create_review_issue` returns before it publishes | `test_an_empty_review_list_reads_none_in_the_owners_language_also_from_an_old_record` | `AssertionError: not_continued` / `assert 'switch.intercom_mute: no_plan_row' == 'geen'` (the scan's create) |
| `_render_line` builds `" at \`{path}\`"` again | `test_a_populated_review_line_speaks_the_owners_language` | nl fails, en passes: `assert '- … bij `$.actions[0]` …' in [...]` |
| `_source_file` returns `"entity registry"` again | same | nl fails: `(entity registry): Loxone-entiteit van het domein sensor, ingesteld via YAML` |
| `_detail` drops the YAML sentence | same | en/nl/de/cs fail: `… (entity registry): sensor` |
| `_yaml_sensor_findings` stores the English sentence again | `test_scan_lists_every_dependency_of_the_loaded_config` | `assert 'loxone YAML sensor entity' == 'sensor'` |

### Gates (T.2c, run in this session)

```text
$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date
$ uv run --frozen pytest -q -p no:cacheprovider
2174 passed, 7 skipped, 7 warnings in 508.73s (0:08:28)   # on the final tree
472 snapshots passed.
$ uv run --frozen python scripts/check_coverage.py
Coverage gate passed for 60 modules.
$ uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/takeover/test_scanner.py
57 passed, 5 warnings in 8.10s
$ uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/test_build_strings.py tests/docs tests/test_docs.py
41 passed, 1 skipped, 5 warnings in 0.56s
$ uv run --frozen prek run --all-files
every hook Passed on the first run (check yaml/json/toml, symlinks, large files,
private key, end-of-file, trailing whitespace, ruff check, ruff format, gitleaks,
mypy --strict, protected files, J-4 source, guard parity, agent files, agent meta,
pytest fast subset)
```
