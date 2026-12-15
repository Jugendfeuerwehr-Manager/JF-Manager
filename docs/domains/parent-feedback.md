# Rückmeldungen für Eltern und Einträge im Elternportal (#58)

Betreuende schreiben am Dienst eine Rückmeldung zu einem Kind, etwa für Kinder mit besonderem Förderbedarf. Eltern bekommen Push und E-Mail **ohne Inhalt** und lesen den Text im Elternportal. Technisch ist eine Rückmeldung ein **Eintrag** (`members.Event`) mit `parent_visible=True`; dieselbe Mechanik macht jeden anderen Eintrag für Eltern sichtbar.

## Ablauf

1. **Schreiben (vor Ort, Handy):** Dienst → Anwesenheit → Kommentar-Symbol an der Person. Das Formular schlägt einen Eintragstyp mit der Voreinstellung „Für Eltern“ vor; Datum und Dienst kommen vom Dienst. Text im Rich-Text-Editor (fett, kursiv, Listen, Links; keine Bilder).
2. **Benachrichtigen:** Beim ersten Sichtbarwerden setzt der Server `published_at` und meldet nach dem Commit `parent_note_published` an alle Portalkonten des Kindes (bzw. das eigene Konto des Mitglieds): Eingang/Glocke, Push und E-Mail. Titel und Mail nennen nur Vorname, Datum, Thema – nie den Text. Spätere Änderungen benachrichtigen nicht erneut.
3. **Lesen (Eltern):** Portal → **Rückmeldungen**, gefiltert auf das gewählte Kind; Link aus Mail und Push öffnet direkt dieses Kind. Eltern lesen ohne erneute Bestätigung; geprüft wird nur, dass das Kind zu ihrem Konto gehört.
4. **Verlauf (Betreuende):** Mitgliedsprofil → **Einträge** (Filter „Für Eltern“) und am Dienst (Anzahl am Kommentar-Symbol). Der Text ist verborgen; **Einblenden** verlangt eine Bestätigung wie bei Gesundheitsangaben (Passwort und zweiter Faktor, fünf Minuten gültig, eine frische Anmeldung zählt) und wird protokolliert.
5. **Bearbeiten und Löschen:** im Profil. Bearbeiten zeigt Eltern den neuen Text („bearbeitet“ ab einer Minute nach Veröffentlichung), Löschen entfernt ihn aus dem Portal. Beides wird protokolliert.

## Rechte

| Aktion | Benötigt (in der Abteilung des Mitglieds) |
| --- | --- |
| Eintrag anlegen / ändern | `members.add_event` / `members.change_event` |
| Eintrag für Eltern sichtbar machen, solche Einträge sehen, ändern, löschen, Text einblenden | zusätzlich `members.manage_parent_notes` („Kann Elternrückmeldungen lesen und schreiben“) |
| Eintrag löschen | `members.delete_event` – in keiner Standardrolle, wird bewusst einzeln vergeben |
| Eintragstyp als „Für Eltern“ voreinstellen | `members.change_eventtype` und `manage_parent_notes` in der Abteilung des Typs |
| Lesen im Portal | Portalzugang für das eigene Kind bzw. sich selbst |

Ohne `manage_parent_notes` sind Einträge für Eltern in Listen, Suche und Profil **nicht sichtbar** (nicht nur verborgen). Das Recht ist als sensibel markiert und setzt `view_event` voraus. Rollenvorlagen Jugendwart und Abteilungsjugendwart enthalten ab Version 12 die Blöcke `entry_editor` und `parent_note_writer`; bestehende Gruppen übernehmen das erst nach **Auf Standard zurücksetzen** und **Speichern**.

## Speicherung und Schutz

- Texte von Einträgen für Eltern liegen **immer** verschlüsselt in `notes_encrypted` (Fernet, wie Gesundheitsangaben).
- Interne Einträge: Einstellung **Datenschutz → Aufbewahrung und Verschlüsselung → „Texte interner Einträge verschlüsseln“** (Standard an). Umschalten stellt vorhandene Einträge per RQ-Job (`members.tasks.reroute_event_notes_job`) um. Verschlüsselte Texte sind in der Suche nicht auffindbar.
- HTML wird beim Speichern und Ausgeben mit `sanitize_note_html` bereinigt (p, br, strong, em, u, s, a, Listen, Zitat); Bilder, Skripte und Stile werden entfernt.
- Protokoll in `ExportAudit` (`object_type=members.member`): `parent_note_change`, `parent_note_view`, `parent_note_delete`. Die Datenauskunft enthält die Einträge mit Klartext (`verlauf`) und die Zugriffe (`zugriffe_elternrueckmeldungen`).
- Antworten mit Text tragen `Cache-Control: private, no-store`; das Portal verwirft Texte beim Verlassen der Seite.
- Eltern können die Benachrichtigungsart „Rückmeldungen zu Diensten und Einträgen“ unter **Profil → Mitteilungen** getrennt abschalten (E-Mail und Push).

## Schnittstellen

| Endpunkt | Zweck |
| --- | --- |
| `GET/POST/PATCH/DELETE /api/v1/events/` | Einträge; Filter `service`, `parent_visible`. Für Eltern sichtbare Einträge kommen mit `notes=null`, `concealed=true`, `has_text`. |
| `GET /api/v1/events/{id}/text/` | Klartext eines Eintrags für Eltern; Step-up, protokolliert |
| `PATCH /api/v1/event-types/{id}/` | `parent_visible` als Voreinstellung des Typs |
| `GET /api/v1/servicebook/services/{id}/` | `can_write_parent_notes` blendet das Kommentar-Symbol ein |
| `GET /api/v1/portal/feedback/?member=` | Rückmeldungen für ein eigenes Kind (paginiert, sonst 404) |

## Tests

- Backend: `backend/members/test_parent_notes.py` (anonym, fehlendes Recht, fremde Abteilung, berechtigt; Verschlüsselung, Step-up, Protokoll, Benachrichtigung einmalig und abschaltbar, Bereinigung, Portal, Einstellung).
- Browser: Szenario `feedback` in `scripts/e2e/regressions.cjs` vom Schreiben am Handy bis zum Lesen im Portal, Einblenden, Bearbeiten und Löschen.
