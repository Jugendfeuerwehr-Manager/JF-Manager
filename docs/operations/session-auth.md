# Anmeldung: Sitzungen, MFA und SSO

Ab diesem Release meldet sich die Weboberfläche ausschließlich über ein serverseitiges Sitzungscookie an. JWT- und DRF-Token-Zugänge sind entfernt. Externe API-Programme, die solche Tokens nutzten, funktionieren nicht mehr.

## Vor dem Update

1. Datenbank sichern.
2. Oberfläche und API müssen unter **derselben Herkunft** laufen (gleiches Schema, gleicher Host, gleicher Port). Der mitgelieferte Nginx leitet `/api/` an das Backend weiter; `VITE_API_BASE_URL` bleibt `/api/v1`. Eine getrennte API-Domain wird nicht unterstützt.
3. `FRONTEND_URL` auf die öffentliche Adresse setzen (Ziel für Admin- und SSO-Weiterleitungen).
4. Bei HTTPS hinter einem Reverse Proxy muss dieser `X-Forwarded-Proto: https` setzen. Cookies sind standardmäßig `Secure`. Nur für lokale Entwicklung ohne HTTPS: `SECURE_COOKIES=false`.
5. Konten mit verpflichtender Zwei-Faktor-Anmeldung vorab informieren (siehe unten). Sie brauchen beim ersten Login eine Authenticator-App.

## Update

`python manage.py migrate` führt `users.0010_retire_legacy_tokens` aus:

- Alle bestehenden Sitzungen werden beendet. Jede Person muss sich neu anmelden.
- Die Tabellen der alten JWT-Sperrliste und der DRF-Tokens werden gelöscht. Bereits ausgegebene Tokens sind damit wertlos. Der Schritt kann nicht zurückgenommen werden. Für ein Zurück zur Vorversion das Backup wiederherstellen.

Proxy- und CDN-Caches müssen keine Anmeldedaten enthalten. Falls doch, leeren.

## Sitzungsdauer

Normale Konten bleiben lange angemeldet. Konten mit verpflichtender Zwei-Faktor-Anmeldung (siehe unten) erhalten eine kurze Sitzung. Aktionen, die Zugriffe erweitern, verlangen unabhängig davon eine frische Bestätigung.

| Variable | Standard | Zulässiger Bereich |
| --- | --- | --- |
| `SESSION_IDLE_TIMEOUT_SECONDS` | 2592000 (30 Tage Inaktivität) | 300–7776000 |
| `SESSION_MAX_AGE_SECONDS` | 7776000 (90 Tage ab Anmeldung) | 3600–31536000 |
| `PRIVILEGED_SESSION_IDLE_TIMEOUT_SECONDS` | 28800 (8 h Inaktivität) | 300–86400 |
| `PRIVILEGED_SESSION_MAX_AGE_SECONDS` | 28800 (8 h ab Anmeldung) | 3600–604800 |
| `MFA_REVERIFY_SECONDS` | 2592000 (nach 30 Tagen zweiten Faktor wiederholen) | 86400–2592000 |
| `STEP_UP_MAX_AGE_SECONDS` | 300 (eine Bestätigung gilt 5 min) | 60–900 |
| `SSO_SESSION_MAX_AGE_SECONDS` | 2592000 (SSO-Konten nach 30 Tagen neu beim Anmeldedienst) | 3600–2592000 |

Alle sieben Werte stehen unter **Einstellungen → Anmeldung & Sicherheit → Sitzungen**. Eine gesetzte Umgebungsvariable hat Vorrang und sperrt das Feld dort. Jede Änderung in der Oberfläche schreibt alten und neuen Wert mit der ID des Kontos in den Logger `security.settings`.

Werte außerhalb des Bereichs werden auf die Grenze gesetzt. Erhält ein Konto während einer Sitzung Administrationsrechte, gilt spätestens nach fünf Minuten das kurze Profil. Liegt die Anmeldung dann schon länger als 8 Stunden zurück, endet die Sitzung. Die Oberfläche warnt zwei Minuten vor dem Ablauf. Statusabfragen verlängern die Sitzung nicht.

