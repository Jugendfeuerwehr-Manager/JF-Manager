# SSO, MFA-Delegation und Step-up: Architekturmodell

Stand: 22.12.2026, Grundlage `main` nach v3.11.0. Bezug: Issue #77. Umsetzungsplan: [../planning/sso-mfa-delegation-plan.md](../planning/sso-mfa-delegation-plan.md), SCIM: [../planning/scim-preplanning.md](../planning/scim-preplanning.md).

Dieses Dokument beschreibt, wie JF-Manager die zweite Anmeldestufe und das Step-up an einen externen Identity Provider (IdP) wie Keycloak oder authentik abgeben kann, ohne die Entscheidung über Rechte aus der Hand zu geben. Abschnitt 2 beschreibt den Stand vor Issue #77, ab Abschnitt 3 folgt der Zielzustand.

**Gebaut sind Phase 1 bis 4:** Vertrauensstufen, Delegation bei der Anmeldung, Bestätigung beim IdP im Popup, einstellbare Zeiten, Back-Channel-Logout, Höchstdauer für SSO-Sitzungen und der Einrichtungsassistent mit Probeanmeldung. **Noch nicht gebaut** ist SCIM; es ist seit dem 25.12.2026 zurückgestellt.

## 1. Leitsätze

1. **JF-Manager entscheidet, der IdP weist nach.** Welche Stufe eine Anmeldung oder Aktion braucht, legt allein das Backend fest. Der IdP liefert nur den Nachweis (`acr`, `amr`, `auth_time`) in einem signierten ID-Token. Fehlt der Nachweis oder ist er zu schwach, gilt die Stufe als nicht erreicht.
2. **Schutz abschalten oder abgeben nur mit Serverzugang.** Die Delegation an den IdP und das Abschalten der MFA-Pflicht gehen nur über `jfctl` bzw. `app.env`. **Zeiten** sind dagegen in der Oberfläche einstellbar, aber nur innerhalb fester Grenzen im Code (Abschnitt 6). Der Betrieb kann sie per Umgebungsvariable festlegen; die Oberfläche zeigt sie dann gesperrt an (bestehendes Muster `source: environment, locked: true` aus `settings_manager/runtime_policy.py`).
3. **Feste Untergrenzen bleiben Code.** Privilegierte Konten (Superuser, Staff, Rechteverwaltung, delegierende Leitungsrollen) brauchen bei jeder Anmeldung einen frischen zweiten Faktor. Step-up für rechteerweiternde Aktionen und Exporte bleibt Pflicht. Beides lässt sich nicht abschalten; einstellbar ist nur, wie lange eine Bestätigung gilt (1 bis 15 Minuten).
4. **Keine Einzelausnahmen.** Es gibt keinen Schalter „MFA aus für Person X“. Wer weniger Faktoren braucht, bekommt das über seine Rolle (kein Zugriff auf Mitgliederdaten) oder über die Richtlinie seines IdP. Pro-Person-Schalter werden erfahrungsgemäß aus Bequemlichkeit gesetzt und nie wieder entfernt.
5. **Nur Cookie-Sitzungen.** Der Browser bekommt nie Tokens des IdP. Die einzige geplante Ausnahme vom Token-Verbot ist der SCIM-Zugang des IdP. Seine Grenzen stehen in der [ADR zum Maschinenzugang](adr-scim-machine-access.md).

## 2. Ausgangslage (v3.11.0, vor Phase 1)

| Baustein | Datei | Was er heute tut |
| --- | --- | --- |
| OIDC-Login | `users/oidc_views.py` | Authorization Code + PKCE S256, `state`/`nonce` in der Sitzung, einmalig, 300 s gültig; ID-Token nur asymmetrisch signiert; Endpunkte nur per HTTPS auf dem Issuer-Host |
| Kontozuordnung | `users/oidc_backend.py` | Bindung über `iss` + `sub`, keine automatische Verknüpfung per E-Mail; Gruppen → `OIDCGroupMapping` → Abteilungsrollen (`sync_external_groups`) |
| IdP-MFA anerkennen | `OIDCConfig.trust_provider_mfa` | Ein `amr`-Wert aus RFC 8176 (`mfa`, `otp`, `hwk` …) ersetzt den lokalen zweiten Faktor bei der Anmeldung. Kein `acr`, kein `auth_time`, keine Frischeprüfung |
| MFA-Pflicht | `users/mfa_policy.py` | Pflicht für privilegierte Konten und (abschaltbar per `MFA_REQUIRED_FOR_MEMBER_DATA`) für alle, die Mitgliederdaten lesen. `MFAPolicyMiddleware` sperrt Sitzungen ohne Nachweis |
| Step-up | `users/step_up.py`, `users/mfa_views.py` | `RecentReauthentication`, `StepUpForWrites`, `StepUpForExports`; Bestätigung mit Passwort und ggf. TOTP/Passkey, 300 s gültig |
| Step-up für SSO-Konten | `ReauthenticateView` | Ohne lokales MFA kommt `sso_reauthentication_required`; das Frontend schickt zur erneuten SSO-Anmeldung. **Lücke:** der IdP meldet per SSO-Cookie meist stumm wieder an, ohne nachzufragen. Das gilt trotzdem als frische Bestätigung (`start_session_clock` setzt `REAUTH_KEY`) |
| Sitzungsdauer | `users/session_policy.py` | Zwei Profile (normal: 30 Tage Leerlauf / 90 Tage absolut; privilegiert: 8 h / 8 h), DB-Wert mit Umgebungs-Sperre |
| Geräte | `users/devices.py`, `UserSession` | Liste angemeldeter Browser, einzeln beendbar. Kein Gerätevertrauen |
| Abmeldung beim IdP | – | **Fehlt.** Ein beim IdP gesperrtes Konto behält seine JF-Sitzung bis zu 90 Tage |

