# Aufbewahrung und Löschung personenbezogener Daten

Die Anwendung löscht personenbezogene Daten nach festen oder einstellbaren Fristen (Art. 5 Abs. 1 e DSGVO). Alle Aufträge laufen nachts als Wartungs-Timer (`jfctl maintenance`, [maintenance.sh](../../ops/lib/maintenance.sh)).

## Einstellbare Fristen

Unter **Einstellungen → Datenschutz → Aufbewahrungsfristen**, Recht `settings_manager.change_privacy_settings`. Ausgeführt durch `purge_personal_data` täglich um 04:20 Uhr. Probelauf: `python manage.py purge_personal_data --dry-run`.

| Daten | Standard | Minimum | Was passiert |
| --- | --- | --- | --- |
| Beendete Portalzugänge | 180 Tage nach letzter Anmeldung | 30 | Deaktivierte Eltern-/Mitgliederkonten ohne verknüpften Datensatz werden gelöscht (mit Einwilligungsnachweisen und Sitzungen) |
| Deaktivierte Benutzerkonten | 365 Tage nach letzter Anmeldung | 90 | E-Mail, Adresse, Telefon, Bild und Signatur werden entfernt; Benutzername und Name bleiben für Verweise |
| Ehemalige Mitglieder | 365 Tage nach dem Austrittsdatum | 30 | Mitglied wird anonymisiert (siehe unten); die Leitung erhält 30 Tage vorher eine Aufgabe im Eingang |
| E-Mail-Verlauf | 365 Tage | 30 | Nachricht mit Empfängern, persönlichem Text und Anhängen wird gelöscht (laufende Sendungen ausgenommen) |
| Bestell-Benachrichtigungsprotokoll | 180 Tage | 7 | Protokollzeile mit Empfängeradresse wird gelöscht |
| Hängende Benachrichtigungs-E-Mails | 90 Tage | 7 | Nicht zustellbarer Ausgangseintrag samt Inhalt wird gelöscht |
| Hängende Push-Mitteilungen | 30 Tage | 7 | Nicht zustellbarer Ausgangseintrag wird gelöscht |
| Synchronisationsläufe | 90 Tage | 7 | Abgeschlossene Läufe mit Zusammenfassung und Fehlermeldung werden gelöscht |
| Änderungsprotokoll der Stammdaten | 730 Tage | 90 | Alte und neue Werte aus Portal- und Eigenänderungen werden gelöscht |
| Abmeldegrund „Krankheit“ | 90 Tage nach dem Dienst | 7 | Kategorie wird geleert; die Abmeldung selbst bleibt |
| Unfallmeldungen | 1827 Tage nach dem Unfall | 1827 | Abgeschlossene Meldung wird gelöscht, offene bleiben (Nachweisfrist fünf Jahre, DGUV Vorschrift 1, § 24) |

Wer nicht auf die Frist für deaktivierte Benutzerkonten warten will: Superuser entfernen ein Konto in der Benutzerverwaltung über **Entfernen** sofort ([users/services/account_removal.py](../../backend/users/services/account_removal.py), Step-up). Hängt nichts am Konto, wird es mit Rollen, Anmeldedaten und Einstellungen gelöscht. Verweisen Verläufe darauf (Buchungen, Inventuren, Bestellungen, Dienstbuch, Ausbildung, Admin-Protokoll …), wird es anonymisiert: Name „Ehemaliges Konto <ID>“, Kontaktdaten, Bild, Rollen, Gruppen, Zwei-Faktor, Passkeys, Sitzungen, Einstellungen und Einwilligungen werden entfernt, Benutzername und E-Mail werden frei. Das eigene Konto und Portalzugänge, die noch mit einer Person verknüpft sind, lassen sich so nicht entfernen; Letztere beendet man bei der Person. Bei LDAP- oder OIDC-Konten das Konto auch im Verzeichnis entfernen, sonst entsteht bei der nächsten Anmeldung ein neues.

## Feste Fristen