Für SSO-Konten gilt die kürzere Grenze aus ihrem Profil und `SSO_SESSION_MAX_AGE_SECONDS`, auch für Sitzungen aus der Zeit vor dem Update.

### Zweiten Faktor wiederholen

Wer mit zweitem Faktor angemeldet ist, bestätigt ihn nach Ablauf von `MFA_REVERIFY_SECONDS` erneut. Niemand wird dabei abgemeldet: Die Oberfläche zeigt einen Dialog, danach geht es weiter. Bis dahin antwortet die API mit 403 `mfa_reverification_required`; erreichbar bleiben Sitzungsstatus, eigenes Profil (lesend), Abmelden und die Bestätigung. Eine Bestätigung mit zweitem Faktor (Step-up) startet die Frist neu, das Passwort allein nicht. Eine kürzere Frist gilt sofort auch für laufende Sitzungen.

Verwaltungskonten brauchen den zweiten Faktor unabhängig davon bei **jeder** Anmeldung. Das lässt sich nicht abschalten.

## Angemeldete Geräte

Im Profil sieht jede Person ihre aktiven Sitzungen (gekürzte Browserkennung, Anmeldezeit, letzte Aktivität). Sie kann einzelne Geräte oder alle anderen abmelden. Gespeichert wird keine IP-Adresse. Einträge verschwinden mit der zugehörigen Sitzung.

`python manage.py clearsessions` täglich ausführen. Der Befehl entfernt abgelaufene Sitzungen und damit auch deren Geräteeinträge. Bei 90-tägigen Sitzungen wächst die Tabelle sonst unnötig.

## Kalender-Abo: Adresse ohne Anmeldung

Kalender-Apps können sich nicht anmelden. Für sie gibt es die einzige Adresse, die ohne Sitzung Dienste liefert: `GET /api/v1/calendar/<geheimer Teil>.ics`. Die Funktion ist nach der Installation **aus**. Eingeschaltet wird sie unter Einstellungen → Dienste („Kalender-Abo erlauben“).

| Schutz | Umsetzung |
| --- | --- |
| Nicht erratbar | 256 Bit Zufall; gespeichert ist nur der SHA-256-Hash, auch in Sicherungen |
| Nur einmal sichtbar | Die Adresse erscheint beim Anlegen, danach nie wieder |
| Anlegen | nur für das eigene Konto, nur nach frischer Bestätigung (Step-up), höchstens 10 je Konto |
| Inhalt | eigene Dienste, 30 Tage zurück bis 12 Monate voraus; keine Namen, keine Absagegründe; Dienste für ausgewählte Personen ohne Titel und Ort |
| Reichweite | nur lesen, nur diese Datei; keine Sitzung, kein Cookie, kein Zugang zu anderen Endpunkten |
| Ende | Widerruf im Profil, Deaktivieren des Kontos, Ausschalten für die Organisation; nach 180 Tagen ohne Abruf läuft die Adresse ab |
| Auskunft | Unbekannt, widerrufen, abgelaufen und ausgeschaltet ergeben dieselbe Antwort (404) |
| Protokolle | nginx und Django ersetzen den geheimen Teil durch `[redacted]`; für diese Adresse schreibt nginx kein Fehlerprotokoll |
| Last | höchstens 60 Abrufe je Stunde und Abo, 120 je Minute und IP-Adresse |

### Kalender-Link einer Abteilung

Unter demselben Pfad liest ein anderes System, zum Beispiel Alamos FE2 mit einem Monitor im Gerätehaus, die Dienste einer Abteilung. Schalter, Zufall, Hash, einmalige Anzeige, Step-up, Ablauf, 404-Antwort und Protokollmaskierung gelten unverändert. Abweichend:

| Punkt | Umsetzung |
| --- | --- |
| Anlegen und Widerrufen | Recht `participation.manage_department_calendar` in dieser Abteilung (Standardrollen Abteilungsjugendwart und Jugendwart); höchstens 10 je Abteilung |
| Inhalt | Titel, Zeit, Ort und Beschreibung veröffentlichter, abgeschlossener und abgesagter Übungen; keine Zu- oder Absagen, Namen, Gruppen, internen Notizen oder Abläufe |
| Nicht enthalten | Entwürfe, Dienste für ausgewählte Personen und Übungen ohne den Haken „Im Kalender-Link der Abteilung zeigen“ (`in_calendar_feed`) |
| Ende | Widerruf, Ausschalten für die Organisation, Deaktivieren der Abteilung, 180 Tage ohne Abruf. **Nicht** beim Ausscheiden der Person, die ihn angelegt hat: der Link gehört der Abteilung |
| Last | höchstens 240 Abrufe je Stunde und Link |

### Gemeinsame Grenzen

Rollen und Zuordnungen werden beim persönlichen Abo bei jedem Abruf neu geprüft. Eine Passwortänderung beendet Abos nicht. Bei Verdacht auf ein fremdes Gerät deshalb auch die Abos im Profil widerrufen; dort steht der letzte Abruf.

Zwei Grenzen lassen sich technisch nicht schließen: Wer die Adresse kennt, kann den Kalender lesen, und ein Kalenderdienst wie Google oder Apple speichert den Inhalt auf eigenen Servern. **Ein vorgeschalteter Reverse Proxy (`tls=proxy`) führt ein eigenes Zugriffsprotokoll.** Dort muss der Pfad `/api/v1/calendar/` ebenfalls maskiert oder vom Protokoll ausgenommen werden.

## Bestätigung für rechteerweiternde Aktionen (Step-up)

Folgende Aktionen verlangen eine frische Bestätigung mit Passwort und, falls eingerichtet, zweitem Faktor. Sie gilt fünf Minuten, einstellbar von 1 bis 15 Minuten (`STEP_UP_MAX_AGE_SECONDS`). Eine frische Anmeldung mit Passwort oder Passkey zählt ebenfalls als Bestätigung.

- Schreibzugriffe auf Benutzer-, Gruppen-, Abteilungsrollen-, Rollenvorlagen- und Abteilungsverwaltung (`/api/v1/admin/…`, `/api/v1/departments/`)
- Änderungen an E-Mail-, LDAP- und OIDC-Einstellungen sowie an LDAP-/OIDC-Zuordnungen
- MFA einrichten, Wiederherstellungscodes erneuern, MFA deaktivieren
- ein Kalender-Abo oder einen Kalender-Link der Abteilung anlegen (das Widerrufen verlangt keine Bestätigung)
- XLSX-Exporte von Mitgliedern und Listen (abgewiesene Versuche erscheinen im Exportaudit mit 403)

Die Oberfläche zeigt dafür einen Dialog und wiederholt die Aktion nach der Bestätigung automatisch. SSO-Konten ohne eigenes MFA bestätigen beim Anmeldedienst (siehe unten). Passwortwechsel verlangt ohnehin das bisherige Passwort.

## Anmeldung mit Passkey (ohne Passwort)

Ein im Profil eingerichteter **Passkey** (WebAuthn: Fingerabdruck, Gesichtserkennung, Geräte-PIN, Sicherheitsschlüssel, Passwortmanager) meldet lokale Konten allein an: „Mit Passkey anmelden“ auf der Anmeldeseite, Benutzername, Passwort und Code entfallen. Der Browser bietet die für diese Adresse gespeicherten Passkeys selbst an.

