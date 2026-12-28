# SCIM-01: Kontenbereitstellung per SCIM 2.0 – Vorplanung

Stand: 25.12.2026. Status: Einführung beschlossen, Umsetzung als Phase 5 aus [sso-mfa-delegation-plan.md](sso-mfa-delegation-plan.md) am 25.12.2026 zurückgestellt. Die Ausnahme für den Maschinenzugang regelt die [ADR](../architecture/adr-scim-machine-access.md).

## 1. Wozu SCIM, wenn es OIDC schon gibt?

Mit OIDC entsteht ein Konto erst bei der ersten Anmeldung, und Gruppen ändern sich nur bei einer Anmeldung. Back-Channel-Logout (Phase 3) beendet Sitzungen, wenn der IdP ein Konto deaktiviert. Damit ist das größte Risiko, ein weiterlaufender Zugang nach dem Austritt, schon ohne SCIM abgedeckt.

SCIM bringt darüber hinaus:

- **Konten vor der ersten Anmeldung.** Die Jugendleitung kann Rollen prüfen und Konten mit Mitglieds- oder Portaldatensätzen verknüpfen, bevor sich jemand anmeldet.
- **Gruppenänderungen ohne Anmeldung.** Wird jemand im IdP aus `jf-wache1` entfernt, verliert er die Abteilungsrolle sofort und nicht erst beim nächsten Login.
- **Sauberes Deaktivieren** auch für Konten, die gerade keine Sitzung haben, samt Eintrag im Sicherheitslog.

Für kleine Installationen ist SCIM verzichtbar. Es lohnt sich bei Gemeinden mit mehreren Ortsfeuerwehren und zentraler Benutzerverwaltung, also genau bei Daniels Fall.

## 2. Rollen

```mermaid
flowchart LR
    idp["IdP als SCIM-Client<br/>(authentik SCIM-Provider)"]
    subgraph JF["JF-Manager als SCIM-Service-Provider"]
        ep["/api/v1/scim/v2/<br/>ServiceProviderConfig, Schemas,<br/>ResourceTypes, Users, Groups"]
        svc["scim/services/<br/>provisioning.py"]
        users[("CustomUser<br/>auth_source=oidc")]
        eg[("ExternalGroup<br/>+ Mitgliedschaften")]
        map["Gruppen-Mappings<br/>→ UserDepartmentRole"]
    end
    idp -- "Bearer-Token, nur /scim/v2/" --> ep
    ep --> svc
    svc --> users
    svc --> eg
    eg --> map
```

JF-Manager ist **Service Provider** (Server). Der IdP schickt Änderungen. JF-Manager fragt nie selbst beim IdP nach.

## 3. Welcher Provider für die lokale Entwicklung?

| Kandidat | SCIM-Richtung | Eignung |
| --- | --- | --- |
| **authentik** (SCIM-Provider) | ausgehend: schickt Benutzer und Gruppen an Anwendungen | **Empfehlung.** Ohne Enterprise-Lizenz mit Token-Anmeldung nutzbar (OAuth-Modus ist ab 2025.10 Enterprise). Läuft im Worker in Batches, nutzt PATCH für Gruppenmitgliedschaften, wenn das Ziel es meldet, sucht vorhandene Objekte per `userName`- bzw. `displayName`-Filter, prüft Ausgaben gegen das SCIM-Schema. Benutzerauswahl über die Zugriffsrichtlinien der Application. Und es ist der IdP, den Daniel einsetzt. |
| Keycloak 26.8 | eingehend: Keycloak ist selbst SCIM-Server (native SCIM-API seit 26.8 unterstützt) | ungeeignet als Client. Ausgehend nur über Erweiterungen von Dritten (z. B. keycloak-scim-outbound); ein Upstream-PR für ausgehendes SCIM ist experimentell und nicht gemergt. Nicht als Referenz verwenden. |
| scim2-tester / scim2-cli (python-scim) | Prüfwerkzeug gegen einen SCIM-Server | **Ergänzung für CI.** Prüft RFC 7643/7644-Konformität; `ScimServerContract` lässt sich als pytest-Suite einbinden, Abweichungen als Warnung oder Fehler. Läuft ohne Container. |
| Microsoft Entra ID | ausgehend | realistisch für spätere Kunden, braucht aber eine öffentlich erreichbare URL und einen Tenant. Nur als manueller Abnahmetest vor einer Veröffentlichung. |

Empfohlener Aufbau: authentik aus der Phase-0-Umgebung (`dev/sso/`) für das echte Zusammenspiel, scim2-tester in der normalen CI für die Konformität.

## 4. Maschinenzugang

AGENTS.md, Abschnitt 2: „Kein JWT, keine Token-Anmeldung, keine API-Keys.“ SCIM-Clients schicken ein Bearer-Token, authentik ohne Enterprise sogar nur ein festes Token. Dafür gibt es seit dem 22.12.2026 eine eng begrenzte Ausnahme. Verbindlich ist die [ADR](../architecture/adr-scim-machine-access.md); für die Umsetzung heißt das:

- Das Token gilt **ausschließlich** für den Pfadpräfix `/api/v1/scim/v2/`. Die Authentifizierungsklasse ist nicht in `DEFAULT_AUTHENTICATION_CLASSES` und wird nur von den SCIM-Views genutzt. Jeder andere Endpunkt lehnt das Token ab, und ein Test prüft das für alle registrierten Routen.
- Das Token steht für **keinen** Benutzer. `request.user` ist ein eigener, rechteloser Maschinenprinzipal. Die SCIM-Services prüfen statt Django-Modellrechten eine feste Fähigkeitsliste (Konten anlegen/ändern/deaktivieren, externe Gruppen pflegen).
- Erzeugen und Rotieren nur per `jfctl` (`jfctl sso scim-token rotate`), Anzeige genau einmal, in der DB nur als Hash (SHA-256 eines 256-Bit-Zufallswerts), Vergleich in konstanter Zeit. Die Oberfläche zeigt nur „gesetzt seit …, zuletzt benutzt …“.
- Optional IP-Erlaubnisliste (`SCIM_ALLOWED_IPS`), eigene Drossel, eigenes Audit-Log (`security.scim`, nur IDs und Operation).
- SCIM lässt sich nur einschalten, wenn OIDC aktiv ist. Konten aus SCIM haben kein Passwort und können sich nur über den IdP anmelden.

## 5. Abbildung auf das Datenmodell

| SCIM | JF-Manager | Regel |
| --- | --- | --- |
| `User.id` | `CustomUser.scim_id` (UUID, neu) | von JF-Manager vergeben |
| `User.externalId` | `CustomUser.oidc_subject` | **Bindeglied zu OIDC.** Im authentik-Provider per Property-Mapping so setzen, dass `externalId` dem `sub` des OIDC-Providers entspricht. Ob und wie das geht, ist der erste Punkt der Erprobung. Eine Bindung über E-Mail gibt es nicht. |
| `userName` | `username` | eindeutig, Filter `userName eq` Pflicht (authentik sucht so) |
| `name.givenName`, `name.familyName` | `first_name`, `last_name` | |
| `emails[primary]` | `email` | gilt als bestätigt, da vom IdP der Organisation |
| `active=false` | `is_active=False`, alle Sitzungen beenden | **Kein Löschen.** `DELETE` deaktiviert ebenfalls; Löschung und Anonymisierung laufen über die bestehenden Datenschutzabläufe (`privacy/`) |
| `Group` | `ExternalGroup(source="scim", external_id, display_name)` (neu) | nur Spiegel, vergibt selbst keine Rechte |
| `Group.members` | `ExternalGroupMembership` (neu) | |
| Mapping | bestehende Gruppen-Mappings, verallgemeinert: Treffer über externen Gruppennamen aus OIDC-Claim **oder** SCIM-Gruppe | ein Mapping-Modell für beide Quellen, `sync_external_groups(user, "scim", …)` |

Mitglieder (`members.Member`), Eltern und Portalkonten sind **nicht** Teil von SCIM. SCIM stellt nur Bedienerkonten bereit. Die Verknüpfung eines Kontos mit einem Mitgliedsdatensatz bleibt eine bewusste Handlung in JF-Manager.

### Abteilungen und Rechte

- SCIM ist organisationsweit. Ein Token kann nicht auf eine Abteilung beschränkt werden. Abteilungszugehörigkeit entsteht nur über Mappings, die in JF-Manager gepflegt werden.
- Mappings auf Rollen mit privilegierten Rechten (`PRIVILEGED_PERMISSIONS`, delegierende Leitungsrollen) brauchen ein ausdrückliches Kennzeichen `allows_privileged`. Es lässt sich nur mit Step-up setzen, und jede SCIM-Änderung, die darüber privilegierte Rechte vergibt, erzeugt einen Sicherheitslog-Eintrag und eine Benachrichtigung an die Systemadministration (asynchron über `notifications/`).
- `revoke_on_mismatch` wirkt bei SCIM sofort, bei OIDC wie bisher beim Login.

## 6. Abläufe

```mermaid
sequenceDiagram
    autonumber
    participant A as authentik (Worker)
    participant J as JF-Manager /scim/v2
    participant S as provisioning.py
    participant D as DB
    A->>J: GET /Users?filter=userName eq "max.m"
    J-->>A: 200 ListResponse (leer)
    A->>J: POST /Users {userName, externalId=sub, name, emails, active}
    J->>S: create_or_link(externalId)
    S->>D: CustomUser(auth_source=oidc, oidc_issuer, oidc_subject=externalId)
    J-->>A: 201 User {id}
    A->>J: PATCH /Groups/{id} add members [{value:id}]
    J->>S: update_membership
    S->>D: ExternalGroupMembership
    S->>D: Mappings → UserDepartmentRole (Transaktion)
    J-->>A: 200
    A->>J: PATCH /Users/{id} active=false
    J->>S: deactivate
    S->>D: is_active=False, Sitzungen löschen
    J-->>A: 200
```

Alle Schreibvorgänge laufen in `scim/services/` in einer Transaktion pro Anfrage, nie im View (AGENTS.md, Abschnitt 3). E-Mails oder Push gehen asynchron über den Worker.