## 3. Systemkontext

```mermaid
flowchart LR
    subgraph Browser
        spa["Vue-SPA<br/>Cookie-Sitzung + CSRF"]
    end
    subgraph JF["JF-Manager (eine Installation)"]
        api["Django/DRF<br/>/api/v1/…"]
        db[("PostgreSQL")]
        rq["RQ-Worker"]
    end
    idp["Identity Provider<br/>Keycloak · authentik · Entra · Nextcloud"]
    ops["Betrieb<br/>jfctl / app.env"]

    spa -- "XHR mit Sitzungscookie" --> api
    spa -- "Redirect: Login / Step-up" --> idp
    idp -- "Redirect mit Code" --> api
    api -- "Code → ID-Token (Back-Channel)" --> idp
    idp -- "Back-Channel-Logout (POST)" --> api
    idp -. "SCIM 2.0 (Phase 5)" .-> api
    api --> db
    api --> rq
    ops -- "Lockerungen freischalten" --> api
```

## 4. Vertrauensstufen (Assurance)

Intern rechnet JF-Manager mit drei Stufen. Sie lehnen sich an NIST SP 800-63B an, ohne den Anspruch einer Zertifizierung.

| Stufe | Bedeutung | Lokal erreicht durch | Über IdP erreicht durch |
| --- | --- | --- | --- |
| `aal1` | ein Faktor | Passwort, LDAP | gemapptes `acr` der Stufe 1, oder gültiges ID-Token ohne MFA-Nachweis |
| `aal2` | zwei Faktoren | Passwort + TOTP/Passkey, Passkey-Anmeldung | gemapptes `acr` der Stufe 2; ersatzweise `amr` mit MFA-Wert (nur Modus `provider_amr`) |
| `aal2_fresh` | zweiter Faktor gerade eben geprüft; gilt für die Step-up-Frist (Standard 300 s) | Step-up-Dialog | Stufe 2 **und** neues `auth_time`, angefordert mit `max_age=10` |

`auth_time` allein genügt nicht: Es belegt, dass sich die Person gerade angemeldet hat, aber nicht womit. Welche Kombination einen frischen zweiten Faktor wirklich belegt, ist gemessen (Abschnitt 4.3).

Die Sitzung speichert nur, was für Entscheidungen gebraucht wird:

```python
session["_auth_assurance"] = {"level": "aal2", "source": "oidc"}  # wer den Faktor geprüft hat
session[MFA_VERIFIED_KEY] = …  # wann der zweite Faktor zuletzt nachgewiesen wurde
session[REAUTH_KEY] = …        # wann zuletzt bestätigt wurde
```

Rohwerte des IdP (`acr`, `amr`, `auth_time`) werden ausgewertet und nicht gespeichert. Die Quelle zählt: Nimmt der Betrieb die Delegation zurück, gilt ein Nachweis des IdP auch in laufenden Sitzungen nicht mehr.

### 4.1 Welche Stufe braucht eine Anfrage?

```mermaid
flowchart TD
    start(["Anfrage mit Sitzung"]) --> priv{"privilegiertes Konto?"}
    priv -- ja --> loginP{"Login-Nachweis aal2<br/>und frisch beim Login?"}
    loginP -- nein --> deny1["Sitzung verwerfen,<br/>erneut anmelden"]
    loginP -- ja --> action
    priv -- nein --> md{"liest Mitgliederdaten<br/>und MFA_REQUIRED_FOR_MEMBER_DATA?"}
    md -- ja --> l2{"Sitzung ≥ aal2 und<br/>Wiederholfrist nicht abgelaufen?"}
    l2 -- nein --> enrol["403 mfa_setup_required bzw.<br/>mfa_reverification_required"]
    l2 -- ja --> action
    md -- nein --> action{"Aktion verlangt Step-up?<br/>(Rechte, Exporte, Sicherheit)"}
    action -- nein --> ok(["erlaubt, sofern Modell-/Abteilungsrecht"])
    action -- ja --> fresh{"aal2_fresh innerhalb<br/>der Step-up-Frist?"}
    fresh -- ja --> ok
    fresh -- nein --> su["403 reauthentication_required<br/>mit Methode local oder provider"]
```

Die Rechteprüfung (`CustomDefaultPermissions`, Abteilungsrollen) läuft wie heute vor der Step-up-Prüfung. Wer kein Recht hat, bekommt ein schlichtes 403 statt einer Aufforderung zur Bestätigung.