- Der Passkey muss die Person selbst prüfen (PIN oder Biometrie, `userVerification=required`). Damit vereint er Besitz und Wissen bzw. Biometrie und gilt als bestätigte MFA, auch für Konten mit MFA-Pflicht (Sitzungsdauer wie dort höchstens acht Stunden).
- Challenge, Herkunft, RP-ID und Signaturzähler werden wie beim zweiten Faktor geprüft; ein vom Authenticator mitgesendetes Benutzerkennzeichen muss zum Konto des Passkeys passen. Gesperrte Konten werden abgewiesen.
- **LDAP- und SSO-Konten** melden sich weiter über Verzeichnis bzw. Provider an; dort bestätigt der Passkey nur als zweiter Faktor. So sperrt ein im Verzeichnis deaktiviertes Konto auch den Passkey-Zugang.
- Neue Passkeys werden als auffindbare Zugangsdaten (`residentKey=required`) angelegt. Ältere Sicherheitsschlüssel ohne eigenen Speicher lassen sich dann nicht mehr registrieren; vor dieser Änderung registrierte, nicht auffindbare Passkeys funktionieren weiter als zweiter Faktor und sollten für die passwortlose Anmeldung neu hinzugefügt werden.
- Das Passwort bleibt bestehen (Rückfallweg, Step-up-Bestätigung).

API: `POST /api/v1/auth/session/passkey/options/` liefert die Challenge ohne Kontobezug, `POST /api/v1/auth/session/passkey/` mit `{"passkey": …}` meldet an. Beide verlangen CSRF und unterliegen der Login-Drosselung.

## Zwei-Faktor-Anmeldung (Passkey oder Authenticator-App)

Nach Passwort bzw. SSO dienen **Passkeys** und/oder eine **Authenticator-App** (TOTP) als zweiter Faktor. Beides lässt sich im Profil parallel einrichten; ein Konto kann bis zu zehn Passkeys haben.

Verpflichtend für Superuser, Staff (Django-Admin), Konten mit Rechten zur Benutzer-, Gruppen-, Rollen-, Abteilungs- oder Sicherheitseinstellungsverwaltung sowie die Rollenvorlagen Jugendwart, Abteilungsjugendwart und Systemadministration. Seit dem Datenschutz-Paket ist MFA außerdem für jedes Konto Pflicht, das Mitgliederdaten lesen darf (`members.view_member`, z. B. Betreuer und Jugendleiter). Diese Konten behalten die normale Sitzungsdauer; nur die privilegierten Konten oben haben das kurze Sitzungsprofil. Abschalten lässt sich die Pflicht für Mitgliederdaten nur auf dem Host: `jfctl config set MFA_REQUIRED_FOR_MEMBER_DATA false` und Neustart. Das ist nicht empfohlen, weil die Anwendung Daten Minderjähriger verarbeitet (Art. 32 DSGVO). Solche Konten erreichen nach dem Login nur die Einrichtung im Profil, bis MFA aktiv ist. Alle anderen Konten können MFA freiwillig einrichten.

**Vor dem Update ankündigen:** Betreuer und Jugendleiter müssen beim nächsten Login MFA einrichten (Authenticator-App oder Passkey).

Passwörter brauchen mindestens 10 Zeichen. Bestehende kürzere Passwörter bleiben gültig, bis sie geändert werden. Die Anfrage zum Zurücksetzen läuft im Hintergrunddienst, damit die Antwortzeit nicht verrät, ob eine Adresse registriert ist.

- Jeder TOTP-Code gilt nur einmal. Die zehn Wiederherstellungscodes werden mit dem ersten Faktor ausgegeben, gelten jeweils einmal (auch für Konten nur mit Passkeys) und werden nur gehasht gespeichert.
- Das TOTP-Geheimnis ist mit dem Feldschlüssel verschlüsselt. `rotate_field_encryption` schließt es ein (siehe [encryption-rotation.md](encryption-rotation.md)). Von Passkeys speichert JF-Manager nur den öffentlichen Schlüssel und den Signaturzähler; ein Zähler, der nicht steigt, deutet auf einen kopierten Schlüssel und wird abgelehnt. Eine Attestierung (Gerätemodell) wird nicht abgefragt.
- Der letzte zweite Faktor eines Kontos mit verpflichtender MFA lässt sich nicht entfernen; zuerst einen weiteren einrichten.

### Passkeys: Domain und HTTPS

