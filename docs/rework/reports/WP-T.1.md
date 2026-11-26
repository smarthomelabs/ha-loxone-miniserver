# WP-T.1 — nl, de and cs translation review (report)

Date 2026-11-26, branch `wp/T.1-translation-review`, findings from the Opus review
of main 2026-11-26. Edited only `strings/<lang>/*.json` (English untouched, no key,
placeholder, markdown structure or backtick token changed), then regenerated
`custom_components/loxone_miniserver/translations/{nl,de,cs}.json` with
`scripts/build_strings.py`. Commits: `i18n(nl)`, `i18n(de)`, `i18n(cs)`, this
docs+CHANGELOG commit.

The three retranslated descriptions (`issues.takeover_review.description` in nl,
de, cs) were rebuilt from the full current English text, not patched word by
word; the placeholder set of each was asserted equal to English
(`{findings} {dropped_options} {not_continued} {not_moved} {dropped_groups}`).

## rd_perf / wr_perf (cross-language #4)

`aioloxone/docs/spec/controls/system.md` lists `RdPerf`/`WrPerf` only as
**known child names of the undocumented `/jdev/sys/info` XML** [R live run
2026-10-18 §13; completeness unverified, `LC-A.12-6`]; nothing in the spec,
`src/aioloxone/controls/system.py` or the research calls them a buffer. So the
rule's fallback applies: nl `Leesbuffer/Schrijfbuffer` → `Leesprestatie/
Schrijfprestatie`, de `Lesepuffer/Schreibpuffer` → `Leseleistung/Schreibleistung`
(match English "Read/Write performance"). cs already read `Rychlost čtení/
zápisů` and stays. No owner question: the rule asks for one only in the buffer
case; note only that the English name itself is [O] (undocumented semantics,
counter child), and the translations now match English rather than invent a
buffer.

## Global (every occurrence in the language) replacements

| language | global | values changed | occurrences |
|---|---|---|---|
| nl | `instelling` as *config entry* → `item` (the 6 `instelling`/`instellingen` that mean a setting/option were kept) | 32 | 48 |
| nl | `regelaar` for English *control* → `aansturing` (kept where English says *controller*: `lichtregelaar`; `schuifregelaar` = slider kept) | 3 | 5 |
| nl | `Apparaten en Services` → `Apparaten & diensten` | 2 | 2 |
| nl | `cliënten` → `clients` | 2 | 3 |
| nl | masculine pronouns (Miniserver/gebruiker/ingang/schakelaar/uuid → hij/hem/zijn/haar→zijn) | 15 | 20 |
| de | `Automationen`/`Automations-Editor`/`Geräte-Automationen` → `Automatisierungen`/`Automatisierungs-Editor`/`Geräte-Automatisierungen` (+ `Automations-Traces` → `Automatisierungs-Traces`) | 12 | 18 |
| de | `Einreichen/einreichen` → `Absenden/absenden` | 4 | 6 |
| de | `Kompatibilität zur alten Version` → `Kompatibilität mit der alten Integration` (exact phrase; 2 further `mit der alten Version …` label references aligned) | 3 + 2 | 5 |
| cs | `automatizace slunce` → `sluneční automatika` (declined per case) | 11 | 11 |
| cs | `náprava` for a repair → `oprava` | 5 | 6 |
| cs | declined `Home Assistantu`/`Loxone Configu` after prepositions (`v/z/pomocí …`) | 27 | 30 |
| cs | `místní regulátor` → `pokojový regulátor` (English *room controller*) | 3 | 5 |

## Skipped or adjusted findings

- **nl fix_flow title** — `beoordelen→controleren` applied to the main title and the abort text; the fix-flow title `De overnamebeoordeling opnieuw controleren` became `De overnamecontrole opnieuw uitvoeren` instead of the literal `…opnieuw controleren`, which reads as a duplication (English: "Re-check the takeover review").
- **de/c `Gesundheitssensoren` / `Senzory zdraví`** — kept: nothing in `health.json` names them with an umbrella word in either language, and English says "health sensors", so renaming them would introduce an inconsistency the finding itself rules out.
- **de `Message Center`** in `sys_info_refused` — kept (the finding names the change for cs only; de has no `Centrum zpráv` term anywhere else).
- **nl `options.step.compat` / `takeover_review` "Reparaties" phrasing** — the options description got the suggested `…vraagt een melding onder Reparaties je om je automatiseringen te hernoemen`; in `takeover_review.description` English says "asks you to rename **them**" (the old names), so there the clause is `vraagt een melding onder Reparaties je om ze te hernoemen`.
- **nl `de integratie zet hem nooit zelf uit`** — `haar`→`hem` per the masculine-noun rule (`schakelaar`), not in the finding list but required by it.
- **de `in seinen loxone_miniserver-Ersatz`** — `Ersatz` is masculine, so `sein` → `seinen` alongside the suggested `ErsatzKommando`→`Ersatz`.
- **cs `services` HIGH wording** and the two c4_finish HIGH items — applied as specified.
- **cs `takeover_review` `{not_moved}` bullet** — retranslated, so `tu tedy ponechte, dokud tento seznam není prázdný` correctly disappeared with the stale instruction.
- Nothing else was skipped: every other finding was checked against the current English and applied.

## Changes per language

Full key-level table (was → now, `⏎` marks the embedded newline); `note` is the
finding tag.
### nl

| key | was | now | note |
|---|---|---|---|
| `config::config.step.reconfigure.description` | Wijzig het adres of de versleuteling van de verbinding. De Miniserver op het nieuwe adres… | Wijzig het adres of de versleuteling van de verbinding. De Miniserver op het nieuwe adres… | X-1 |
| `takeover::issues.takeover_finish.title` | De Loxone-overname is voltooid | De overname is klaar: rond haar af door het oude item te verwijderen | X-3 |
| `health::entity.sensor.rd_perf.name` | Leesbuffer | Leesprestatie | X-4 |
| `health::entity.sensor.wr_perf.name` | Schrijfbuffer | Schrijfprestatie | X-4 |
| `climate::exceptions.custom_preset_read_only.message` | „Custom“ is een temperatuur die het Loxone-rooster of de app heeft ingesteld; ze kan niet… | „Aangepast“ is een temperatuur die het Loxone-rooster of de app heeft ingesteld; ze kan n… | X-5 |
| `config::config.abort.unique_id_mismatch` | Een andere Miniserver antwoordde. Gebruik het adres van de Miniserver bij wie deze instel… | Een andere Miniserver antwoordde. Gebruik het adres van de Miniserver waar dit item bij h… | global item |
| `config::config.error.firmware_unsupported` | De Miniserver draait firmware ouder dan {minimum_firmware}, die deze integratie niet onde… | De Miniserver draait firmware ouder dan {minimum_firmware}, die deze integratie niet onde… | pronoun |
| `config::config.step.user.data_description.host` | De hostnaam of het IP-adres van de Miniserver in je netwerk. Gebruik voor een versleuteld… | De hostnaam of het IP-adres van de Miniserver in je netwerk. Gebruik voor een versleuteld… | pronoun certificaat |
| `config::config.step.setup.data_description.host` | De hostnaam of het IP-adres van de Miniserver in je netwerk. Gebruik voor een versleuteld… | De hostnaam of het IP-adres van de Miniserver in je netwerk. Gebruik voor een versleuteld… | pronoun certificaat |
| `config::config.step.reconfigure.data_description.host` | De hostnaam of het IP-adres van de Miniserver in je netwerk. Gebruik voor een versleuteld… | De hostnaam of het IP-adres van de Miniserver in je netwerk. Gebruik voor een versleuteld… | pronoun certificaat |
| `config_takeover::config.abort.legacy_entry_loaded_elsewhere` | Deze oude Loxone-configuratie staat al geregistreerd als overgenomen door een andere Loxo… | Deze oude Loxone-configuratie staat al geregistreerd als overgenomen door een ander Loxon… | global item |
| `config_takeover::config.abort.takeover_merged` | De overname is geregistreerd op de Loxone Miniserver-instelling die deze Miniserver al be… | De overname is geregistreerd op het Loxone Miniserver-item dat deze Miniserver al bezit, … | global item |
| `config_takeover::config.step.takeover_confirm.description` | Home Assistant heeft zich met de opgeslagen aanmeldgegevens aangemeld op {host} om ze te … | Home Assistant heeft zich met de opgeslagen aanmeldgegevens aangemeld op {host} om ze te … | item + proefrun |
| `config_takeover::config.step.takeover_merge.description` | Een Loxone Miniserver-instelling voor deze Miniserver bestaat al: {entry_title}. Doorgaan… | Een Loxone Miniserver-item voor deze Miniserver bestaat al: {entry_title}. Doorgaan maakt… | item + proefrun |
| `config_takeover::config.step.takeover_credentials.data_description.host` | Alleen zichtbaar als de Miniserver niet bereikbaar was: het adres dat de nieuwe instellin… | Alleen zichtbaar als de Miniserver niet bereikbaar was: het adres dat het nieuwe item moe… | global item |
| `config_takeover::config.step.takeover_credentials.data_description.port` | Alleen zichtbaar als de Miniserver niet bereikbaar was: de poort die de nieuwe instelling… | Alleen zichtbaar als de Miniserver niet bereikbaar was: de poort die het nieuwe item moet… | global item |
| `config_takeover::config.step.takeover_select.data_description.legacy_entry` | Elke keuze toont de opgeslagen titel, het adres en de distributie die de configuratie sch… | Elke keuze toont de opgeslagen titel, het adres en de distributie die de configuratie sch… | global item |
| `config_takeover::config.step.takeover_merge.title` | Samenvoegen met de bestaande instelling | Samenvoegen met het bestaande item | global item |
| `issues::issues.certificate_expired.description` | De Miniserver meldt dat haar HTTPS-certificaat is verlopen. Versleutelde verbindingen wer… | De Miniserver meldt dat zijn HTTPS-certificaat is verlopen. Versleutelde verbindingen wer… | pronoun; clients; item |
| `issues::issues.event_slots_exhausted.description` | De Miniserver sloot de eventverbinding omdat al haar eventslots in gebruik zijn - zij bed… | De Miniserver sloot de eventverbinding omdat al zijn eventslots in gebruik zijn - hij bed… | pronoun; clients; item |
| `issues::issues.firmware_unsupported.description` | Deze Miniserver wijst verbindingen af omdat haar firmware onder het ondersteunde minimum … | Deze Miniserver wijst verbindingen af omdat zijn firmware onder het ondersteunde minimum … | pronoun; item |
| `issues::issues.message_center_entry.description` | De Miniserver meldt een open Message Center-item van ernst fout of kritiek: ⏎  ⏎ `{message_uu… | De Miniserver meldt een open Message Center-item van ernst fout of kritiek: ⏎  ⏎ `{message_uu… | item |
| `issues::issues.sys_info_refused.description` | De Miniserver weigert het uitlezen van de systeeminformatie (`/jdev/sys/info`) voor het a… | De Miniserver weigert het uitlezen van de systeeminformatie (`/jdev/sys/info`) voor het a… | item; pronoun gebruiker; Al het andere blijft werken |
| `issues::issues.weak_password.description` | De Miniserver markeerde het wachtwoord waarmee deze integratie zich aanmeldt als onveilig… | De Miniserver markeerde het wachtwoord waarmee deze integratie zich aanmeldt als onveilig… | opnieuw aanmelden; item |
| `issues::issues.weak_password.fix_flow.abort.entry_not_found` | Deze instelling bestaat niet meer, er is dus niets om opnieuw te authenticeren. | Dit item bestaat niet meer, er is dus niets om opnieuw aan te melden. | opnieuw aanmelden; item |
| `issues::issues.weak_password.fix_flow.abort.reauth_started` | Het formulier voor nieuwe authenticatie is open - voer daar het nieuwe wachtwoord in. | Het aanmeldformulier is open - voer daar het nieuwe wachtwoord in. | opnieuw aanmelden |
| `issues::issues.weak_password.fix_flow.step.init.description` | Stel eerst een beter wachtwoord voor deze gebruiker in in Loxone Config. Verzenden opent … | Stel eerst een beter wachtwoord voor deze gebruiker in in Loxone Config. Verzenden opent … | opnieuw aanmelden; item |
| `issues::issues.weak_password.fix_flow.step.init.title` | Opnieuw authenticeren met een veilig wachtwoord | Opnieuw aanmelden met een veilig wachtwoord | opnieuw aanmelden |
| `options::options.step.compat.description` | Houd de interface van de oude Loxone-integratie in stand voor automatiseringen die deze i… | Houd de interface van de oude Loxone-integratie in stand voor automatiseringen die dit it… | item; tijd te winnen; Reparaties; hem |
| `options::options.abort.not_taken_over` | Compatibiliteitsopties voor de oude Loxone-integratie bestaan alleen voor een configurati… | Opties voor terugwaartse compatibiliteit bestaan alleen voor een configuratie die van de … | label term |
| `services::services.send_secured_command.description` | Stuurt een rauw commandopad naar een aansturing die het project met het visualisatiewacht… | Stuurt een rauw commandopad naar een aansturing die het project met het visualisatiewacht… | beveiligt verb |
| `services::services.send_command.description` | Stuurt een rauw commandopad naar één aansturing van de Miniserver en wacht op het antwoor… | Stuurt een rauw commandopad naar één aansturing van de Miniserver en wacht op het antwoor… | ontvangstbevestiging |
| `services::services.send_command.fields.uuid.description` | De uuid van de aansturing (of haar opdracht-uuid) precies zoals de structuurbestand haar … | De uuid van de aansturing (of haar opdracht-uuid) precies zoals het structuurbestand hem … | uuid hem |
| `services::services.send_secured_command.fields.uuid.description` | De uuid van de aansturing (of haar opdracht-uuid) precies zoals de structuurbestand haar … | De uuid van de aansturing (of haar opdracht-uuid) precies zoals het structuurbestand hem … | uuid hem |
| `services::exceptions.entry_not_loaded.message` | De gekozen Miniserver is nu niet ingesteld, hij kan daarom niet worden aangestuurd. Contr… | De gekozen Miniserver is nu niet ingesteld, hij kan daarom niet worden aangestuurd. Contr… | zijn item |
| `services::services.send_command.fields.config_entry_id.description` | Welke Miniserver wordt aangestuurd. Optioneel als het doel een apparaat of entiteit van d… | Welke Miniserver wordt aangestuurd. Optioneel als het doel een apparaat of entiteit van d… | global item |
| `services::services.send_secured_command.fields.config_entry_id.description` | Welke Miniserver wordt aangestuurd. Optioneel als het doel een apparaat of entiteit van d… | Welke Miniserver wordt aangestuurd. Optioneel als het doel een apparaat of entiteit van d… | global item |
| `services::services.send_secured_command.fields.code.description` | Het visualisatiewachtwoord van de Miniserver voor deze aansturing. Deze integratie logt, … | Het visualisatiewachtwoord van de Miniserver voor deze aansturing. Deze integratie logt, … | debugniveau |
| `event::entity.event.doorbell.state_attributes.event_type.state.ring` | Gaan | Aanbellen | ring |
| `event::entity.event.alarm.state_attributes.level.state.6` | Opvolging | Doormelding | EN Remote = remote forwarding; NL doormelding is the standard alarm term |
| `sensor::entity.sensor.override_reason.state.load_shedding` | Lastafwerving | Lastafschakeling | load shedding |
| `sensor::entity.sensor.air_quality_limit.name` | Luchtkwaliteitengrens | Luchtkwaliteitsgrens | no n-infix |
| `sensor::entity.sensor.noise.name` | Geraas | Geluidsniveau | noise |
| `media_player::exceptions.favorite_unknown.message` | Een Loxone-audiozone speelt haar favorieten alleen op nummer door: geef het nummer van de… | Een Loxone-audiozone speelt haar favorieten alleen op nummer af: geef het nummer van de f… | afspelen |
| `value_links::config.config_subentries.value_link.step.user.description` | Kies de Home Assistant-entiteit waarvan de waarde naar de Miniserver gaat. Ze wordt gestu… | Kies de Home Assistant-entiteit waarvan de waarde naar de Miniserver gaat. Ze wordt gestu… | niet-beschikbaar |
| `cover::exceptions.quick_shade_unsupported.message` | Snelschaduw heeft een jaloezie met lamellen nodig; deze jaloezie heeft er geen. | Snelschaduw heeft een jaloezie met lamellen nodig; deze zonwering heeft er geen. | cover=zonwering |
| `cover::exceptions.sun_automation_unsupported.message` | Deze zonwering heeft geen zonautomatisering: hij is in Loxone Config niet als automatisch… | Deze zonwering heeft geen zonautomatisering: hij is in Loxone Config niet als automatisch… | zonweringsblok |
| `c4_finish::issues.takeover_rollback.fix_flow.abort.legacy_code_missing` | De oude Loxone-integratie is niet meer geïnstalleerd, dus een terugdraaien zou de verplaa… | De oude Loxone-integratie is niet meer geïnstalleerd, dus een terugdraaien zou de verplaa… | achterlaten |
| `c4_finish::issues.takeover_finish.fix_flow.step.uninstall.title` | Eén ding blijft voor jou | Er is nog één ding voor je te doen | uninstall title |
| `c4_finish::issues.duplicate_uuid_across_miniservers.title` | Een regelaar van deze Miniserver wordt al door een ander item bediend | Een aansturing van deze Miniserver wordt al door een ander item bediend | control=aansturing |
| `c4_finish::issues.duplicate_uuid_across_miniservers.description` | De regelaar "{control}" (uniek ID {unique_id}) wordt al door item {other_entry} bediend, … | De aansturing "{control}" (uniek ID {unique_id}) wordt al door item {other_entry} bediend… | control=aansturing |
| `config_reconfigure::config.step.replaced_confirm.description` | Op het nieuwe adres antwoordde een andere Miniserver: {new_serial} in plaats van {old_ser… | Op het nieuwe adres antwoordde een andere Miniserver: {new_serial} in plaats van {old_ser… | control=aansturing |
| `c4_finish::issues.takeover_finish.fix_flow.step.confirm.description` | Er hangt niets meer aan het oude {legacy_domain}-item. Dit verwijdert dat item – het beva… | Er hangt niets meer aan het oude {legacy_domain}-item. Dit verwijdert dat item – het beva… | Apparaten & diensten |
| `c4_finish::issues.takeover_finish.fix_flow.step.uninstall.description` | De overname is afgerond en het oude item is weg. Om de oude Loxone-integratie te verwijde… | De overname is afgerond en het oude item is weg. Om de oude Loxone-integratie te verwijde… | Apparaten & diensten |
| `services::services.quick_shade.description` | Beweegt de jaloezieën één keer naar haar schaduwpositie, alleen jaloezieën met lamellen. … | Beweegt de jaloezie één keer naar haar schaduwpositie, alleen jaloezieën met lamellen. Ee… | singular |
| `takeover::issues.takeover_review.description` | Deze instelling heeft je vorige Loxone-configuratie overgenomen; elke verplaatste entitei… | Dit item heeft je vorige Loxone-configuratie overgenomen; elke verplaatste entiteit behie… | X-2 retranslated; uitgefaseerd; weggevallen; het duplicaat; nieuwe records; item; Reparaties |
| `takeover::issues.takeover_review.fix_flow.step.takeover_review.description` | Herstel de punten in de automatiserings- en scripteditors en kies dan Verzenden: de lijst… | Herstel de punten in de automatiserings- en scripteditors en kies dan Verzenden: de lijst… | weggevallen |
| `takeover::issues.takeover_review.title` | De overgenomen Loxone-configuratie beoordelen | De overgenomen Loxone-configuratie controleren | controleren |
| `takeover::issues.takeover_review.fix_flow.step.takeover_review.title` | De overnamebeoordeling opnieuw controleren | De overnamecontrole opnieuw uitvoeren | overnamecontrole |
| `takeover::issues.takeover_review.fix_flow.abort.entry_not_found` | Deze instelling bestaat niet meer, er is dus niets meer te beoordelen. | Dit item bestaat niet meer, er is dus niets meer te controleren. | item; controleren |
| `takeover::issues.takeover_shims_deprecated.description` | Deze instelling heeft een oude Loxone-configuratie overgenomen, en het compatibiliteitsve… | Dit item heeft een oude Loxone-configuratie overgenomen, en het compatibiliteitsvenster v… | item; label |
| `takeover::exceptions.takeover_blocked.message` | De overname liep niet omdat de oude Loxone-integratie nog ingeschakeld is; twee integrati… | De overname liep niet omdat de oude Loxone-integratie nog ingeschakeld is; twee integrati… | item |
| `takeover::exceptions.takeover_conflict.message` | Een andere Loxone Miniserver-instelling bezit al de unieke id {unique_id}, en de overname… | Een ander Loxone Miniserver-item bezit al de unieke id {unique_id}, en de overname houdt … | item |
| `takeover::issues.takeover_blocked.description` | De oude Loxone-integratie is nog ingeschakeld, deze instelling is daarom niet gestart: tw… | De oude Loxone-integratie is nog ingeschakeld, dit item is daarom niet gestart: twee inte… | item; voort waar ze zijn |
| `takeover::issues.takeover_conflict.description` | Deze instelling heeft niets overgenomen: de oude Loxone-entiteiten die ze wilde verplaats… | Dit item heeft niets overgenomen: de oude Loxone-entiteiten die het wilde verplaatsen zij… | item; het wilde |
| `takeover::issues.takeover_conflict.title` | Een andere Miniserver-instelling bezit al een overgenomen entiteit | Een ander Miniserver-item bezit al een overgenomen entiteit | item |
| `takeover::issues.takeover_finish.description` | De overname is voltooid en niets is nog aan de oude Loxone-instelling gekoppeld. Kies Rep… | De overname is voltooid en niets is nog aan het oude Loxone-item gekoppeld. Kies Reparere… | item |
| `takeover::config.abort.smartmacherei_not_supported` | Deze Loxone-configuratie komt van de smartmacherei-distributie, die haar entiteiten per h… | Deze Loxone-configuratie komt van de smartmacherei-distributie, die haar entiteiten per h… | item |
| `takeover::config.abort.unknown_variant_not_supported` | Deze Loxone-configuratie is geschreven door een versie of distributie die deze overname n… | Deze Loxone-configuratie is geschreven door een versie of distributie die deze overname n… | item |
| `takeover::issues.takeover_review.advice.event_trigger` | Hier staan twee soorten: loxone_event en loxone_nfc_auth worden door de overname alleen n… | Hier staan twee soorten: loxone_event en loxone_nfc_auth worden door de overname alleen n… | item |
| `takeover::issues.takeover_review.services.loxone_sync_areas` | ruimtes worden automatisch gebieden; de opties van de instelling zeggen of ze aangemaakt … | ruimtes worden automatisch gebieden; de opties van het item zeggen of ze aangemaakt moete… | item |
| `takeover::issues.yaml_config_present.description` | Je configuration.yaml configureert nog een ``{legacy_domain}``-platform. De Loxone Minise… | Je configuration.yaml configureert nog een ``{legacy_domain}``-platform. De Loxone Minise… | item |
| `exceptions::exceptions.unknown_entry_version.message` | Deze Miniserver-instelling is opgeslagen door een nieuwere versie van de integratie (inst… | Dit Miniserver-item is opgeslagen door een nieuwere versie van de integratie (itemversie … | item |
| `value_links::config.config_subentries.value_link.abort.value_link_target_unavailable` | Die ingang kan niet meer gekoppeld worden: ze heeft de gemelde structuur verlaten, of log… | Die ingang kan niet meer gekoppeld worden: hij heeft de gemelde structuur verlaten, of lo… | ingang hij/hem |
| `value_links::config.config_subentries.value_link.step.target.data_description.target_uuid` | De virtuele ingang die de waarde ontvangt. Haar ruimte wordt naast haar naam getoond, en … | De virtuele ingang die de waarde ontvangt. Zijn ruimte wordt naast zijn naam getoond, en … | ingang zijn |
### de

| key | was | now | note |
|---|---|---|---|
| `config::config.step.reconfigure.description` | Adresse oder Verschlüsselung der Verbindung ändern. Der Miniserver unter der neuen Adress… | Adresse oder Verschlüsselung der Verbindung ändern. Der Miniserver unter der neuen Adress… | X-1 |
| `takeover::issues.takeover_finish.title` | Die Loxone-Übernahme ist abgeschlossen | Die Übernahme ist fertig: Schließe sie ab, indem du den alten Eintrag entfernst | X-3 |
| `health::entity.sensor.rd_perf.name` | Lesepuffer | Leseleistung | X-4 |
| `health::entity.sensor.wr_perf.name` | Schreibpuffer | Schreibleistung | X-4 |
| `climate::exceptions.custom_preset_read_only.message` | „Custom“ ist eine Temperatur, die der Loxone-Zeitplan oder die App gesetzt hat; sie kann … | „Benutzerdefiniert“ ist eine Temperatur, die der Loxone-Zeitplan oder die App gesetzt hat… | X-5 |
| `services::services.send_secured_command.description` | Sendet einen Roh-Befehlspfad an eine Steuerung, die das Projekt mit dem Visualisierungspa… | Sendet einen Roh-Befehlspfad an eine Steuerung, die das Projekt mit dem Visualisierungspa… | HIGH password never-logged |
| `services::services.send_secured_command.fields.code.description` | Das Visualisierungspasswort des Miniservers für diese Steuerung. Diese Integration protok… | Das Visualisierungspasswort des Miniservers für diese Steuerung. Diese Integration protok… | HIGH password never-logged |
| `services::services.send_secured_command.description` | Sendet einen Roh-Befehlspfad an eine Steuerung, die das Projekt mit dem Visualisierungspa… | Sendet einen Roh-Befehlspfad an eine Steuerung, die das Projekt mit dem Visualisierungspa… | rides |
| `services::services.send_secured_command.fields.code.description` | Das Visualisierungspasswort des Miniservers für diese Steuerung. Diese Integration protok… | Das Visualisierungspasswort des Miniservers für diese Steuerung. Diese Integration protok… | validation wording |
| `services::services.send_secured_command.fields.code.description` | Das Visualisierungspasswort des Miniservers für diese Steuerung. Diese Integration protok… | Das Visualisierungspasswort des Miniservers für diese Steuerung. Diese Integration protok… | global Automatisierungen |
| `services::services.send_command.fields.config_entry_id.description` | Welcher Miniserver befohlen wird. Optional, wenn das Ziel ein Gerät oder eine Entität die… | Welcher Miniserver angesteuert wird. Optional, wenn das Ziel ein Gerät oder eine Entität … | ansteuern |
| `services::services.send_secured_command.fields.config_entry_id.description` | Welcher Miniserver befohlen wird. Optional, wenn das Ziel ein Gerät oder eine Entität die… | Welcher Miniserver angesteuert wird. Optional, wenn das Ziel ein Gerät oder eine Entität … | ansteuern |
| `services::exceptions.ambiguous_target.message` | Die uuid {uuid} gehört zu mehr als einem verbundenen Miniserver, daher ist unklar, welche… | Die uuid {uuid} gehört zu mehr als einem verbundenen Miniserver, daher ist unklar, welche… | ansteuern |
| `services::exceptions.entry_not_loaded.message` | Der gewählte Miniserver ist gerade nicht eingerichtet, er kann daher nicht befohlen werde… | Der gewählte Miniserver ist gerade nicht eingerichtet, er kann daher nicht angesteuert we… | ansteuern |
| `services::exceptions.one_target_only.message` | Diese Aktion befiehlt eine Steuerung, aber es wurden mehrere angegeben. Nenne genau eine … | Diese Aktion steuert eine Steuerung an, aber es wurden mehrere angegeben. Nenne genau ein… | ansteuern |
| `services::services.disable_sun_automation.description` | Schaltet die Sonnenautomatik der Jalousie aus. Der angezeigte Zustand folgt dem, was der … | Schaltet die Sonnenautomatik der Jalousie aus. Der angezeigte Zustand folgt dem, was der … | unterstützen |
| `services::services.enable_sun_automation.description` | Schaltet die Sonnenautomatik der Jalousie ein. Der angezeigte Zustand folgt dem, was der … | Schaltet die Sonnenautomatik der Jalousie ein. Der angezeigte Zustand folgt dem, was der … | unterstützen |
| `c4_finish::issues.takeover_rollback.fix_flow.step.confirm.description` | Das verschiebt {entity_count} Entitäten und {device_count} Geräte zurück unter den alten … | Das verschiebt {entity_count} Entitäten und {device_count} Geräte zurück unter den alten … |  |
| `config_takeover::config.step.takeover_confirm.description` | Home Assistant hat sich mit den gespeicherten Anmeldedaten bei {host} angemeldet, um sie … | Home Assistant hat sich mit den gespeicherten Anmeldedaten bei {host} angemeldet, um sie … |  |
| `config_takeover::config.step.takeover_merge.description` | Ein Loxone-Miniserver-Eintrag für diesen Miniserver existiert bereits: {entry_title}. For… | Ein Loxone-Miniserver-Eintrag für diesen Miniserver existiert bereits: {entry_title}. For… |  |
| `issues::issues.weak_password.description` | Der Miniserver hat das Passwort, mit dem sich diese Integration anmeldet, als unsicher ma… | Der Miniserver hat das Passwort, mit dem sich diese Integration anmeldet, als unsicher ma… |  |
| `issues::issues.weak_password.fix_flow.step.init.description` | Setze zuerst ein besseres Passwort für diesen Benutzer in Loxone Config. Einreichen öffne… | Setze zuerst ein besseres Passwort für diesen Benutzer in Loxone Config. Absenden öffnet … |  |
| `options::options.step.compat.data_description.legacy_compat` | Die Schnittstelle der alten Loxone-Integration für diesen Miniserver beibehalten: Die lox… | Die Schnittstelle der alten Loxone-Integration für diesen Miniserver beibehalten: Die lox… |  |
| `options::options.step.compat.description` | Die Schnittstelle der alten Loxone-Integration für die Automationen dieses übernommenen E… | Die Schnittstelle der alten Loxone-Integration für die Automatisierungen dieses übernomme… |  |
| `options::options.step.compat.title` | Kompatibilität zur alten Version | Kompatibilität mit der alten Integration |  |
| `options::options.step.init.menu_options.compat` | Kompatibilität zur alten Version | Kompatibilität mit der alten Integration |  |
| `takeover::issues.takeover_review.description` | Dieser Eintrag hat deine bisherige Loxone-Konfiguration übernommen; jede verschobene Enti… | Dieser Eintrag hat deine bisherige Loxone-Konfiguration übernommen; jede verschobene Enti… |  |
| `takeover::issues.takeover_review.fix_flow.step.takeover_review.description` | Behebe die Punkte in den Automation- und Skript-Editoren und wähle dann Einreichen: Die L… | Behebe die Punkte in den Automation- und Skript-Editoren und wähle dann Einreichen: Die L… |  |
| `takeover::issues.takeover_review.kind.device_automation` | Geräte-Automationen auf den alten Loxone-Geräten | Geräte-Automatisierungen auf den alten Loxone-Geräten |  |
| `takeover::issues.takeover_review.kind.service` | Automationen und Skripte, die noch die alte Integration aufrufen | Automatisierungen und Skripte, die noch die alte Integration aufrufen |  |
| `takeover::issues.takeover_shims_deprecated.description` | Dieser Eintrag hat eine alte Loxone-Konfiguration übernommen, und das Kompatibilitätsfens… | Dieser Eintrag hat eine alte Loxone-Konfiguration übernommen, und das Kompatibilitätsfens… |  |
| `takeover::issues.takeover_review.advice.device_automation` | Wähle das Gerät im Automations-Editor neu; die neuen Geräte tragen dieselben Steuerungen,… | Wähle das Gerät im Automatisierungs-Editor neu; die neuen Geräte tragen dieselben Steueru… |  |
| `takeover::issues.takeover_review.description` | Dieser Eintrag hat deine bisherige Loxone-Konfiguration übernommen; jede verschobene Enti… | Dieser Eintrag hat deine bisherige Loxone-Konfiguration übernommen; jede verschobene Enti… |  |
| `takeover::issues.takeover_review.fix_flow.step.takeover_review.description` | Behebe die Punkte in den Automation- und Skript-Editoren und wähle dann Einreichen: Die L… | Behebe die Punkte in den Automation- und Skript-Editoren und wähle dann Absenden: Die Lis… |  |
| `takeover::issues.takeover_shims_deprecated.description` | Dieser Eintrag hat eine alte Loxone-Konfiguration übernommen, und das Kompatibilitätsfens… | Dieser Eintrag hat eine alte Loxone-Konfiguration übernommen, und das Kompatibilitätsfens… |  |
| `takeover::issues.takeover_review.description` | Dieser Eintrag hat deine bisherige Loxone-Konfiguration übernommen; jede verschobene Enti… | Dieser Eintrag hat deine bisherige Loxone-Konfiguration übernommen; jede verschobene Enti… | X-2 retranslated; Dienstmamen->Dienstnamen; Zeit gewinnen? n/a; Reparaturhinweis; Absenden; alte Integration |
| `takeover::issues.takeover_review.fix_flow.step.takeover_review.description` | Behebe die Punkte in den Automation- und Skript-Editoren und wähle dann Absenden: Die Lis… | Behebe die Punkte in den Automatisierungs- und Skript-Editoren und wähle dann Absenden: D… | global Automatisierungen |
| `takeover::issues.takeover_review.advice.event_trigger` | Hier sind zwei Arten: loxone_event und loxone_nfc_auth spielt die Übernahme nur nach, sol… | Hier sind zwei Arten: loxone_event und loxone_nfc_auth spielt die Übernahme nur nach, sol… | label |
| `takeover::issues.takeover_shims_deprecated.description` | Dieser Eintrag hat eine alte Loxone-Konfiguration übernommen, und das Kompatibilitätsfens… | Dieser Eintrag hat eine alte Loxone-Konfiguration übernommen, und das Kompatibilitätsfens… | Ersatz (EN: replacement) |
| `options::options.step.compat.description` | Die Schnittstelle der alten Loxone-Integration für die Automatisierungen dieses übernomme… | Die Schnittstelle der alten Loxone-Integration für die Automatisierungen dieses übernomme… | Zeit gewinnen; Reparaturhinweis |
| `options::options.step.entities.data.generate_lightcontroller_subcontrols` | Ein Licht je Lichtsteuerer-Kanal | Ein Licht je Lichtkreis | Lichtkreis |
| `options::options.step.entities.data_description.generate_lightcontroller_subcontrols` | Für jeden Kanal eines Lichtsteuerers ein Licht anlegen, zusätzlich zum Steuerer selbst. | Für jeden Lichtkreis einer Lichtsteuerung ein Licht anlegen, zusätzlich zur Lichtsteuerun… | Lichtsteuerung |
| `options::options.step.entities.data_description.generate_scenes` | Für jede Stimmung eines Lichtsteuerers eine Szene anlegen. | Für jede Stimmung einer Lichtsteuerung eine Szene anlegen. | Lichtsteuerung |
| `light::exceptions.effect_unknown.message` | Der Lichtsteuerer hat keine Stimmung namens „{effect}“. Wähle einen der Effekte, die das … | Die Lichtsteuerung hat keine Stimmung namens „{effect}“. Wähle einen der Effekte, die das… | Lichtsteuerung |
| `c4_finish::issues.takeover_rollback.description` | Die Übernahme deiner bisherigen Loxone-Konfiguration ist fertig. Solange der alte {legacy… | Die Übernahme deiner bisherigen Loxone-Konfiguration ist fertig. Solange der alte {legacy… | Ein alter Eintrag |
| `c4_finish::issues.takeover_rollback.fix_flow.step.confirm.description` | Das verschiebt {entity_count} Entitäten und {device_count} Geräte zurück unter den alten … | Das verschiebt {entity_count} Entitäten und {device_count} Geräte zurück unter den alten … | jene/dieser |
| `c4_finish::issues.takeover_finish.fix_flow.step.uninstall.title` | Eine Sache bleibt dir | Eine Sache bleibt noch für dich zu tun | uninstall title |
| `c4_finish::issues.takeover_finish.fix_flow.step.uninstall.description` | Die Übernahme ist fertig und der alte Eintrag ist weg. Um die alte Loxone-Integration zu … | Die Übernahme ist fertig und der alte Eintrag ist weg. Um die alte Loxone-Integration zu … | align with takeover wording |
| `config_reconfigure::config.step.replaced_confirm.description` | Unter der neuen Adresse hat ein anderer Miniserver geantwortet: {new_serial} statt {old_s… | Unter der neuen Adresse hat ein anderer Miniserver geantwortet: {new_serial} statt {old_s… | korrigieren |
| `config::config.step.reconfigure.data_description.ssl` | Verbindung über HTTPS und verschlüsseltes Websocket. Nur Miniserver Gen 2 und Compact bie… | Verbindung über HTTPS und einen verschlüsselten WebSocket. Nur Miniserver Gen 2 und Compa… | WebSocket |
| `config::config.step.setup.data_description.ssl` | Verbindung über HTTPS und verschlüsseltes Websocket. Nur Miniserver Gen 2 und Compact bie… | Verbindung über HTTPS und einen verschlüsselten WebSocket. Nur Miniserver Gen 2 und Compa… | WebSocket |
| `config::config.step.user.data_description.ssl` | Verbindung über HTTPS und verschlüsseltes Websocket. Nur Miniserver Gen 2 und Compact bie… | Verbindung über HTTPS und einen verschlüsselten WebSocket. Nur Miniserver Gen 2 und Compa… | WebSocket |
| `issues::issues.sys_info_refused.description` | Der Miniserver verweigert die Abfrage der Systeminformationen (`/jdev/sys/info`) für das … | Der Miniserver verweigert die Abfrage der Systeminformationen (`/jdev/sys/info`) für das … | nicht abdecken |
| `climate::exceptions.heat_cool_write_unverified.message` | Dieser Raumcontroller kann aus Home Assistant noch nicht auf „{mode}“ gesetzt werden: Wel… | Dieser Raumcontroller kann aus Home Assistant noch nicht auf „{mode}“ gesetzt werden: Wel… | Betriebsart senden |
| `binary_sensor::entity.binary_sensor.cause_arc_fault.name` | Lichtbogenschluss-Ursache | Fehlerlichtbogen-Ursache | arc fault |
| `button::entity.button.answer.name` | Antworten | Annehmen | answer a call |
| `sensor::entity.sensor.override_reason.state.no_cooling` | Kein Kühlen verfügbar | Keine Kühlung verfügbar | Kühlung |
| `sensor::entity.sensor.override_reason.state.no_heating` | Kein Heizen verfügbar | Keine Heizung verfügbar | Heizung |
| `media_player::exceptions.favorite_unknown.message` | Eine Loxone-Audiozone spielt ihre Favoriten nur nach Nummer: Übertrage die Nummer des Fav… | Eine Loxone-Audiozone spielt ihre Favoriten nur nach Nummer: Gib die Nummer des Favoriten… | angeben |
### cs

| key | was | now | note |
|---|---|---|---|
| `config::config.step.reconfigure.description` | Změňte adresu nebo šifrování připojení. Miniserver na nové adrese musí být tentýž. | Změňte adresu nebo šifrování připojení. Miniserver na nové adrese musí být tentýž. Pokud … | X-1 |
| `takeover::issues.takeover_finish.title` | Převzetí Loxone je dokončeno | Převzetí je hotové: dokončete ho odebráním staré položky | X-3 |
| `climate::exceptions.custom_preset_read_only.message` | „Custom“ je teplota, kterou nastavil rozvrh Loxone nebo aplikace; nelze ji zvolit. Zvolte… | „Vlastní“ je teplota, kterou nastavil rozvrh Loxone nebo aplikace; nelze ji zvolit. Zvolt… | X-5 |
| `config::config.step.user.data_description.ssl` | Připojit přes HTTPS a šifroovaný websocket. To nabízejí pouze Miniserver Gen 2 a Compact;… | Připojit přes HTTPS a šifrovaný websocket. To nabízejí pouze Miniserver Gen 2 a Compact; … | šifrovaný; komunikuje přes prosté HTTP |
| `config::config.step.user.data_description.host` | Název hostitele nebo IP adresa Miniserveru ve vaší síti. Pro šifrované připojení (HTTPS) … | Název hostitele nebo IP adresa Miniserveru ve vaší síti. Pro šifrované připojení (HTTPS) … | se nevztahuje |
| `config::config.step.setup.data_description.ssl` | Připojit přes HTTPS a šifroovaný websocket. To nabízejí pouze Miniserver Gen 2 a Compact;… | Připojit přes HTTPS a šifrovaný websocket. To nabízejí pouze Miniserver Gen 2 a Compact; … | šifrovaný; komunikuje přes prosté HTTP |
| `config::config.step.setup.data_description.host` | Název hostitele nebo IP adresa Miniserveru ve vaší síti. Pro šifrované připojení (HTTPS) … | Název hostitele nebo IP adresa Miniserveru ve vaší síti. Pro šifrované připojení (HTTPS) … | se nevztahuje |
| `config::config.step.reconfigure.data_description.ssl` | Připojit přes HTTPS a šifroovaný websocket. To nabízejí pouze Miniserver Gen 2 a Compact;… | Připojit přes HTTPS a šifrovaný websocket. To nabízejí pouze Miniserver Gen 2 a Compact; … | šifrovaný; komunikuje přes prosté HTTP |
| `config::config.step.reconfigure.data_description.host` | Název hostitele nebo IP adresa Miniserveru ve vaší síti. Pro šifrované připojení (HTTPS) … | Název hostitele nebo IP adresa Miniserveru ve vaší síti. Pro šifrované připojení (HTTPS) … | se nevztahuje |
| `config::config.error.unknown` | Neočekávaná chyba. Podrobnosti najde protokol Home Assistant. | Neočekávaná chyba. Podrobnosti najdete v protokolu Home Assistantu. | declension+style |
| `config::config.step.user.title` | Připojit se k Loxone Miniserver | Připojit se k Loxone Miniserveru | Miniserveru |
| `config::config.step.setup.title` | Připojit se k Loxone Miniserver | Připojit se k Loxone Miniserveru | Miniserveru |
| `config_takeover::config.abort.legacy_entry_missing` | Neexistuje žádná stará konfigurace Loxone k převzetí: byla odstraněna, zatímco tento prův… | Neexistuje žádná stará konfigurace Loxone k převzetí: byla odstraněna, zatímco tento prův… | požadavek |
| `config_takeover::config.step.takeover_confirm.description` | Home Assistant se přihlásil k {host} s uloženými přihlašovacími údaji, aby je potvrdil, a… | Home Assistant se přihlásil k {host} s uloženými přihlašovacími údaji, aby je potvrdil, a… | poslouchají; zkušební běh |
| `config_takeover::config.step.takeover_merge.description` | Položka Loxone Miniserver pro tento Miniserver již existuje: {entry_title}. Pokračováním … | Položka Loxone Miniserver pro tento Miniserver již existuje: {entry_title}. Pokračováním … | poslouchají; zkušební běh |
| `config_takeover::config.step.takeover_credentials.description` | Home Assistant nemohl použít nastavení, která stará konfigurace ({title}) uložila pro {ho… | Home Assistant nemohl použít nastavení, která stará konfigurace ({title}) uložila pro {ho… | credentials wording |
| `takeover::config.abort.smartmacherei_not_supported` | Tato konfigurace Loxone pochází z distribuce smartmacherei, která seskupuje entity podle … | Tato konfigurace Loxone pochází z distribuce smartmacherei, která seskupuje entity podle … |  |
| `c4_finish::issues.takeover_rollback.description` | Převzetí vaší předchozí konfigurace Loxone je dokončeno. Dokud stará položka {legacy_doma… | Převzetí vaší předchozí konfigurace Loxone je dokončeno. Dokud stará položka {legacy_doma… | HIGH: vrací pod starou položku |
| `c4_finish::issues.takeover_rollback.fix_flow.step.confirm.description` | Tento krok přesune {entity_count} entit a {device_count} zařízení zpět pod starou položku… | Tento krok přesune {entity_count} entit a {device_count} zařízení zpět pod starou položku… | HIGH: povolí starou položku |
| `event::entity.event.alarm.state_attributes.level.state.6` | Událení | Dálkový přenos | Remote forwarding |
| `sensor::entity.sensor.override_reason.state.load_shedding` | Odloadování zátěže | Odpínání zátěže | load shedding |
| `health::entity.sensor.too_less_memory_errors.name` | Chyby nedostatu paměti | Chyby nedostatku paměti | genitive |
| `health::entity.sensor.resolv_errors.name` | Chyby rozlišení DNS | Chyby překladu DNS | DNS translation |
| `climate::exceptions.heat_cool_write_unverified.message` | Tento místní regulátor zatím nelze z Home Assistant nastavit na „{mode}“: které provozní … | Tento pokojový regulátor zatím nelze z Home Assistantu nastavit na „{mode}“: který provoz… | který; pokojový; Home Assistantu |
| `binary_sensor::entity.binary_sensor.cause_arc_fault.name` | Příčina zkratu obloukem | Příčina obloukové poruchy | arc fault |
| `switch::exceptions.timed_switch_kind_unknown.message` | Tento časovačový vypínač nezveřejňuje „{detail}“, takže není známo, zda je to světlo scho… | Tento časový spínač nezveřejňuje „{detail}“, takže není známo, zda je to schodišťové svět… | časový spínač; schodišťové světlo |
| `options::options.step.entities.data.generate_scenes` | Scény pro náladové stavy světel | Scény pro světelné nálady | světelné nálady |
| `options::options.step.entities.data.generate_lightcontroller_subcontrols` | Jedno světlo na každý výstup ovladače světel | Jedno světlo na každý světelný okruh ovladače světel | světelný okruh |
| `options::options.step.entities.data_description.generate_lightcontroller_subcontrols` | Vytvořit světlo pro každý výstup ovladače světel, navíc k samotnému ovladači. | Vytvořit světlo pro každý světelný okruh ovladače světel, navíc k samotnému ovladači. | světelný okruh |
| `options::options.step.compat.description` | Udržet rozhraní staré integrace Loxone v chodu pro automatizace, které tato položka převz… | Udržet rozhraní staré integrace Loxone v chodu pro automatizace, které tato položka převz… | Opravy; poskytl čas |
| `value_links::config.config_subentries.value_link.step.target.description` | Objevují se zde pouze vstupy, na kterých váš program Loxone dokáže přijmout hodnotu, a po… | Objevují se zde pouze vstupy, na kterých váš program Loxone dokáže přijmout hodnotu, a po… | se nenabízí |
| `unsupported::options.step.import_controls.data_description.controls` | Každý prvek ukazuje entity, které by vytvořil. Entity a zařízení vyloučeného prvku se ods… | Každý prvek ukazuje entity, které by vytvořil. Entity a zařízení vyloučeného prvku se ods… | zahrnete |
| `takeover::issues.takeover_review.description` | Tato položka převzala vaši předchozí konfiguraci Loxone; každá přesunutá entita si ponech… | Tato položka převzala vaši předchozí konfiguraci Loxone; každá přesunutá entita si ponech… | X-2 retranslated; se změněným typem; Opravy |
| `takeover::issues.takeover_review.fix_flow.step.takeover_review.description` | Opravte položky v editorech automatizací a skriptů a pak zvolte Odeslat: seznam se sestav… | Opravte položky v editorech automatizací a skriptů a pak zvolte Odeslat: seznam se sestav… | seznam; jakmile; slovesná vazba |
| `takeover::issues.takeover_review.kind.event_fire` | Události vypouštěné pro starou integraci | Události vyvolávané pro starou integraci | vyvolávané |
| `takeover::issues.takeover_review.advice.event_trigger` | Jsou zde dva druhy: loxone_event a loxone_nfc_auth převzetí přehrává pouze pokud je volba… | Jsou zde dva druhy: loxone_event a loxone_nfc_auth převzetí přehrává pouze pokud je volba… | vyvolali |
| `takeover::issues.takeover_review.services.other` | tato stará služba nemá v novém doméně equivalent; proveďte krok znovu s novými akcemi neb… | tato stará služba nemá v nové doméně ekvivalent; proveďte krok znovu s novými akcemi nebo… | ekvivalent |
| `takeover::issues.yaml_config_present.description` | Vaše configuration.yaml stále nastavuje platformu ``{legacy_domain}``. Integrace Loxone M… | Vaše configuration.yaml stále nastavuje platformu ``{legacy_domain}``. Integrace Loxone M… | k žádné |
| `takeover::issues.takeover_conflict.description` | Tato položka nepřevzala nic: staré entity Loxone, které měla přesunout, jsou již registro… | Tato položka nepřevzala nic: staré entity Loxone, které měla přesunout, jsou již registro… | překonfigurujte |
| `services::exceptions.ambiguous_target.message` | uuid {uuid} patří k více než jednomu připojenému Miniserveru, takže není jasné, který mít… | uuid {uuid} patří k více než jednomu připojenému Miniserveru, takže není jasné, který se … | který se má |
| `services::services.send_command.fields.config_entry_id.description` | Který Miniserver ovládnout. Volitelné, když je cíl zařízení nebo entita této integrace; p… | Který Miniserver ovládnout. Volitelné, když je cíl zařízení nebo entita této integrace; p… | Miniserverech |
| `services::services.send_secured_command.fields.config_entry_id.description` | Který Miniserver ovládnout. Volitelné, když je cíl zařízení nebo entita této integrace; p… | Který Miniserver ovládnout. Volitelné, když je cíl zařízení nebo entita této integrace; p… | Miniserverech |
| `services::issues.legacy_field_device.description` | Automat nebo skript zavolal akci Loxone Miniserver se zastaralým polem `device`. Přejmenu… | Automatizace nebo skript zavolala akci Loxone Miniserver se zastaralým polem `device`. Př… | Automatizace |
| `services::issues.legacy_field_device.description` | Automatizace nebo skript zavolala akci Loxone Miniserver se zastaralým polem `device`. Př… | Automatizace nebo skript zavolala akci Loxone Miniserver se zastaralým polem `device`. Př… | i tak redundant |
| `services::services.send_secured_command.fields.code.description` | Vizualizační heslo Miniserveru pro tento prvek. Tato integrace jej nikdy neloguje, nevrac… | Vizualizační heslo Miniserveru pro tento prvek. Tato integrace jej nikdy neloguje, nevrac… | úrovni ladění |
| `services::services.send_secured_command.fields.code.description` | Vizualizační heslo Miniserveru pro tento prvek. Tato integrace jej nikdy neloguje, nevrac… | Vizualizační heslo Miniserveru pro tento prvek. Tato integrace jej nikdy neloguje, nevrac… | odesláno |
| `services::services.send_secured_command.fields.code.description` | Vizualizační heslo Miniserveru pro tento prvek. Tato integrace jej nikdy neloguje, nevrac… | Vizualizační heslo Miniserveru pro tento prvek. Tato integrace jej nikdy neloguje, nevrac… | akcí |
| `services::services.send_secured_command.description` | Pošle surovou cestu příkazu prvku, který projekt zabezpečuje vizualizačním heslem, a počk… | Pošle surovou cestu příkazu prvku, který projekt zabezpečuje vizualizačním heslem, a počk… | přenáší se |
| `services::services.send_secured_command.description` | Pošle surovou cestu příkazu prvku, který projekt zabezpečuje vizualizačním heslem, a počk… | Pošle surovou cestu příkazu prvku, který projekt zabezpečuje vizualizačním heslem, a počk… | text který |
| `services::services.quick_shade.description` | Pohýbe žaluziemi jednou do stínící polohy, pouze žaluzie s lamelami. Pojmenovaný prvek, k… | Přesune žaluzii jednou do stínicí polohy, pouze žaluzie s lamelami. Pojmenovaný prvek, kt… | quick shade |
| `services::services.quick_shade.description` | Přesune žaluzii jednou do stínicí polohy, pouze žaluzie s lamelami. Pojmenovaný prvek, kt… | Přesune žaluzii jednou do stínicí polohy, pouze žaluzie s lamelami. Pojmenovaný prvek, kt… | s uvedením důvodu |
| `issues::issues.message_center_entry.description` | Miniserver hlásí otevřenou položku Centra závažnosti chyba nebo kritická: ⏎  ⏎ `{message_uuid… | Miniserver hlásí otevřenou položku Centra zpráv se závažností chyba nebo kritická: ⏎  ⏎ `{mes… | Centrum zpráv |
| `issues::issues.sys_info_refused.description` | Miniserver odepírá čtení systémových informací (`/jdev/sys/info`) pro token aplikace uživ… | Miniserver odepírá čtení systémových informací (`/jdev/sys/info`) pro token aplikace uživ… | Centrum zpráv; práva/je má; ověřte jako tento uživatel |
| `select::entity.select.sun_automation.name` | Automatizace slunce | Sluneční automatika | sluneční automatika nom |
| `takeover::issues.takeover_review.advice.select_option` | Výběr automatizace slunce nyní používá hodnoty voleb off, auto a shade. | Výběr sluneční automatiky nyní používá hodnoty voleb off, auto a shade. | sl. aut. gen |
| `takeover::issues.takeover_review.kind.select_option` | Výběry automatizace slunce používající staré hodnoty voleb | Výběry sluneční automatiky používající staré hodnoty voleb | sl. aut. nom pl |
| `takeover::issues.takeover_review.services.loxone_disable_sun_automation` | použijte loxone_miniserver.disable_sun_automation, nebo entitu výběru automatizace slunce | použijte loxone_miniserver.disable_sun_automation, nebo entitu výběru sluneční automatiky | sl. aut. gen |
| `takeover::issues.takeover_review.services.loxone_enable_sun_automation` | použijte loxone_miniserver.enable_sun_automation, nebo entitu výběru automatizace slunce | použijte loxone_miniserver.enable_sun_automation, nebo entitu výběru sluneční automatiky | sl. aut. gen |
| `takeover::issues.takeover_review.services.loxone_quick_shade` | použijte loxone_miniserver.quick_shade, nebo entitu výběru automatizace slunce | použijte loxone_miniserver.quick_shade, nebo entitu výběru sluneční automatiky | sl. aut. gen |
| `cover::exceptions.sun_automation_unsupported.message` | Tento clonící prvek nemá automatizaci slunce: není v Loxone Config nastaven jako automati… | Tento clonící prvek nemá sluneční automatiku: není v Loxone Config nastaven jako automati… | sl. aut. akuz |
| `services::services.disable_sun_automation.description` | Vypne automatizaci slunce žaluzie. Zobrazený stav sleduje, co Miniserver vrátí. Pojmenova… | Vypne sluneční automatiku žaluzie. Zobrazený stav sleduje, co Miniserver vrátí. Pojmenova… | sl. aut. akuz |
| `services::services.disable_sun_automation.name` | Vypnout automatizaci slunce | Vypnout sluneční automatiku | sl. aut. akuz |
| `services::services.enable_sun_automation.description` | Zapne automatizaci slunce žaluzie. Zobrazený stav sleduje, co Miniserver vrátí. Pojmenova… | Zapne sluneční automatiku žaluzie. Zobrazený stav sleduje, co Miniserver vrátí. Pojmenova… | sl. aut. akuz |
| `services::services.enable_sun_automation.name` | Zapnout automatizaci slunce | Zapnout sluneční automatiku | sl. aut. akuz |
| `c4_finish::issues.takeover_rollback.description` | Převzetí vaší předchozí konfigurace Loxone je dokončeno. Dokud stará položka {legacy_doma… | Převzetí vaší předchozí konfigurace Loxone je dokončeno. Dokud stará položka {legacy_doma… | náprava->oprava |
| `c4_finish::issues.takeover_rollback.fix_flow.abort.rollback_failed` | Návrat nebyl dokončen; některé záznamy se možná již vrátily pod starou položku. Zvolte zn… | Návrat nebyl dokončen; některé záznamy se možná již vrátily pod starou položku. Zvolte zn… | náprava->oprava |
| `takeover::issues.takeover_finish.description` | Převzetí je dokončeno a nic již není propojeno se starou položkou Loxone. Zvolte Opravit … | Převzetí je dokončeno a nic již není propojeno se starou položkou Loxone. Zvolte Opravit … | náprava->oprava |
| `c4_finish::issues.takeover_rollback.description` | Převzetí vaší předchozí konfigurace Loxone je dokončeno. Dokud stará položka {legacy_doma… | Převzetí vaší předchozí konfigurace Loxone je dokončeno. Dokud stará položka {legacy_doma… | náprava->oprava |
| `c4_finish::issues.takeover_rollback.fix_flow.abort.not_available` | Tato náprava se již nevztahuje: převzetí není ve stavu, ve kterém lze návrat provést. | Tato oprava se již nevztahuje: převzetí není ve stavu, ve kterém lze návrat provést. | náprava->oprava |
| `c4_finish::issues.takeover_finish.fix_flow.abort.not_available` | Tato náprava se již nevztahuje: převzetí nebylo dokončeno, nebo je již uzavřeno. | Tato oprava se již nevztahuje: převzetí nebylo dokončeno, nebo je již uzavřeno. | náprava->oprava |
| `c4_finish::issues.takeover_rollback.fix_flow.abort.rollback_failed` | Návrat nebyl dokončen; některé záznamy se možná již vrátily pod starou položku. Zvolte zn… | Návrat nebyl dokončen; některé záznamy se možná již vrátily pod starou položku. Zvolte zn… | náprava->oprava |
| `config::config.error.user_disabled` | Tento uživatel Miniserveru je zakázán nebo platnost vypršela. Povolte jej v Loxone Config… | Tento uživatel Miniserveru je zakázán nebo platnost vypršela. Povolte jej v Loxone Config… | v Loxone Configu |
| `config::config.step.discovery_confirm.data_description.username` | Uživatel Miniserveru vytvořený v Loxone Config pro Home Assistant. Uživatelská jména rozl… | Uživatel Miniserveru vytvořený v Loxone Configu pro Home Assistant. Uživatelská jména roz… | v Loxone Configu |
| `config::config.step.setup.data_description.username` | Uživatel Miniserveru vytvořený v Loxone Config pro Home Assistant. Uživatelská jména rozl… | Uživatel Miniserveru vytvořený v Loxone Configu pro Home Assistant. Uživatelská jména roz… | v Loxone Configu |
| `config::config.step.user.data_description.username` | Uživatel Miniserveru vytvořený v Loxone Config pro Home Assistant. Uživatelská jména rozl… | Uživatel Miniserveru vytvořený v Loxone Configu pro Home Assistant. Uživatelská jména roz… | v Loxone Configu |
| `config_takeover::config.step.takeover_credentials.data_description.username` | Uživatel Miniserveru vytvořený v Loxone Config pro Home Assistant. Uživatelská jména rozl… | Uživatel Miniserveru vytvořený v Loxone Configu pro Home Assistant. Uživatelská jména roz… | v Loxone Configu |
| `cover::exceptions.sun_automation_unsupported.message` | Tento clonící prvek nemá sluneční automatiku: není v Loxone Config nastaven jako automati… | Tento clonící prvek nemá sluneční automatiku: není v Loxone Configu nastaven jako automat… | v Loxone Configu |
| `entry::exceptions.command_failed.message` | Miniserver odmítl příkaz. Zkontrolujte prvek v Loxone Config a zkuste to znovu. | Miniserver odmítl příkaz. Zkontrolujte prvek v Loxone Configu a zkuste to znovu. | v Loxone Configu |
| `entry::exceptions.control_locked_by_logic.message` | Prvek je uzamčen programem v Loxone Config a nepřijímá příkazy (důvod: {reason}). Zámek r… | Prvek je uzamčen programem v Loxone Configu a nepřijímá příkazy (důvod: {reason}). Zámek … | v Loxone Configu |
| `entry::exceptions.control_read_only.message` | Prvek je pro tohoto uživatele pouze pro čtení. Povolte pro něj příkazy v Loxone Config a … | Prvek je pro tohoto uživatele pouze pro čtení. Povolte pro něj příkazy v Loxone Configu a… | v Loxone Configu |
| `exceptions::exceptions.user_disabled.message` | Uživatel Miniserveru je zakázán nebo mu vypršela platnost. Povolte jej v Loxone Config a … | Uživatel Miniserveru je zakázán nebo mu vypršela platnost. Povolte jej v Loxone Configu a… | v Loxone Configu |
| `issues::issues.certificate_expired.description` | Miniserver hlásí, že jeho HTTPS certifikát vypršel. Šifrovaná připojení fungují dál, pouz… | Miniserver hlásí, že jeho HTTPS certifikát vypršel. Šifrovaná připojení fungují dál, pouz… | v Loxone Configu |
| `issues::issues.weak_password.description` | Miniserver označil heslo, kterým se tato integrace přihlašuje, jako nezabezpečené (`unsec… | Miniserver označil heslo, kterým se tato integrace přihlašuje, jako nezabezpečené (`unsec… | v Loxone Configu |
| `issues::issues.weak_password.fix_flow.step.init.description` | Nejprve nastavte v Loxone Config lepší heslo tohoto uživatele. Odeslání otevře formulář o… | Nejprve nastavte v Loxone Configu lepší heslo tohoto uživatele. Odeslání otevře formulář … | v Loxone Configu |
| `value_links::config.config_subentries.value_link.abort.value_link_no_targets` | Tento Miniserver nemá žádný virtuální vstup, do kterého by propojení mohlo zapisovat. Při… | Tento Miniserver nemá žádný virtuální vstup, do kterého by propojení mohlo zapisovat. Při… | v Loxone Configu |
| `config::config.error.firmware_unsupported` | Miniserver má firmware starší než {minimum_firmware}, který tato integrace nepodporuje. N… | Miniserver má firmware starší než {minimum_firmware}, který tato integrace nepodporuje. N… | pomocí Loxone Configu |
| `exceptions::exceptions.firmware_unsupported.message` | Miniserver má firmware starší než 10.2, který tato integrace nepodporuje. Aktualizujte Mi… | Miniserver má firmware starší než 10.2, který tato integrace nepodporuje. Aktualizujte Mi… | pomocí Loxone Configu |
| `issues::issues.firmware_unsupported.description` | Tento Miniserver odmítá spojení, protože jeho firmware je pod podporovaným minimem 10.2. … | Tento Miniserver odmítá spojení, protože jeho firmware je pod podporovaným minimem 10.2. … | pomocí Loxone Configu |
| `issues::issues.message_center_entry.description` | Miniserver hlásí otevřenou položku Centra zpráv se závažností chyba nebo kritická: ⏎  ⏎ `{mes… | Miniserver hlásí otevřenou položku Centra zpráv se závažností chyba nebo kritická: ⏎  ⏎ `{mes… | genitiv Loxone Configu |
| `climate::exceptions.building_protection_target_unverified.message` | Teploty ochrany budovy zatím nelze z Home Assistant měnit: jejich příkazy nejsou na Minis… | Teploty ochrany budovy zatím nelze z Home Assistantu měnit: jejich příkazy nejsou na Mini… | z Home Assistantu |
| `climate::exceptions.economy_offset_unverified.message` | Úsporné teploty zatím nelze z Home Assistant měnit: znaménko úsporných offsetů není na Mi… | Úsporné teploty zatím nelze z Home Assistantu měnit: znaménko úsporných offsetů není na M… | z Home Assistantu |
| `fan::exceptions.ventilation_profile_incomplete.message` | Ventilační profil „{profile}“ nemá ve svých nastaveních Loxone Config použitelné „{detail… | Ventilační profil „{profile}“ nemá ve svých nastaveních Loxone Config použitelné „{detail… | z Home Assistantu |
| `options::options.step.entities.data_description.fan_override_duration` | Jak dlouho vydrží rychlost ventilace nastavená z Home Assistant, než se ventilace vrátí d… | Jak dlouho vydrží rychlost ventilace nastavená z Home Assistantu, než se ventilace vrátí … | z Home Assistantu |
| `takeover::issues.takeover_finish.description` | Převzetí je dokončeno a nic již není propojeno se starou položkou Loxone. Zvolte Opravit … | Převzetí je dokončeno a nic již není propojeno se starou položkou Loxone. Zvolte Opravit … | z Home Assistantu |
| `climate::exceptions.legacy_room_controller_unverified.message` | Tento místní regulátor (první generace) je v Home Assistant pouze pro čtení: jeho příkazy… | Tento místní regulátor (první generace) je v Home Assistantu pouze pro čtení: jeho příkaz… | v Home Assistantu |
| `options::options.step.entities.data_description.climate_auto_mode` | Který automatický provozní režim si místní regulátor zvolí, když jej v Home Assistant nas… | Který automatický provozní režim si místní regulátor zvolí, když jej v Home Assistantu na… | v Home Assistantu |
| `unsupported::options.step.import.description` | Miniserver hlásí {total} vizualizovaných prvků; {imported} se importuje. Zaškrtněte místn… | Miniserver hlásí {total} vizualizovaných prvků; {imported} se importuje. Zaškrtněte místn… | v Home Assistantu |
| `climate::exceptions.legacy_room_controller_unverified.message` | Tento místní regulátor (první generace) je v Home Assistantu pouze pro čtení: jeho příkaz… | Tento pokojový regulátor (první generace) je v Home Assistantu pouze pro čtení: jeho přík… | pokojový regulátor |
| `options::options.step.entities.data_description.climate_auto_mode` | Který automatický provozní režim si místní regulátor zvolí, když jej v Home Assistantu na… | Který automatický provozní režim si pokojový regulátor zvolí, když jej v Home Assistantu … | pokojový regulátor |

## Verification (all `--frozen`, foreground)

| command | last line |
|---|---|
| `uv run --frozen pytest -q -p no:cacheprovider` | `2094 passed, 4 skipped, 7 warnings in 389.85s (0:06:29)` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `191 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 192 source files` |
| `uv run --frozen python scripts/build_strings.py --check --require-complete` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `uv run --frozen python scripts/gen_compat.py --check` | `docs/compatibility.md is current` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 62 modules.` |
| `uv run --frozen prek run --all-files` | every hook `Passed` (exit 0), last: `pytest (fast subset, no network) … Passed` |
| floor row (`scripts/check-aioloxone-ref.sh --path ../aioloxone` + `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q`) | `OK: aioloxone resolves to …/wt/T.1/aioloxone at 07220c9… == /Users/alexandergeeraerts/github/aioloxone@main`; `2094 passed, 4 skipped, 8 warnings in 383.49s (0:06:23)` |

## Integrator fixes at merge (Opus review, 2026-11-26)

The review verdict was MERGE-WITH-FIXES. Applied on this branch by the integrator:
cs/nl `{not_moved}` bullet subject agreement (muselo / ze) and wording; cs
`timed_switch_kind_unknown` meaning ("příkaz režimu schodiště"); remaining cs
"Loxone Configu" / "Home Assistantu" declensions; de `favorite_unknown` separable
prefix and two `{not_moved}` phrasings; cs `takeover_review` construction; nl
`weak_password` abort and `sys_info_refused` "opnieuw aanmelden"; cs
`legacy_field_device` verb agreement. One wrong "skipped" bullet (cs
`smartmacherei_not_supported`, which this package did fix) was removed.
