# ADR: Maschinenzugang für SCIM

Status: angenommen am 22.12.2026 (Lukas Bisdorf). Bezug: Issue #77, [SCIM-Vorplanung](../planning/scim-preplanning.md).

## Kontext

JF-Manager kennt nur Cookie-Sitzungen. AGENTS.md, Abschnitt 2, verbietet Token-Anmeldung und API-Keys. SCIM ist eine Server-zu-Server-Schnittstelle: Der Identity Provider legt Konten an, ändert Gruppen und deaktiviert Konten, ohne dass ein Browser beteiligt ist. authentik schickt dafür ein festes Bearer-Token, der OAuth-Modus ist dort Enterprise-Kunden vorbehalten.

## Entscheidung

SCIM wird eingeführt. Dafür gibt es genau eine Ausnahme von der Regel „nur Cookie-Sitzungen“, mit diesen Grenzen:

1. Das Token gilt nur unter `/api/v1/scim/v2/`. Die Authentifizierungsklasse steht nicht in `DEFAULT_AUTHENTICATION_CLASSES` und wird nur von den SCIM-Views verwendet.
2. Das Token steht für kein Benutzerkonto und trägt keine Django-Rechte. Es darf Konten anlegen, ändern und deaktivieren sowie externe Gruppen pflegen, sonst nichts. Mitglieder-, Eltern- und Portaldaten sind nicht erreichbar.
3. SCIM bearbeitet nur Konten mit `auth_source=oidc`. Lokale Konten und LDAP-Konten kann es weder lesen noch ändern noch verknüpfen.
4. Token erzeugen, rotieren und widerrufen geht nur über `jfctl`. Das Token hat 256 Bit Zufall, wird einmal angezeigt und nur als Hash gespeichert.
5. SCIM ist ab Werk aus und setzt aktives OIDC voraus.
6. `is_staff` und `is_superuser` sind über SCIM nicht setzbar. Rollen mit privilegierten Rechten entstehen nur über Zuordnungen, die in JF-Manager ausdrücklich dafür freigegeben wurden.
7. Eigene Drosselung und eigenes Sicherheitslog (`security.scim`, nur IDs und Operation), optional eine IP-Erlaubnisliste.

Andere Maschinenzugänge sind damit nicht erlaubt. Jeder weitere braucht eine eigene ADR.

## Folgen

- Ein gestohlenes Token kann Konten anlegen und sperren und Gruppen ändern. Es kann keine Personendaten von Mitgliedern lesen und keine Superuser erzeugen. Beim Verdacht genügt eine Rotation per `jfctl`.
- Ein Test läuft über alle registrierten Routen und stellt sicher, dass das Token außerhalb von SCIM abgewiesen wird. Er gehört zum ersten SCIM-PR.

## Verworfen

- **Nur OIDC und Back-Channel-Logout:** deckt gesperrte Konten ab, aber weder Konten vor der ersten Anmeldung noch Gruppenänderungen ohne Anmeldung.
- **Nur OAuth oder mTLS:** würde authentik ohne Enterprise-Lizenz ausschließen bzw. ist dort ungeprüft. mTLS bleibt als zusätzliche Option offen.