Passkeys sind an die Adresse der Oberfläche gebunden. Relying-Party-ID und erlaubte Herkunft ergeben sich aus `FRONTEND_URL` (z. B. `https://jf.example.org` → RP-ID `jf.example.org`). Abweichend setzbar:

| Variable | Wirkung |
| --- | --- |
| `WEBAUTHN_RP_ID` | RP-ID, z. B. `example.org`, damit Passkeys auf allen Subdomains gelten |
| `WEBAUTHN_ORIGINS` | Kommagetrennte erlaubte Herkünfte, z. B. `https://jf.example.org,https://www.jf.example.org` |

Browser erlauben Passkeys nur über HTTPS (Ausnahme `http://localhost` für die Entwicklung). **Ändert sich die Domain, funktionieren bestehende Passkeys nicht mehr**; betroffene Personen melden sich mit Authenticator-App oder Wiederherstellungscode an oder ihre MFA wird zurückgesetzt (siehe unten).

<a id="zwei-faktor-anmeldung-zurücksetzen"></a>

### Zwei-Faktor-Anmeldung zurücksetzen

Für Personen, die Passkey, App und Wiederherstellungscodes verloren haben. Das Zurücksetzen entfernt Authenticator-App, alle Passkeys und Wiederherstellungscodes und beendet alle Sitzungen des Kontos; bei der nächsten Anmeldung wird MFA neu eingerichtet (bei Pflichtkonten ist bis dahin nur die Einrichtung erreichbar). Vorher die Identität der Person auf einem anderen Weg prüfen.

- **Weboberfläche (normale Konten):** Superuser öffnen *Administration → Benutzer*, wählen das Konto und nutzen *Zwei-Faktor-Anmeldung zurücksetzen* (mit Bestätigung und Step-up).
- **Konsole (alle Konten, einzig für Administrationskonten):** Für Superuser, Staff und alle Konten mit verpflichtender MFA lehnt die Oberfläche das Zurücksetzen ab, damit eine übernommene Admin-Sitzung anderen Admins nicht den zweiten Faktor entziehen kann. Auf dem Server:

  ```sh
  sudo jfctl admin reset-mfa --user NAME       # nur zweiter Faktor
  sudo jfctl admin recover --user NAME --reset-mfa   # zusätzlich neues Passwort
  ```

  Ohne `jfctl` (Entwicklung): `python manage.py reset_mfa --user NAME`.

Jedes Zurücksetzen wird im Logger `security.mfa` mit Konto-ID, ausführender Konto-ID und Kanal (`console`, `admin-ui`) protokolliert, ohne Namen.

## Django-Admin

`/admin/login/` leitet auf die normale Anmeldung (`/login?next=/admin/`). Damit gelten Drosselung und MFA auch hier. Die bisherigen Formulare unter `/accounts/` und `/api-auth/` sind entfernt.

## SSO (OIDC)

- Die Redirect-URI beim Provider bleibt `https://<host>/api/v1/auth/oidc/callback/`.
- JF-Manager nutzt PKCE (S256). Der Provider muss es unterstützen; das ist bei aktuellen Versionen von Keycloak, Authentik, Nextcloud und Entra ID der Fall.
- Authorization- und Token-Endpunkt müssen per HTTPS auf demselben Host wie die Issuer-URL liegen.
- Fehlermeldungen in der Oberfläche enthalten keine Personendaten mehr. Details stehen im Serverprotokoll (nur Benutzer-ID und Fehlertyp).
- Discovery-Dokument und Signaturschlüssel werden zehn Minuten zwischengespeichert. Einen unbekannten Schlüssel lädt JF-Manager sofort nach.

### Probeanmeldung

Der Einrichtungsassistent kann eine Anmeldung ausprobieren, auch solange SSO ausgeschaltet ist. Dafür braucht es das Recht, die OIDC-Einstellungen zu ändern, und eine frische Bestätigung. Die Probeanmeldung nutzt dieselbe Redirect-URI, legt aber kein Konto an, meldet niemanden an und ändert keine Rollen. Der Bericht mit den gelieferten Angaben liegt höchstens fünf Minuten im Cache und ist nur einmal und nur aus derselben Sitzung abrufbar. Der Logger `security.oidc` schreibt `oidc_trial_login` mit Konto-ID der einrichtenden Person und Ergebnis, nie die gelieferten Angaben.