## 7. Umfang der ersten Version

- Endpunkte: `ServiceProviderConfig`, `ResourceTypes`, `Schemas`, `Users` (GET Liste mit `filter` auf `userName`/`externalId`, GET, POST, PUT, PATCH, DELETE = deaktivieren), `Groups` (GET Liste mit `filter` auf `displayName`, GET, POST, PUT, PATCH für Mitglieder, DELETE).
- Nicht in V1: `/Bulk`, `/Me`, Sortierung, ETags, Enterprise-User-Erweiterung, Passwortänderung über SCIM (wird mit 400 abgelehnt).
- Paginierung nach SCIM (`startIndex`, `count`), nicht nach dem DRF-Format. Das ist eine begründete Abweichung von AGENTS.md, Abschnitt 3, die im Code dokumentiert wird.
- Neue App `backend/scim/` nach dem Schichtenschema (`api/viewsets`, `api/serializers`, `services`, `models`, `tests`). Registrierung über eine eigene URL-Datei unter `/api/v1/scim/v2/`, weil der SCIM-Pfadaufbau nicht zum DRF-Router passt.

## 8. Bibliothek

| Option | Bewertung |
| --- | --- |
| `scim2-models` (python-scim) + eigene schlanke DRF-Views | **Empfehlung.** Pydantic-Modelle für Schemas, Validierung und Serialisierung; Rechte, Transaktionen und Abteilungslogik bleiben vollständig bei uns. Passt zu `scim2-tester` aus demselben Projekt. |
| `django-scim2` (15five) | reif und gepflegt (letzte Aktivität 03/2026), aber nur PostgreSQL unterstützt (lokale Tests laufen auf SQLite) und mit eigener View-/Adapter-Struktur, die schlecht zu unseren Permission- und Service-Schichten passt. |
| Eigenbau ohne Bibliothek | zu viel Spezifikationsdetail (Filter-Grammatik, PATCH-Pfade); nur die Filter-Teilmenge selbst bauen, die authentik braucht, falls `scim2-models` sie nicht abdeckt. |

Vor der Umsetzung zu prüfen: Pflegezustand von `scim2-models` zum Zeitpunkt der Umsetzung und Lizenz (Apache-2.0 bei scim2-tester bestätigt).

## 9. Tests

- **Konformität:** `scim2-tester` als Teil der Backend-Tests (`ScimServerContract`), Abweichungen als Fehler.
- **Zusammenspiel:** in `dev/sso/` den authentik-SCIM-Provider als Backchannel-Provider an die Application „JF-Manager“ binden, Ziel `https://jf.localhost/api/v1/scim/v2/`, Token aus `jfctl`-Äquivalent für Dev (`manage.py scim_token --dev`, verweigert ohne `DEBUG`). Szenarien:
  1. Benutzer anlegen → Konto ohne Passwort, `oidc_subject` = OIDC-`sub`; anschließender OIDC-Login landet im selben Konto
  2. Gruppe zuweisen → Abteilungsrolle sofort da
  3. Gruppe entziehen mit `revoke_on_mismatch` → Rolle sofort weg
  4. Benutzer deaktivieren → `is_active=False`, Sitzung beendet
  5. Konto mit gleicher E-Mail existiert lokal → Konflikt (409), keine Verknüpfung
  6. Mapping auf privilegierte Rolle ohne `allows_privileged` → Mitgliedschaft gespeichert, Rolle **nicht** vergeben, Warnung
- **Abgrenzung:** SCIM-Token an jedem Nicht-SCIM-Endpunkt → 401/403 (Test iteriert über alle Routen); Sitzungscookie an SCIM-Endpunkten → abgewiesen.
- **Rechtematrix** nach AGENTS.md für die Einstellungsseite (Token-Status, Mapping-Kennzeichen): anonym, ohne Recht, Abteilungsrolle, berechtigt.

## 10. Offene Fragen für die Erprobung

1. Lässt sich in authentik `externalId` zuverlässig auf den OIDC-`sub` des Providers setzen (Subject-Modus „hashed user ID“ vs. „user UUID“)?
2. Schickt authentik bei Gruppenänderungen PATCH mit `members`-Pfad oder ganze Gruppen per PUT? Wie groß werden die Gruppen in Daniels Umgebung?
3. Wie verhält sich authentik, wenn JF-Manager eine Anlage ablehnt (409)? Gibt es Wiederholungen oder nur eine Warnung am Provider?
4. Reicht eine IP-Erlaubnisliste, oder soll zusätzlich mTLS über Caddy angeboten werden?

## Quellen

- authentik SCIM-Provider: https://docs.goauthentik.io/add-secure-apps/providers/scim/
- Keycloak 26.8 SCIM-API (eingehend): https://skycloak.io/blog/keycloak-26-8-scim-api-supported/ (Herstellerblog, vor Nutzung gegen die Keycloak-Release-Notes prüfen)
- scim2-tester: https://github.com/yaal-coop/scim2-tester, https://scim2-tester.readthedocs.io/
- django-scim2: https://github.com/15five/django-scim2
- RFC 7643 (SCIM Core Schema), RFC 7644 (SCIM Protocol)