| Daten | Frist | Auftrag |
| --- | --- | --- |
| Abgelaufene Sitzungen und Geräteeinträge | bei Ablauf | `clearsessions` |
| Export-Auditeinträge | `AUDIT_RETENTION_DAYS`, Standard 180 Tage | `purge_export_audits` |
| Gespeicherte Buchungsantworten (Inventar) | 30 Tage | `purge_booking_requests` |
| Erledigte Aufgaben und gelesene Hinweise im Eingang | 180 Tage | `purge_inbox` |
| Kurztexte zu Ab- und Absagen (Mitglieder und Betreuende) | 90 Tage nach dem Dienst | `purge_registration_notes` |
| Vermerke über versendete Erinnerungen | 90 Tage nach dem Dienst | `purge_registration_notes` |
| Kalender-Abos | 180 Tage ohne Abruf; sofort beim Widerrufen oder Deaktivieren des Kontos | `purge_registration_notes` bzw. sofort |
| Elternzugang | endet, wenn kein minderjähriges Kind mehr verknüpft ist (volljährig, ausgetreten oder entfernt) | `portal_access_lifecycle` |
| Portalzugang ohne Datensatz | endet sofort beim Löschen des Datensatzes, sonst im nächtlichen Lauf | Signal bzw. `portal_access_lifecycle` |
| Zugriffsprotokolle (Webserver) | 14 Tage | logrotate bzw. Docker-Größenlimit ([production-security.md](production-security.md)) |

## Sicherungen

Gelöschte Daten bleiben in Sicherungen bis zu deren eigenem Ablauf erhalten: 7 tägliche, 4 wöchentliche und 6 monatliche Stände ([ops-backup-restore-update.md](ops-backup-restore-update.md)), also bis zu etwa sechs Monate. Nach einer Wiederherstellung führt der nächste nächtliche Lauf die Fristen erneut aus.

## Austritt, Anonymisierung und Löschen von Mitgliedern

- **Austrittsdatum** (`left_at`) im Mitgliederformular setzen. Es startet die Frist und ist unabhängig vom frei wählbaren Status. Leeren bei Wiedereintritt.
- **Anonymisieren** (Aktion im Mitgliederprofil oder automatisch nach Frist, Recht `members.anonymize_member`): Name wird zu „Ehemaliges Mitglied #ID“. Gelöscht werden Kontaktdaten, Adresse, Bemerkungen, Ausweisnummer, Bild, Anhänge, Verlaufseinträge, Notizen an Listen, Qualifikationen und Bestellungen, Abmeldegründe, Einwilligungen, E-Mail-Empfängerkopien, Änderungsprotokoll, Eingangstitel, Verknüpfungen zur Synchronisation und Namen in Inventarbuchungen. Elternteile ohne weiteres Kind werden gelöscht. Erhalten bleiben Geschlecht, Jahrgang (Geburtstag auf 1. Januar), Ein- und Austritt, Abteilungen, Gruppe, Status, Anwesenheit und Qualifikationen. Anonymisierte Mitglieder erscheinen nicht mehr in der Mitgliederliste (`?include_anonymized=true` zeigt sie).
- **Löschen** (Recht `members.delete_member`) entfernt das Mitglied und dieselben Spuren vollständig. Einsatzberichte und Atemschutznachweise bleiben vollständig: Beim Anonymisieren und beim Löschen geht der Name an den Einsatz über, die Verknüpfung zum Mitglied entfällt. Nach der Frist `operation_name_days` (Standard und Minimum 3.653 Tage, also zehn Jahre nach dem Einsatz) steht dort „Ehemaliges Mitglied N“. Den Einsatz selbst löscht kein Auftrag. Namen in frei geschriebenen Berichtstexten bleiben stehen.
- **Synchronisation:** Ein Abgleich mit Spond oder Hi-Org legt eine Person, die in der Quelle noch existiert, neu an. Vor dem Anonymisieren oder Löschen die Person deshalb in der Quelle entfernen.