### Bestätigung beim Anmeldedienst

SSO-Konten ohne eigenen zweiten Faktor bestätigen sensible Aktionen beim Anmeldedienst. JF-Manager verlangt dabei mit `max_age=10` eine neue Anmeldung und prüft `auth_time` im ID-Token. Eine stille Wiederanmeldung aus einer bestehenden SSO-Sitzung zählt nicht mehr als Bestätigung. Das läuft in einem Popup; danach führt JF-Manager die Aktion von selbst aus. Blockiert der Browser das Popup oder läuft JF-Manager als installierte App auf iOS, folgt ein Seitenwechsel: Nicht gespeicherte Eingaben gehen verloren, und die Person wiederholt die Aktion. Beim Anmeldedienst ist dafür keine weitere Redirect-URI nötig.

Meldet der Anmeldedienst gar kein `auth_time`, kann JF-Manager das nicht prüfen. Dann zählt die SSO-Anmeldung wie bisher als Bestätigung, solange JF-Manager den zweiten Faktor selbst prüft.

### Abmeldung beim Anmeldedienst (Back-Channel-Logout)

Endet eine Sitzung beim Anmeldedienst, kann er das an `https://<host>/api/v1/auth/oidc/backchannel-logout/` melden. JF-Manager beendet dann genau die zugehörige Sitzung, oder alle Sitzungen des Kontos, wenn die Meldung nur das Konto nennt. Lokale Konten sind nie betroffen. Einrichtung: [Handbuch](../handbook/administrators/sso.md).

- Der Server des Anmeldedienstes ruft die Adresse auf, nicht der Browser. Ein vorgelagerter Proxy muss sie ohne zusätzliche Anmeldung durchlassen.
- Angenommen werden nur vom Anmeldedienst signierte, höchstens fünf Minuten alte Meldungen, jede einmal. Die Uhren beider Server müssen stimmen.
- Der Logger `security.oidc` schreibt je Meldung die Zahl der beendeten Sitzungen (`oidc_backchannel_logout`) oder den Ablehnungsgrund (`oidc_backchannel_logout_rejected`), ohne Kontodaten. `sessions=0` ist normal: Anmeldedienste melden auch Sitzungen, die in JF-Manager schon beendet sind.
- Abgelehnte Meldungen sind auf 60 pro Minute und Adresse begrenzt, gültige nicht.
- **Keycloak meldet das Deaktivieren eines Kontos nicht**, nur das Abmelden seiner Sitzungen. authentik meldet beides. Ohne Meldung endet die Sitzung spätestens nach `SSO_SESSION_MAX_AGE_SECONDS`.
- **authentik meldet auch abgelaufene Sitzungen**, ab Werk nach 24 Stunden. Die Sitzung in JF-Manager dauert dann nicht länger als die in authentik. Einstellbar über die Sessionsdauer der Login-Stage.
- Bei einer Bestätigung (Step-up) ersetzt authentik seine Sitzung und meldet die alte als beendet. JF-Manager wartet dann höchstens fünf Minuten auf die Bestätigung; bleibt sie aus, endet die Sitzung.
- Sitzungen aus der Zeit vor dem Update, deren zweiten Faktor JF-Manager selbst geprüft hat, findet eine Meldung zu einer einzelnen Sitzung nicht.

Umgekehrt beendet das Abmelden in JF-Manager nicht die Sitzung beim Anmeldedienst.

<a id="mfa-delegation"></a>

### Zweiten Faktor dem Anmeldedienst überlassen

Standardmäßig prüft JF-Manager den zweiten Faktor selbst. Betreibt die Organisation einen eigenen Anmeldedienst, kann er das für SSO-Konten übernehmen. Freigeschaltet wird das nur auf dem Server:

```sh
sudo jfctl config set OIDC_ALLOW_MFA_DELEGATION true
sudo jfctl restart
```

Danach steht im Einrichtungsassistenten (**Einstellungen → Anmeldung & Sicherheit → Single Sign-On → Einrichtung starten**) im Schritt **Zweiter Faktor** zur Wahl:

| Einstellung | Nachweis | geprüft mit |
| --- | --- | --- |
| Anmeldedienst mit Stufen (`acr`) | JF-Manager fordert die Stufe an und prüft den zugeordneten `acr`-Wert | Keycloak 26.8.4 |
| Anmeldedienst mit Verfahren (`amr`) | das ID-Token nennt ein Verfahren wie `mfa` oder `otp` | authentik 2026.11.1 |

- Welche Konten einen zweiten Faktor brauchen, entscheidet weiterhin JF-Manager anhand der Rollen. Reicht der Nachweis nicht, schickt JF-Manager einmal zurück zum Anmeldedienst; danach endet die Anmeldung mit einer Fehlermeldung.
- Verwaltungskonten müssen den zweiten Faktor bei jeder Anmeldung neu eingeben, auch wenn der Anmeldedienst ihn sich gemerkt hat.
- JF-Manager speichert die Umstellung erst nach zwei getrennten, frischen Bestätigungen desselben Kontos mit genau diesen Einstellungen. Der Nachweis gilt 30 Minuten. Bei aktiver Abgabe gilt das auch für Änderungen an Issuer, Client-ID und Stufen. Zurück auf „JF-Manager prüft“ geht jederzeit.
- Der Anmeldedienst muss `auth_time` liefern. Fehlt es, gilt die Anmeldung als ein Faktor.
- Eigene Faktoren von SSO-Konten bleiben gespeichert, werden aber nicht abgefragt. Neue lassen sich nicht einrichten.
- Wird die Freischaltung zurückgenommen, brauchen SSO-Konten wieder einen eigenen zweiten Faktor in JF-Manager, auch in laufenden Sitzungen. Das wirkt innerhalb einer Minute nach dem Neustart.

Bebilderte Anleitung für beide Dienste: [Single Sign-On mit Keycloak oder authentik](../handbook/administrators/sso.md).

**Keycloak:** Im Realm unter „ACR to LoA Mapping“ Namen für die Stufen vergeben (z. B. `aal1` = 1, `aal2` = 2) und einen Anmelde-Flow mit „Condition - Level of Authentication“ einrichten. Für Stufe 2 „Max Age“ 0 setzen. Ein deaktiviertes Konto bleibt in JF-Manager angemeldet; Sitzung dort zusätzlich unter „Angemeldete Geräte“ bzw. durch Sperren des Kontos beenden.

**authentik:** Der Anmelde-Flow für JF-Manager muss immer nach dem zweiten Faktor fragen („Last validation threshold“ 0). Einen gemerkten Faktor meldet authentik nur als Passwort, und Konten mit MFA-Pflicht kommen dann nicht hinein. Ab Werk meldet authentik `email_verified: false`; für neue Konten ist ein eigenes E-Mail-Mapping nötig.

### Superuser aus der Admin-Gruppe

Mitglieder der eingetragenen Admin-Gruppe werden beim Anmelden Superuser. Mit `jfctl config set OIDC_SUPERUSER_FROM_CLAIM false` kann der Anmeldedienst dieses Recht nur noch entziehen, nicht mehr vergeben. Der Standard ist derzeit `true` und wechselt in einem der nächsten Releases auf `false`. Jede Änderung von Superuser oder Staff durch SSO steht im Logger `security.oidc` (nur Konto-ID).

## Entwicklung

`npm run dev` leitet `/api`, `/admin` und `/static` an `VITE_BACKEND_URL` weiter (Standard `http://localhost:8000`). `VITE_API_BASE_URL` nicht auf eine absolute Backend-Adresse setzen, sonst fehlen Sitzungs- und CSRF-Cookies. Backend mit `DEBUG=True` setzt Cookies ohne `Secure`.
