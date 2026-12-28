# Dokumentation und Benutzerhandbuch

Das [Benutzerhandbuch](handbook/index.md) beschreibt die täglichen Aufgaben und die Einrichtung in deutscher Sprache. Die Markdown-Version ist direkt auf GitHub lesbar; dieselben Inhalte bilden die navigierbare Website mit Suche.

| Bereich | Inhalt |
| --- | --- |
| [Grundlegende Konzepte](handbook/concepts.md) | Organisation, Abteilung, Konto, Rollen, Übungen und Speichern |
| [Jugendleiter / Bediener](handbook/operators/index.md) | Mitglieder, Eltern, Listen, Dienstbuch, Ausbildung, Inventar, Qualifikationen und E-Mail |
| [Administratoren](handbook/administrators/index.md) | Einrichtung, Konten, Rollen, Einstellungen und Integrationen |
| [Server & Operations](handbook/server/index.md) | Installation, Regelbetrieb, Sicherung, Update und Notfälle |
| [Auslieferung und Pflege](handbook/publishing.md) | Website bauen, ZIP ausliefern, GitHub Pages einrichten und Screenshots erneuern |

## Technische Referenzen im Repository

- [Entwicklungseinstieg](getting-started.md)
- [Architekturübersicht](architecture/overview.md), [Backend](architecture/backend-structure.md), [Frontend](architecture/frontend-structure.md)
- [Abteilungen und Berechtigungen](architecture/departments-and-permissions.md)
- [Globale Suche](architecture/global-search.md) mit Anleitung für neue Datentypen
- [SSO, MFA-Delegation und Step-up](architecture/sso-assurance.md) mit [Umsetzungsplan](planning/sso-mfa-delegation-plan.md), [SCIM-Vorplanung](planning/scim-preplanning.md) und [ADR zum Maschinenzugang](architecture/adr-scim-machine-access.md)
- [API-Referenz](api/reference.md)
- [Tests](development/testing.md) und [Build-Pipeline](development/build-pipeline.md)
- [Rollen und Upgrade bestehender Gruppen](domains/roles-and-permissions.md)
- [Konfiguration](domains/configuration.md) und [externe Synchronisation](domains/external-sync-spond.md)
- [Rückmeldungen für Eltern und Einträge im Portal](domains/parent-feedback.md)
- [Dokumentvorlagen für Urkunden und Serienbriefe](domains/document-templates.md)

## Betriebsreferenzen

- [Installation](operations/ops-install.md) und [Aufbau](operations/ops-overview.md)
- [jfctl-Befehle](operations/ops-jfctl.md)
- [Sicherung, Wiederherstellung und Updates](operations/ops-backup-restore-update.md)
- [Migration einschließlich Portainer](operations/ops-migration.md)
- [Releasepakete](operations/ops-release.md)
- [Produktionsvorgaben](operations/production-security.md), [Sitzungen und MFA](operations/session-auth.md), [Schlüsselrotation](operations/encryption-rotation.md)
- [Datenschutz (DSGVO)](privacy/README.md): Rollen, Verzeichnis, TOM, Betroffenenanfragen, Vorlagen; [Aufbewahrung und Löschung](operations/data-retention.md)