### 4.2 MFA-Modi pro OIDC-Konfiguration

Das Feld `trust_provider_mfa` wird durch `mfa_mode` ersetzt (Datenmigration: `true` → `provider_amr`, `false` → `local`).

| `mfa_mode` | Login-Nachweis | Step-up | Lokales MFA für SSO-Konten | Freischaltung |
| --- | --- | --- | --- | --- |
| `local` (Standard) | ID-Token = `aal1`, zweiter Faktor in JF-Manager | lokaler Dialog (TOTP/Passkey) | Pflicht nach Rolle, Einrichtung in JF-Manager | keine |
| `provider_amr` | `amr` mit MFA-Wert = `aal2` | Redirect mit `max_age=10`, Prüfung `auth_time` und `amr` | ausgeblendet und serverseitig gesperrt | `OIDC_ALLOW_MFA_DELEGATION=true` |
| `provider_acr` | gemapptes `acr` (Tabelle `OIDCAcrMapping`) | Redirect mit `acr` Stufe 2 als `claims`-Parameter (`essential: true`) + `max_age=10`, per PAR, wenn der IdP es anbietet | ausgeblendet und serverseitig gesperrt | `OIDC_ALLOW_MFA_DELEGATION=true` |

`provider_acr` ist der Modus für Keycloak, `provider_amr` der für authentik. authentik kennt keine Stufen (`acr` ist dort eine feste Konstante, ACR-Step-up ist noch offen: goauthentik/authentik #14440, #24270), meldet aber `amr` zuverlässig.

Bei jedem delegierten Modus gilt: **JF-Manager prüft den zurückgegebenen Wert, nicht den angefragten.** Wer im Browser `acr_values=bronze` in die URL schreibt, bekommt ein Token mit `acr=bronze`. JF-Manager weist es für eine Stufe-2-Aktion ab.

### 4.3 Gemessenes Verhalten

Gemessen am 22.12.2026 mit Keycloak 26.8.4 und authentik 2026.11.1. Rohdaten: [`dev/sso/claims-matrix.md`](../../dev/sso/claims-matrix.md), wiederholbar mit `make sso-probe`.

| Frage | Keycloak | authentik |
| --- | --- | --- |
| Zweiter Faktor ohne besondere Anfrage | nein, nur Passwort (`aal1`). JF-Manager muss Stufe 2 anfordern | ja, wenn der Flow ihn verlangt |
| Nachweis | `acr` nach Zuordnung im Realm; `amr` nur mit eigenem Mapper und Referenzwerten | `amr` enthält `mfa` |
| IdP merkt sich den Faktor, normale Anmeldung | meldet weiter `aal2`, `auth_time` bleibt alt | **meldet nach neuer Anmeldung nur `pwd`**, also `aal1` |
| `max_age=0`, `prompt=login` | fragt Passwort und Faktor neu ab, auch wenn er gemerkt ist | **wirkt nur beim ersten Mal je Sitzung**, danach kommt ohne Rückfrage ein Token mit altem `auth_time` |
| `max_age=10` | fragt jedes Mal alles neu ab | fragt jedes Mal neu ab |
| Unbekannter `acr`-Wert | wird ignoriert, Ergebnis `aal1` | wird ignoriert |
| Kein Faktor eingerichtet, Stufe 2 verlangt | bietet nach dem Passwort die Einrichtung an | je nach Einstellung der Stage |
| Abmeldung beim IdP | Back-Channel-Logout nach 0,3 bis 6,5 s | nach 3 bis 13 s (über den Worker) |
| Konto deaktiviert | **kein Logout.** Erst „alle Sitzungen abmelden“ löst ihn aus | Back-Channel-Logout |
| PAR | ja | nein |
| Popup | keine `Cross-Origin-Opener-Policy`, `BroadcastChannel` kommt an | ebenso |
| `email_verified` ab Werk | Wert des Kontos | **immer `false`**; ohne eigene Zuordnung lehnt JF-Manager neue Konten ab |

Daraus folgt für JF-Manager:

1. **Step-up verlangt `max_age=10`**, nie 0 und nie nur `prompt=login`. Angenommen wird nur `auth_time ≥ Start − 10 s` zusammen mit Stufe 2.
2. **Bei Keycloak dürfen die Parameter nicht über den Browser laufen.** Entfernt jemand `max_age` aus der URL, während die Passwortstufe abgelaufen und der Faktor noch gemerkt ist, genügt das Passwort, und das Token meldet trotzdem Stufe 2 mit neuem `auth_time` (Szenario 13). JF-Manager sendet sie deshalb per PAR (RFC 9126). `nonce` ist dann im Browser nicht sichtbar, und eine selbst gebaute Anfrage scheitert an der Prüfung. Zusätzlich empfiehlt der Assistent „Max Age“ 0 für Stufe 2.
3. **Bei authentik muss die „Last validation threshold“ im Flow für JF-Manager 0 sein.** Sonst zählt eine Anmeldung mit gemerktem Faktor nur als Stufe 1. Das ist sicher, sperrt aber Konten mit MFA-Pflicht aus.
4. **Ein in Keycloak deaktiviertes Konto bleibt in JF-Manager angemeldet**, bis die Sitzungen dort abgemeldet werden oder die SSO-Höchstdauer abläuft. Anleitung und Assistent müssen darauf hinweisen.

### 4.4 IdPs ohne `auth_time`

In den delegierten Modi ist `auth_time` Pflicht; fehlt es, gilt die Anmeldung als `aal1`. Im Modus `local` zählt eine Anmeldung ohne `auth_time` (z. B. Nextcloud) weiter als Bestätigung. Sonst könnten diese Konten nicht einmal einen eigenen zweiten Faktor einrichten. Liefert der IdP `auth_time`, muss es innerhalb der Step-up-Frist liegen.

## 5. Abläufe

### 5.1 Anmeldung über den IdP

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser/SPA
    participant J as JF-Manager
    participant I as IdP
    B->>J: GET /auth/oidc/login/?next=/members
    J->>J: state, nonce, PKCE, Zielstufe in Sitzung
    Note over J: Mindeststufe aus Richtlinie. Ob das Konto<br/>privilegiert ist, steht erst nach dem Token fest
    J-->>B: authorization_url
    B->>I: Authorize (acr_values, max_age, PKCE)
    I->>I: IdP-Richtlinie: Passwort, ggf. OTP/WebAuthn,<br/>ggf. Geräte-Gedächtnis des IdP
    I-->>B: 302 → /auth/oidc/callback?code&state
    B->>J: Callback
    J->>I: Token-Endpunkt (code, verifier, Client-Secret)
    I-->>J: id_token
    J->>J: Signatur, iss, aud, exp, nonce, auth_time, acr/amr prüfen
    J->>J: Konto über iss+sub, Gruppen → Rollen
    alt Stufe reicht für Konto
        J->>J: login(), _auth_assurance, sid → UserSession
        J-->>B: 302 /auth/oidc/callback?result=ok
    else Konto braucht mehr als nachgewiesen
        J-->>B: 302 zweiter Authorize-Request mit Stufe 2 (höchstens einmal)
        Note over B,J: danach reicht die Stufe oder<br/>result=assurance_insufficient, kein Login
    else Modus local und MFA eingerichtet
        J->>J: Pending-Login wie heute
        J-->>B: 302 result=mfa_required
    end
```

Welche Stufe ein Konto braucht, steht erst nach dem Token fest, also nach dem Konto-Lookup. Reicht der Nachweis nicht, startet JF-Manager **einmal** automatisch einen zweiten Authorize-Request:

- normale Konten mit MFA-Pflicht: Stufe 2. Keycloak fragt dann nur noch nach dem Code.
- privilegierte Konten: immer Stufe 2 mit `max_age=10`, also wie ein Step-up. Weder eine alte SSO-Sitzung noch ein gemerkter Faktor beim IdP reicht.

Scheitert auch der zweite Request, endet die Anmeldung mit einem klaren Fehlercode. Konten ohne MFA-Pflicht werden nie nach einem Code gefragt.

### 5.2 Delegiertes Step-up

Die SPA wiederholt eine abgelehnte Anfrage automatisch, sobald der Dialog bestätigt ist (`api/index.ts`, `_stepUpRetried`). Ein voller Redirect würde den Zustand der SPA verwerfen. Deshalb läuft das delegierte Step-up in einem Popup, sofern Browser und IdP das zulassen. Sonst folgt ein voller Redirect, und die Person wiederholt die Aktion danach selbst.

Beide Wege nutzen `GET /auth/oidc/login/?confirm=1` und den vorhandenen Callback, das Popup mit `popup=1`. Ein eigener Callback hätte bei jedem IdP eine zweite Redirect-URI verlangt. Der Merker steht im Flow der Sitzung und bestimmt nur, auf welcher Seite der Callback endet. Angemeldete Person, Session-Key und Rollen bleiben unverändert.

```mermaid
sequenceDiagram
    autonumber
    participant S as SPA (Hauptfenster)
    participant P as Popup
    participant J as JF-Manager
    participant I as IdP
    S->>J: PATCH /api/v1/admin/users/12/
    J-->>S: 403 reauthentication_required
    S->>P: window.open (leer, direkt im Klick)
    S->>J: GET /auth/session/ → letzte Bestätigung
    S->>J: GET /auth/oidc/login/?confirm=1&popup=1
    J->>J: Flow in der Sitzung: state, nonce, PKCE,<br/>started_at, Konto, popup
    J-->>S: authorization_url (Stufe 2, max_age=10, per PAR)
    S->>P: Weiterleitung zum IdP
    P->>I: Authorize
    I->>I: erneute Faktorprüfung
    I-->>P: 302 /auth/oidc/callback
    P->>J: Callback
    J->>I: Token-Endpunkt
    I-->>J: id_token
    J->>J: wie Login, zusätzlich:<br/>sub == gebundenes sub der Sitzung<br/>auth_time ≥ started_at − 10 s<br/>Stufe 2 laut acr bzw. amr
    J->>J: REAUTH_KEY = jetzt (kein neuer Login, kein Key-Wechsel)
    J-->>P: 302 → /auth/oidc/step-up/done (SPA-Seite)
    P-->>S: BroadcastChannel „fertig“, Popup schließt
    S->>J: GET /auth/session/
    J-->>S: step_up_confirmed_at ist neuer als vorher
    S->>J: PATCH wiederholen
    J-->>S: 200
```

Sicherheitsdetails:

- Der Step-up-Callback ändert die angemeldete Person nie. Liefert der IdP ein anderes `sub` (etwa weil im Popup ein anderes Konto gewählt wurde), wird abgebrochen und nichts gesetzt.
- **Das Hauptfenster vertraut nicht der Nachricht, sondern dem Server.** Die Nachricht ist nur ein Anstoß. Danach fragt die SPA den Sitzungsstatus ab. Eine gefälschte Nachricht bewirkt nichts.
- **Popup und COOP:** JF-Manager setzt selbst `Cross-Origin-Opener-Policy: same-origin`. Sobald das Popup zum IdP wechselt, trennt der Browser es vom Hauptfenster: `window.opener` und `postMessage` fallen aus, und `popup.closed` meldet fälschlich „geschlossen“. Die SPA wertet das Fenster deshalb nicht aus. `BroadcastChannel` hängt nicht daran, weil Hauptfenster und Abschlussseite dieselbe Origin haben. Geht die Nachricht verloren, prüft die SPA beim Zurückkehren ins Fenster den Sitzungsstatus. Gemessen in Chrome; Firefox, Safari und PWA stehen aus.
- **Rückfall auf den vollen Redirect:** wenn `window.open` nichts liefert oder die Bestätigung scheitert, nach 15 s als Angebot „Im selben Fenster fortfahren“, und immer in der installierten App auf iOS, weil neue Fenster dort im getrennten Safari landen können. Das Popup öffnet nur nach einem Klick im Dialog, sonst blockiert es der Browser.
- Angefordert wird mit `max_age=10`, bei Keycloak per PAR (Begründung in 4.3). Die harte Prüfung ist `auth_time` zusammen mit Stufe 2.

### 5.3 Back-Channel-Logout und Sitzungsende

```mermaid
sequenceDiagram
    autonumber
    participant I as IdP
    participant J as JF-Manager
    participant D as DB (sessions, UserSession)
    I->>J: POST /api/v1/auth/oidc/backchannel-logout/ (logout_token)
    J->>J: JWT prüfen: Signatur (JWKS), iss, aud, iat, jti,<br/>events enthält backchannel-logout, kein nonce
    J->>J: jti im Cache? → 400 (Replay)
    alt Token nennt sid
        J->>D: Sitzungen mit UserSession.oidc_sid = sid löschen<br/>(und passendem sub, falls genannt); läuft dort eine<br/>Bestätigung: nur Frist setzen
        J->>J: sid 15 min merken, falls die Anmeldung<br/>noch auf den lokalen zweiten Faktor wartet
    else nur sub
        J->>D: alle Sitzungen des SSO-Kontos iss+sub löschen
    end
    J-->>I: 200 (Cache-Control: no-store)
```

authentik verschickt den Logout auch beim Deaktivieren eines Kontos. Keycloak tut das nur beim Abmelden der Sitzungen, nicht beim Deaktivieren (4.3). Für diesen Fall und für IdPs ohne Back-Channel-Logout begrenzt eine eigene Höchstdauer für SSO-Sitzungen (`sso_session_max_age_seconds`) das Restrisiko.

- **Kein eigener Schalter.** Die Adresse ist aktiv, solange SSO aktiv ist. Ein Aufruf kann nur Sitzungen beenden und braucht ein gültig signiertes Token. Ein vergessener Schalter hätte dagegen gesperrte Konten offen gelassen.
- **Die Höchstdauer hängt am Konto**, nicht an der Sitzung: SSO-Konten können sich nur über den IdP anmelden. So gilt sie auch für Sitzungen von vor dem Update.
- **Ersetzte Sitzungen:** authentik beendet bei jeder Neuanmeldung mit `max_age` seine alte Sitzung und meldet das, kurz bevor die Bestätigung bei JF-Manager ankommt (gemessen). Läuft in der betroffenen Sitzung gerade eine Bestätigung, wird sie deshalb nicht gelöscht. `UserSession.ends_at` bekommt den Ablauf dieser Bestätigung (höchstens 5 min). Eine erfolgreiche Bestätigung trägt die neue `sid` ein und hebt die Frist auf. Meldungen, die nur `sub` nennen, wirken sofort.
- **Abgelaufene Sitzungen** meldet authentik ebenfalls (ab Werk nach 24 h), Keycloak nicht.
- **Unbekannte Signaturschlüssel** lädt der Endpunkt höchstens alle zehn Sekunden nach. Sonst könnte jeder über ihn Anfragen an den IdP auslösen.
- **Gedrosselt werden nur abgelehnte Token.** Eine Sammelabmeldung beim IdP schickt hunderte gültige auf einmal.
- **Schlägt das Beenden fehl**, gilt das Token als nicht verbraucht, damit der IdP es erneut zustellen kann.

### 5.4 Lebenszyklus der Sitzungsstufe

```mermaid
stateDiagram-v2
    [*] --> Anonym
    Anonym --> Pending: Passwort ok, MFA eingerichtet (local)
    Pending --> AAL2: TOTP/Passkey ok
    Anonym --> AAL1: Passwort/LDAP ohne MFA-Pflicht
    Anonym --> AAL1: ID-Token ohne MFA-Nachweis
    Anonym --> AAL2: ID-Token mit acr/amr Stufe 2
    AAL1 --> Gesperrt: Rolle verlangt MFA (Middleware)
    Gesperrt --> AAL2: MFA einrichten bzw. IdP-Login Stufe 2
    AAL2 --> AAL2_fresh: Step-up lokal oder IdP
    AAL2_fresh --> AAL2: Step-up-Frist abgelaufen
    AAL2 --> Gesperrt: Wiederholfrist abgelaufen
    Gesperrt --> AAL2_fresh: zweiten Faktor erneut bestätigen
    AAL1 --> Abgemeldet: Leerlauf/Höchstdauer, Back-Channel-Logout
    AAL2 --> Abgemeldet: Leerlauf/Höchstdauer, Back-Channel-Logout
    AAL2_fresh --> Abgemeldet: Back-Channel-Logout
    Abgemeldet --> [*]
```

## 6. Wann wird der zweite Faktor verlangt?

### 6.1 Einstellbare Zeiten

Alle Werte liegen in `SecurityPolicy`, werden vom Server erzwungen und stehen unter **Einstellungen → Anmeldung & Sicherheit → Sitzungen**. Ändern verlangt das bestehende Recht und Step-up; jede Änderung kommt mit altem und neuem Wert ins Sicherheitslog. Werte außerhalb der Grenzen lehnt der Serializer ab, bei Umgebungsvariablen werden sie wie bisher auf die Grenze gesetzt.

| Einstellung | Bedeutung | Standard | Grenzen |
| --- | --- | --- | --- |
| `mfa_reverify_seconds` (neu) | Normale Konten: nach dieser Zeit in der laufenden Sitzung den zweiten Faktor erneut bestätigen | 30 Tage | 1 bis 30 Tage |
| `step_up_max_age_seconds` (neu) | So lange gilt eine Bestätigung für sensible Aktionen | 5 min | 1 bis 15 min |
| `sso_session_max_age_seconds` (neu) | SSO-Konten: spätestens dann neu über den IdP anmelden | 30 Tage | 1 h bis 30 Tage |
| `session_idle_timeout_seconds` (besteht) | Abmeldung bei Untätigkeit, normale Konten | 30 Tage | 5 min bis 90 Tage |
| `session_max_age_seconds` (besteht) | Höchstdauer, normale Konten | 90 Tage | 1 h bis 365 Tage |
| `privileged_session_idle_timeout_seconds` (besteht) | Abmeldung bei Untätigkeit, privilegierte Konten | 8 h | 5 min bis 24 h |
| `privileged_session_max_age_seconds` (besteht) | Höchstdauer, privilegierte Konten; danach neue Anmeldung mit zweitem Faktor | 8 h | 1 h bis 7 Tage |

Nicht einstellbar: Privilegierte Konten brauchen den zweiten Faktor bei **jeder** Anmeldung, und sensible Aktionen verlangen immer Step-up.

`mfa_reverify_seconds` ist gegenüber heute eine Verschärfung: Bisher fragt JF-Manager innerhalb einer Sitzung (bis 90 Tage) nicht erneut. Läuft die Frist ab, wird niemand abgemeldet. Der Server antwortet mit 403 `mfa_reverification_required`, die Oberfläche zeigt den Step-up-Dialog, und nach der Bestätigung geht es an derselben Stelle weiter. Eine Step-up-Bestätigung mit zweitem Faktor setzt auch diese Frist zurück.

### 6.2 Daniels Vorschlag als Einstellung

| Daniels Regel | Umsetzung |
| --- | --- |
| Neues Gerät: MFA erzwingen | Neues Gerät heißt neue Sitzung. MFA bei der Anmeldung gilt, sobald die Rolle es verlangt |
| Bekanntes Gerät: MFA alle 10 Tage | `mfa_reverify_seconds` = 10 Tage. Das Gerät bleibt angemeldet und fragt alle 10 Tage nach dem zweiten Faktor |
| Sensible Daten und Änderungen: MFA zusätzlich | Step-up, Frist über `step_up_max_age_seconds` |
| Superuser: MFA bei jeder Anmeldung | fest im Code |

Ein Unterschied bleibt: Wer sich ausdrücklich abmeldet, braucht bei der nächsten Anmeldung wieder den zweiten Faktor. Ein eigenes Gerätevertrauen über die Abmeldung hinaus baut JF-Manager nicht (Entscheidung vom 22.12.2026).

### 6.3 Zusammenspiel mit der Merkdauer des IdP

Auch der IdP kann sich den zweiten Faktor merken. **Empfohlen ist, das für JF-Manager auszuschalten** und die Zeit nur in JF-Manager zu steuern. Dann gilt eine einzige Frist, und JF-Manager kann sie nachweisen.

Merkt sich der IdP den Faktor trotzdem, etwa weil die Regel für alle Programme gilt:

- **Keycloak:** JF-Manager akzeptiert bei der Anmeldung normaler Konten die gemeldete Stufe 2. Wie alt der Faktor ist, sieht es nicht; im ungünstigsten Fall addieren sich beide Zeiten. Admin-Anmeldung, Step-up und Wiederholung verlangen ihn über `max_age=10` trotzdem neu. Die Merkdauer wirkt höchstens so lange wie die SSO-Sitzung des Realms (üblich 10 Stunden).
- **authentik:** Gemerkte Faktoren zählen nicht (4.3). Der Flow für JF-Manager braucht die „Last validation threshold“ 0. Andere Programme können einen eigenen Flow mit Merkdauer behalten.

## 7. Konfiguration: wo was eingestellt wird

| Einstellung | Ort | Begründung |
| --- | --- | --- |
| Issuer, Client, Scopes, Gruppen-Claim, Mappings | Oberfläche (wie heute), Step-up | Integrationsdaten, ändern keine Faktorpflicht |
| `OIDC_ALLOW_MFA_DELEGATION` | nur `jfctl`/`app.env` | Lockerung: lokales MFA für SSO-Konten entfällt |
| `mfa_mode`, `OIDCAcrMapping` | Oberfläche, nur wenn freigeschaltet, Step-up | Details der Delegation; ohne Freischaltung nur `local` wählbar |
| `MFA_REQUIRED_FOR_MEMBER_DATA` | nur `jfctl` (besteht) | Lockerung |
| Zeiten aus Abschnitt 6.1 | Oberfläche (SecurityPolicy), per Umgebungsvariable festlegbar | anpassbar, Grenzen im Code |
| SCIM-Token | nur `jfctl` | Maschinenzugang, siehe ADR |
| `OIDC_SUPERUSER_FROM_CLAIM` | nur `jfctl`; Standard zunächst `true` (Bestand), im folgenden Minor-Release `false` | Ein kompromittierter IdP soll nicht ohne Weiteres Superuser erzeugen können |
| Privilegiert = MFA bei jeder Anmeldung | Code | Untergrenze |
| Step-up-Pflicht für sensible Aktionen | Code | Untergrenze |

Die Oberfläche zeigt gesperrte Werte mit Quelle und dem passenden `jfctl`-Befehl an. So muss niemand in der Doku nachschlagen, warum ein Schalter grau ist.

## 8. Komponenten im Backend (Zielbild)

```mermaid
flowchart TB
    subgraph users["users/"]
        ov["oidc_views.py<br/>Login, Callback, Public-Config"]
        su_v["oidc_step_up_views.py<br/>Step-up start/callback"]
        bcl["oidc_logout_views.py<br/>Back-Channel-Logout"]
        tok["services/oidc_tokens.py<br/>Discovery, JWKS-Cache, ID-/Logout-Token prüfen"]
        asr["services/assurance.py<br/>Stufe aus Claims/lokal, Sitzung schreiben"]
        pol["mfa_policy.py<br/>erforderliche Stufe je Konto"]
        stp["step_up.py<br/>Permission-Klassen, Methode im 403"]
        sp["session_policy.py<br/>Profile inkl. SSO-Höchstdauer"]
        dev["devices.py / UserSession<br/>+ oidc_sid, assurance"]
    end
    subgraph settings["settings_manager/"]
        cfg["OIDCConfig<br/>+ mfa_mode, step_up_acr"]
        acr["OIDCAcrMapping"]
        rp["runtime_policy.py / SecurityPolicy<br/>Zeiten, Grenzen, Umgebungs-Sperren"]
    end
    ov --> tok
    su_v --> tok
    bcl --> tok
    ov --> asr
    su_v --> asr
    asr --> pol
    stp --> asr
    asr --> cfg
    asr --> acr
    sp --> rp
    bcl --> dev
```

Die bestehenden Views in `users/` sind `APIView`s mit eigener URL-Datei. Neue Views folgen diesem Stil (AGENTS.md, Abschnitt 3: Bestandsabweichung). Die Tokenprüfung wandert aus `oidc_views.py` in `users/services/oidc_tokens.py`, damit Login, Step-up und Logout dieselbe Prüfung nutzen.

## 9. Datenmodell (Änderungen)

```mermaid
erDiagram
    OIDCConfig ||--o{ OIDCGroupMapping : "group_mappings"
    OIDCConfig ||--o{ OIDCAcrMapping : "acr_mappings"
    CustomUser ||--o{ UserSession : "device_sessions"
    Session ||--|| UserSession : "device"

    OIDCConfig {
        bool enabled
        string issuer_url
        string mfa_mode "local | provider_amr | provider_acr (neu)"
        string step_up_acr "acr-Wert für Step-up (neu)"
    }
    OIDCAcrMapping {
        string acr_value "z. B. gold, 2, urn:…"
        string level "aal1 | aal2"
    }
    UserSession {
        string oidc_sid "neu, indexiert"
        string assurance_level "neu, Anzeige im Profil"
    }
    SecurityPolicy {
        int mfa_reverify_seconds "neu"
        int step_up_max_age_seconds "neu"
        int sso_session_max_age_seconds "neu"
    }
```

## 10. Bedrohungen und Gegenmaßnahmen

| Bedrohung | Gegenmaßnahme |
| --- | --- |
| Stumme SSO-Wiederanmeldung wird als Step-up gewertet (heutige Lücke) | `max_age=10`, harte Prüfung `auth_time ≥ started_at − 10 s` |
| IdP merkt sich den zweiten Faktor, Step-up gelingt nur mit Passwort | `max_age=10`; bei Keycloak per PAR, damit der Wert nicht entfernt werden kann; bei authentik fehlt dann `mfa` in `amr` |
| Zeiten werden zu locker eingestellt | feste Grenzen im Code, Step-up, Sicherheitslog, Sperre per Umgebungsvariable |
| Downgrade per manipuliertem `acr_values` | geprüft wird das `acr` im Token, nicht die Anfrage |
| Fremdes Konto im Step-up-Popup | `sub` muss dem gebundenen `oidc_subject` entsprechen, sonst Abbruch |
| Replay von ID- oder Logout-Token | `nonce` (Login/Step-up), `jti`-Cache (Logout), `state` einmalig |
| Gefälschter Logout-Token | Signatur über JWKS des Issuers, `aud`, `events`-Claim, kein `nonce` erlaubt, `iat`-Fenster |
| Kompromittierter IdP erzeugt Superuser | `OIDC_SUPERUSER_FROM_CLAIM` nur per `jfctl`; Sicherheitslog bei jeder Änderung von `is_superuser`/`is_staff`; lokales Notfallkonto bleibt |
| Kontoübernahme über E-Mail | bleibt verboten (Bindung `iss` + `sub`) |
| Gesperrtes Konto beim IdP bleibt in JF angemeldet | Back-Channel-Logout; Höchstdauer für SSO-Sitzungen; SCIM `active=false` (Phase 5) |
| Mix-up bei mehreren IdPs | heute genau ein Issuer; bei mehreren später RFC 9207 (`iss` im Callback) |
| Uhrabweichung | 60 s Toleranz bei `iat`/`exp`, 10 s bei `auth_time` im Step-up; Server per NTP synchron halten |
| Gefälschte „fertig“-Nachricht an das Hauptfenster | Nachricht ist nur Anstoß, entscheidend ist der Sitzungsstatus vom Server |
| Ausfall des IdP sperrt Admins aus | lokaler Login bleibt serverseitig möglich (`hide_local_login` blendet nur aus); `jfctl admin reset-mfa` |

## 11. Entwicklungs- und Testumgebung mit echten IdPs

Mocks allein reichen für dieses Feature nicht. Die Unterschiede zwischen IdPs bei `acr`, `amr`, `auth_time`, `max_age` und Logout zeigen sich nur gegen echte Server. Die Umgebung liegt unter `dev/sso/` (Phase 0) und ist **nur für Entwicklung** gedacht.

```mermaid
flowchart LR
    subgraph host["Entwicklungsrechner"]
        chrome["Chrome / Playwright"]
    end
    subgraph net["Docker-Netz jf-sso"]
        caddy["Caddy :443<br/>tls internal<br/>Aliase: jf.localhost,<br/>keycloak.localhost, authentik.localhost"]
        be["JF-Backend<br/>REQUESTS_CA_BUNDLE=Caddy-Root"]
        fe["JF-Frontend (Vite)"]
        kc["Keycloak 26.x<br/>Realm-Import jf-dev"]
        akS["authentik server"]
        akW["authentik worker"]
        akDB[("authentik Postgres")]
        jfDB[("JF Postgres")]
    end
    chrome -- "https://*.localhost" --> caddy
    caddy --> fe
    caddy --> be
    caddy --> kc
    caddy --> akS
    be -- "Discovery/Token/JWKS über Caddy" --> caddy
    kc -- "Back-Channel-Logout" --> caddy
    akW -- "Back-Channel-Logout, SCIM" --> caddy
    akS --> akDB
    akW --> akDB
    be --> jfDB
```

Warum dieser Aufbau:

- `_validate_oidc_url` verlangt HTTPS und denselben Host für alle Endpunkte. Das bleibt so. Statt Ausnahmen im Code bekommt die Dev-Umgebung echtes TLS über Caddys interne CA.
- Für den Browsertest vertraut Chrome gezielt dem Zwischenzertifikat, das vorher gegen diese CA geprüft wurde.
- Der Issuer muss für Browser und Backend identisch sein. `*.localhost` löst im Browser ohne Hosts-Eintrag auf `127.0.0.1` auf. Im Docker-Netz trägt Caddy dieselben Namen als Netzwerk-Aliase.
- Back-Channel-Logout und SCIM brauchen den Weg IdP → JF-Backend. Er läuft im selben Netz, ebenfalls über TLS.

Einzelheiten (Versionen, Realm- und Blueprint-Dateien, Testkonten, Befehle) stehen im Plan, Abschnitt „Phase 0“.
