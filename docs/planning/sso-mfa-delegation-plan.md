# SSO-01: MFA an den Identity Provider abgeben – Umsetzungsplan

Stand: 22.12.2026, Grundlage `main` nach v3.11.0. Bezug: Issue #77 (Daniel, authentik) und die Antwort von Lukas (Keycloak ACR-to-LoA, Step-up beim IdP, SCIM, Abteilungs-Gruppen-Mapping, restriktive Grundhaltung).

Architektur und Diagramme: [../architecture/sso-assurance.md](../architecture/sso-assurance.md). SCIM: [scim-preplanning.md](scim-preplanning.md).

## 1. Ziel

Organisationen mit eigenem SSO sollen die zweite Anmeldestufe und das Step-up ihrem IdP überlassen können. Wie oft der zweite Faktor nötig ist, lässt sich in festen Grenzen einstellen. JF-Manager prüft dabei nachweisbar, dass die verlangte Stufe erreicht wurde. Ohne SSO bleibt die MFA-Pflicht wie heute; die Zeiten sind auch dort einstellbar.

## 2. Antwort auf die Wünsche aus #77

| Wunsch | Entscheidung | Umsetzung |
| --- | --- | --- |
| MFA-Einstellungen erst sichtbar, wenn SSO aktiv | ja | Der Abschnitt „MFA-Delegation“ erscheint nur bei aktivem OIDC und nach Freischaltung per `jfctl` |
| MFA für alle deaktivieren | nur mit SSO-Delegation; ohne SSO wie heute über `MFA_REQUIRED_FOR_MEMBER_DATA` (privilegierte Konten bleiben Pflicht) | `mfa_mode=provider_*`: der IdP stellt den zweiten Faktor, JF-Manager verlangt keinen eigenen |
| MFA für bestimmte Mitglieder deaktivieren | **nein**, kein Einzelschalter | Die Richtlinie im IdP entscheidet pro Gruppe. JF-Manager verlangt Stufe 2 nur, wo die Rolle es erfordert (Mitgliederdaten, Rechteverwaltung) |
| Bei MFA-Pflicht das Einrichten eines zweiten Faktors in JF-Manager sperren | ja, für SSO-Konten im Delegationsmodus | Profil blendet MFA aus; `/auth/mfa/setup/`, `/passkeys/register/*` antworten 403 `mfa_managed_by_provider` |
| Neues Gerät: MFA; bekanntes Gerät: alle 10 Tage | ja, einstellbar | `mfa_reverify_seconds` = 10 Tage, möglich sind 1 bis 30 (Phase 1). Kein Gerätevertrauen über eine Abmeldung hinaus |
| Sensible Daten/Änderungen: MFA erzwingen | ja | Step-up, lokal oder beim IdP (Phase 2); Bestätigung gilt einstellbar 1 bis 15 min |
| Admins: MFA bei jeder Anmeldung | ja, nicht abschaltbar | Stufe 2 mit `max_age=10` bei jedem Login (Phase 1) |
| Abteilung ↔ Gruppe aus dem IdP | besteht (`OIDCGroupMapping`), wird verbessert | Vorschau und Warnungen im Assistenten (Phase 4), Push über SCIM (Phase 5) |

## 3. Entscheidungen

Getroffen von Lukas am 22.12.2026:

1. **Delegation wird nur per `jfctl` freigeschaltet.**
2. **`OIDC_SUPERUSER_FROM_CLAIM` wird später standardmäßig ausgeschaltet.** Phase 1 führt die Variable mit Standard `true` ein und warnt im Assistenten. Der folgende Minor-Release setzt den Standard auf `false` und nennt das in den Update-Hinweisen.
3. **Kein lokales Gerätevertrauen.** `TrustedDevice` und das zugehörige Cookie entfallen.
4. **Step-up im Popup**, sofern Browser und IdP es zulassen, sonst voller Redirect.
5. **SCIM wird eingeführt.** Die Ausnahme für den Maschinenzugang steht in der [ADR](../architecture/adr-scim-machine-access.md) und in AGENTS.md, Abschnitt 2.
6. **Die Zeiten für den zweiten Faktor sind einstellbar**, in festen Grenzen. Werte: [Architektur, Abschnitt 6.1](../architecture/sso-assurance.md#61-einstellbare-zeiten).

Phase 1 setzt für Punkt 6 die vorgeschlagenen Werte um: 1 bis 30 Tage (Standard 30) für die Wiederholung, 1 bis 15 Minuten (Standard 5) für die Bestätigung.

## 4. Phasen

Jede Phase ist ein eigener PR. Phase 0 ist Voraussetzung für alles Weitere. Phase 1 bis 3 sind sicherheitsrelevant und brauchen vor dem Merge einen Review mit `/security-review`.

### Phase 0: Echte IdPs lokal und Claims-Matrix (umgesetzt am 22.12.2026)

Die Umgebung liegt in [`dev/sso/`](../../dev/sso/README.md): Keycloak 26.8.4 und authentik 2026.11.1 mit fest verdrahteten Image-Digests, Caddy mit lokal erzeugter CA, optional JF-Manager aus dem Arbeitsstand. Im Produktionscode wurde dafür nichts geändert.

- `make sso-up` startet die IdPs, `make sso-up-app` zusätzlich JF-Manager, `make sso-down` stoppt alles.
- `make sso-probe` misst das Verhalten und schreibt [`claims-matrix.md`](../../dev/sso/claims-matrix.md).
- `make sso-test` meldet Testkonten über beide IdPs an JF-Manager an.

Ergebnis des Gates: **Beide IdPs sind für die Delegation geeignet**, Keycloak mit `provider_acr`, authentik mit `provider_amr`. Die Auswertung steht in der Architektur, Abschnitt 4.3. Sie hat den Entwurf an vier Stellen geändert: `max_age=10` statt 0, PAR bei Keycloak, kein Logout bei deaktivierten Keycloak-Konten, Pflichteinstellungen bei authentik.

Offen aus Phase 0: Popup in Firefox, Safari und als installierte PWA (von Hand, sobald es die Oberfläche aus Phase 2 gibt); CI-Job `sso-integration` (Abschnitt 5, Punkt 7). Der SCIM-Provider in authentik folgt mit Phase 5.

### Phase 1: Vertrauensstufen (umgesetzt am 22.12.2026)

Abweichungen vom ursprünglichen Plan unten:

- **Die Bestätigung beim IdP ist schon enthalten**, als voller Seitenwechsel (`login/?confirm=1`). Ohne sie wären delegierte Konten nach Ablauf einer Frist oder bei einer sensiblen Aktion nicht weitergekommen. Die Sperre „nicht vor Phase 2 freigeben“ entfällt damit. Phase 2 liefert nur noch das Popup.
- `UserSession.authenticated_at` und die Rohwerte `acr`, `amr`, `auth_time` in der Sitzung entfallen, weil nichts sie braucht.
- Der Ablauf steckt in `users/services/oidc_flow.py`, getrennt von der Tokenprüfung (`oidc_tokens.py`).
- `jfctl config set` kannte die Schalter `MFA_*` und `PRIVILEGED_SESSION_*` bisher nicht und lehnte auch das dokumentierte `MFA_REQUIRED_FOR_MEMBER_DATA` ab. Das ist behoben.
- Offen: die Warnung vor `OIDC_SUPERUSER_FROM_CLAIM` im Assistenten (Phase 4) und in `jfctl doctor`.

Dateien: `users/services/assurance.py` (neu), `users/services/oidc_tokens.py` (neu, aus `oidc_views.py` herausgelöst), `users/oidc_views.py`, `users/mfa_policy.py`, `users/session_views.py`, `users/mfa_views.py`, `settings_manager/models/oidc_config.py`, `settings_manager/models/oidc_acr_mapping.py` (neu), Migrationen, `jf_manager_backend/settings.py`.

1. `OIDCConfig.mfa_mode` (`local` | `provider_amr` | `provider_acr`) mit Datenmigration aus `trust_provider_mfa`; `trust_provider_mfa` danach entfernen (zweite Migration im selben PR ist in Ordnung, beide generiert).
2. `OIDCAcrMapping(oidc_config, acr_value, level)`; `OIDCConfig.step_up_acr`.
3. Umgebungsvariablen `OIDC_ALLOW_MFA_DELEGATION` (Standard `false`) und `OIDC_SUPERUSER_FROM_CLAIM` (Standard `true`). Der Serializer lehnt `mfa_mode != local` ab, solange die Freischaltung fehlt (400 mit Hinweis auf `jfctl`); bei Wegfall der Freischaltung fällt die Laufzeit auf `local` zurück, auch wenn die DB noch `provider_*` enthält.
4. `assurance.from_claims(claims, config, *, requested_at)` gibt `aal1`/`aal2` samt `auth_time` zurück. Regeln: `auth_time` Pflicht in delegierten Modi (fehlt es, gilt `aal1`). `acr` nur über die Mapping-Tabelle, unbekannte Werte gelten als `aal1`. `amr` nur im Modus `provider_amr`.
5. `assurance.write_session(request, result)` setzt `_auth_assurance`, `MFA_VERIFIED_KEY` (bei `aal2`) und `REAUTH_KEY` **nur** bei `aal2_fresh` oder, bei Konten ohne MFA-Pflicht, bei `auth_time` innerhalb der Step-up-Frist. `start_session_clock` darf `REAUTH_KEY` für OIDC-Anmeldungen nicht mehr pauschal setzen. Damit schließt sich die Lücke der stummen SSO-Wiederanmeldung bereits in Phase 1.
6. Login-Callback: Reicht der Nachweis nach dem Konto-Lookup nicht, folgt höchstens ein zweiter Authorize-Request (Merker im Flow-Schlüssel). Normale Konten mit MFA-Pflicht: Stufe 2. Privilegierte Konten: Stufe 2 mit `max_age=10`. Danach Fehler `assurance_insufficient`. PAR wird genutzt, wenn Discovery `pushed_authorization_request_endpoint` nennt; der Endpunkt durchläuft dieselbe URL-Prüfung wie der Token-Endpunkt.
7. Im Delegationsmodus: `begin_login` nimmt für OIDC-Konten keinen lokalen zweiten Faktor mehr an; MFA-Einrichtungs-Endpunkte antworten für `auth_source=oidc` mit 403 `mfa_managed_by_provider`; `MFAPolicyMiddleware` wertet die Sitzungsstufe statt `has_mfa` aus. Bereits eingerichtete lokale Faktoren von SSO-Konten bleiben gespeichert, werden aber nicht abgefragt (kein stilles Löschen).
8. `OIDC_SUPERUSER_FROM_CLAIM=false` → `admin_group` setzt `is_superuser` nicht mehr (nur noch Entzug). Jede Änderung von `is_superuser`/`is_staff` aus Claims schreibt einen Eintrag ins Sicherheitslog (`security.oidc`, nur IDs).
9. `UserSession.oidc_sid`, `assurance_level`, `authenticated_at`; Profil → „Angemeldete Geräte“ zeigt die Stufe.
10. JWKS und Discovery werden pro Issuer gecacht (Redis, 10 min; bei unbekanntem `kid` einmal neu laden).
11. **Einstellbare Zeiten:** `SecurityPolicy` um `mfa_reverify_seconds` und `step_up_max_age_seconds` erweitern, dazu `POLICY_FIELDS`, `CONFIGURATION_ENV_OVERRIDES`, Serializer, Einstellungskatalog und Oberfläche (Eingabe in Tagen bzw. Minuten, mit Grenzen und Erklärung). Änderungen an Sicherheitszeiten schreiben alten und neuen Wert ins Sicherheitslog (heute noch nicht der Fall). `mfa.recently_reauthenticated` liest die Frist aus `effective_policy()` statt aus `REAUTH_MAX_AGE`.
12. `MFAPolicyMiddleware` prüft das Alter von `MFA_VERIFIED_KEY` gegen `mfa_reverify_seconds` und antwortet nach Ablauf mit 403 `mfa_reverification_required`. Erreichbar bleiben nur Sitzungsstatus, Abmelden und die Bestätigung selbst. Das Frontend behandelt den Code wie `reauthentication_required`. Eine Bestätigung mit zweitem Faktor erneuert beide Zeitstempel; eine Bestätigung nur mit Passwort erneuert `MFA_VERIFIED_KEY` nie. Für SSO-Konten im Delegationsmodus greift die Frist erst mit Phase 2, weil erst dann der Weg zum IdP existiert; die Delegation wird deshalb **nicht vor Phase 2 freigegeben**.

Tests (`backend/api_tests/test_oidc_assurance.py`, Mocks wie in `test_oidc_flow.py`):

- je Modus: Token ohne `auth_time`, mit altem `auth_time`, mit unbekanntem `acr`, mit `acr` Stufe 2, mit `amr` MFA im Modus `provider_acr` (zählt nicht)
- privilegiertes Konto mit Stufe 1 oder gemerkter Stufe 2 → zweiter Authorize mit Stufe 2 und `max_age=10`, beim zweiten Mal Fehler
- Zeiten: Werte unter und über der Grenze → 400; Umgebungs-Sperre gewinnt; Verkürzen wirkt auf laufende Sitzungen; Frist knapp vor und nach Ablauf; Bestätigung nur mit Passwort verlängert die MFA-Frist nicht; privilegierte Konten brauchen MFA bei jeder Anmeldung, egal welche Zeiten gesetzt sind
- `mfa_mode=provider_acr` ohne Freischaltung → Serializer 400; Freischaltung entfernt → Laufzeit `local`
- MFA-Einrichtung für SSO-Konto im Delegationsmodus → 403; für lokales Konto weiterhin möglich
- `OIDC_SUPERUSER_FROM_CLAIM=false` → kein Superuser aus Claim, Entzug funktioniert
- Endpunktmatrix nach AGENTS.md: anonym, ohne `change_oidc_settings`, Abteilungsrolle ohne globales Recht (fremde Abteilung), berechtigt mit/ohne Step-up

Integrationstest (Phase-0-Umgebung, siehe Abschnitt 5): Login `kc.betreuer` → `aal1`; `kc.jugendwart` mit OTP → `aal2`; `kc.admin` mit IdP-Sitzung von gestern → Zwangs-Neuanmeldung; dieselben Fälle mit `ak.*`.

### Phase 2: Delegiertes Step-up im Popup (umgesetzt am 24.12.2026)

Der Rückfall auf den vollen Seitenwechsel und die Prüfungen bestehen seit Phase 1. Abweichungen vom ursprünglichen Plan unten:

- **Kein eigener Callback.** Das Popup nutzt `login/?confirm=1&popup=1` und den vorhandenen Callback. Sonst müsste jede Installation beim IdP eine zweite Redirect-URI eintragen.
- `method` im 403 entfällt: Der Dialog weiß aus `/auth/mfa/`, wer bestätigt.
- Statt `step_up_expires_at` liefert der Sitzungsstatus `step_up_confirmed_at`. Die SPA wiederholt die Anfrage nur, wenn dieser Wert neuer ist als vor dem Popup.
- `login_hint` entfällt. Der Benutzername in JF-Manager muss nicht dem beim IdP entsprechen.
- Die installierte App auf iOS bekommt immer den Seitenwechsel.
- Offen: Prüfung von Hand in Firefox, Safari und als installierte App.

Dateien: `users/oidc_step_up_views.py` (neu), `users/step_up.py`, URL-Datei der Auth-Views, `frontend/src/components/security/StepUpDialog.vue`, `frontend/src/api/index.ts`, `frontend/src/stores/auth.ts`, `frontend/src/views/auth/OidcStepUpDone.vue` (neu, Abschlussseite für das Popup).

1. `require_step_up` liefert im 403 zusätzlich `method: "local" | "provider"` (abhängig von `auth_source` und `mfa_mode`). Bestehende Clients ignorieren das Feld.
2. `GET /api/v1/auth/oidc/step-up/start/` (angemeldet): eigener Flow-Schlüssel `_oidc_step_up_flow` mit `state`, `nonce`, `verifier`, `started_at`, `expected_sub`; Redirect mit `step_up_acr` als `claims`-Parameter, `essential: true` (nur `provider_acr`), `max_age=10`, per PAR, wenn angeboten, `login_hint=<preferred_username>`.
3. `GET /api/v1/auth/oidc/step-up/callback/`: gleiche Token-Prüfung wie Login über `oidc_tokens`, zusätzlich `sub == expected_sub`, `auth_time ≥ started_at − 10`, Stufe 2. Bei Erfolg nur `REAUTH_KEY` und `MFA_VERIFIED_KEY` erneuern, kein `login()`, kein Wechsel des Session-Keys, keine Rollen-Synchronisation. Antwort: Redirect auf die SPA-Seite `/auth/oidc/step-up/done`. Sie meldet sich per `BroadcastChannel` und schließt das Popup.
4. Frontend: Der Dialog zeigt bei `method=provider` einen Knopf „Beim Anmeldedienst bestätigen“; erst dieser Klick öffnet das Popup. Nach der Nachricht oder beim Zurückkehren ins Fenster fragt die SPA den Sitzungsstatus ab (neues Feld `step_up_expires_at`) und wiederholt die Anfrage nur, wenn der Server die Bestätigung meldet. Ist das Popup blockiert oder kommt es nicht zurück, bietet der Dialog den vollen Redirect über `step-up/start/?return=<pfad>` an (`return` durch `safe_next`). Danach erscheint „Bestätigt – bitte Aktion wiederholen“.
5. Der Weg über `ReauthenticateView` für SSO-Konten (`sso_reauthentication_required`) entfällt im Delegationsmodus; im Modus `local` bleibt er.

Tests:

- Backend: falsches `sub`, altes `auth_time`, fehlender/zu niedriger `acr` (auch gemerkte Stufe 2), wiederverwendeter `state`, Step-up-Callback ohne Sitzung, Step-up-Callback einer anderen Sitzung, Erfolg setzt nur die beiden Zeitstempel (Session-Key unverändert, Rollen unverändert)
- Frontend (Vitest): Nachricht ohne bestätigten Sitzungsstatus löst keine Wiederholung aus; Popup blockiert → Redirect; fehlende Nachricht → Prüfung beim Zurückkehren; Wiederholung genau einmal
- Integration/E2E (Phase-0-Umgebung): Rollenänderung als `kc.jugendwart` → Popup → OTP → Änderung gespeichert; dieselbe Aktion mit manipuliertem `acr_values=aal1` in der Popup-URL → abgelehnt; mit Keycloak die Manipulation aus Szenario 13 der Matrix (`max_age` entfernt) → durch PAR nicht möglich; mit authentik drei Step-ups hintereinander, jedes fragt nach dem Code

### Phase 3: Back-Channel-Logout und SSO-Sitzungsdauer (umgesetzt am 24.12.2026)

Abweichungen vom ursprünglichen Plan unten:

- **`backchannel_logout_enabled` entfällt.** Die Adresse ist mit SSO aktiv (Begründung: Architektur 5.3). Die Einstellungen zeigen sie schon jetzt zum Kopieren.
- Die Drossel zählt nur abgelehnte Token.
- Die `sid` übersteht jetzt auch eine Anmeldung, die auf den lokalen zweiten Faktor wartet. Bisher ging sie dort verloren.
- **Punkt 4 (Abmelden auch beim IdP) ist nicht umgesetzt.** Ohne `id_token_hint` zeigt Keycloak eine Rückfrage, und die Abmeldung würde alle anderen Anwendungen des Dienstes mit beenden. Das soll die Organisation entscheiden.

`make sso-test` prüft Abmeldung, Deaktivieren und „alle Sitzungen abmelden“ gegen beide IdPs (`jf-logout.cjs`).

Dateien: `users/oidc_logout_views.py` (neu), `users/services/oidc_tokens.py`, `users/session_policy.py`, `settings_manager/models/oidc_config.py`, `settings_manager/models/security_policy.py`, `settings_manager/runtime_policy.py`.

1. `POST /api/v1/auth/oidc/backchannel-logout/`: ohne Sitzung, CSRF-frei (begründet im Code: Server-zu-Server, Echtheit über die Signatur), eigene Drossel (z. B. 60/min pro IP). Prüfung nach OIDC Back-Channel Logout 1.0: `iss`, `aud`, `iat` (±5 min), `jti` (Replay-Cache bis `iat` + 10 min), `events` enthält `http://schemas.openid.net/event/backchannel-logout`, `sid` oder `sub`, **kein** `nonce`. Löscht die passenden Sitzungen. Antwort 200 bzw. 400, nie Details.
2. `OIDCConfig.backchannel_logout_enabled`; im Assistenten wird die URL zum Kopieren angezeigt.
3. `SecurityPolicy.sso_session_max_age_seconds` als Höchstdauer für OIDC-Sitzungen (1 h bis 30 Tage, Standard 30 Tage, Umgebungs-Sperre `SSO_SESSION_MAX_AGE_SECONDS`). Es gilt jeweils die kürzere Grenze aus diesem Wert und dem Sitzungsprofil.
4. Abmelden in JF-Manager: optional RP-initiated Logout zum IdP (`end_session_endpoint`, `id_token_hint` wird dafür **nicht** gespeichert → nur `client_id` + `post_logout_redirect_uri`). Entscheidung in der Umsetzung, falls der IdP es ohne Hint unterstützt.

Tests: gefälschte Signatur, falsches `aud`, `nonce` vorhanden, fehlendes `events`, Replay, `sid` unbekannt (200, nichts gelöscht), `sub`-Logout löscht nur OIDC-Sitzungen dieses Kontos, nicht lokale Sitzungen anderer Konten. Integration: Abmeldung bei beiden, Deaktivierung in authentik und „alle Sitzungen abmelden“ in Keycloak beenden die JF-Sitzung (authentik bis 45 s, weil der Versand über den Worker läuft).

### Phase 4: Einrichtungsassistent in der Oberfläche (umgesetzt am 25.12.2026)

Abweichungen vom ursprünglichen Plan unten:

- **Sieben statt acht Schritte:** Issuer und Zugangsdaten stehen zusammen in „Verbindung“.
- **Microsoft Entra ID ist keine eigene Auswahl.** Der Dienst liefert kein `email_verified`, und wir können ihn nicht testen. Er läuft unter „Anderer Dienst“. Die Nextcloud-Anleitung ist als ungeprüft gekennzeichnet.
- Der Bericht der Probeanmeldung liegt im Cache (höchstens fünf Minuten, einmal lesbar), die Sitzung hält nur eine zufällige Kennung.
- Der Nachweis für `provider_*` gilt für Assistent und API gleichermaßen. Er verlangt zwei getrennte Bestätigungen desselben Kontos mit genau den Einstellungen, die gespeichert werden. Eine Probeanmeldung von eben zählt nicht mit.
- Der zweite Faktor lässt sich nur noch im Assistenten umstellen; das Formular zeigt den Stand.
- Statt neuer `sso.ts` wurden `types/oidc.ts` und `api/oidc.ts` erweitert.
- Offen: die Warnung zu `OIDC_SUPERUSER_FROM_CLAIM` in `jfctl doctor`. Der Assistent warnt bereits.

`make sso-test` prüft den Assistenten gegen beide IdPs (`jf-wizard.cjs`, S13), `make sso-handbook` richtet JF-Manager damit ein.

Ziel: Wer SSO einrichtet, wird Schritt für Schritt durch die Konfiguration **beim IdP** und in JF-Manager geführt. Fehlerhafte Einstellungen fallen vor dem Aktivieren auf und nicht erst bei der ersten echten Anmeldung.

Struktur nach AGENTS.md:

```
frontend/src/
├── types/sso.ts
├── api/sso.ts                       # nutzt bestehende /settings/oidc/ + neue Prüf-Endpunkte
├── stores/ssoSetup.ts               # Zustand des Assistenten, Laden/Fehler
├── components/settings/sso/
│   ├── providerGuides.ts            # Anleitungstexte je Provider (Daten, keine Logik)
│   ├── atoms/CopyField.vue          # Wert + Kopieren-Knopf
│   ├── molecules/CapabilityCheck.vue
│   ├── molecules/ClaimsReport.vue
│   ├── molecules/MappingPreview.vue
│   └── organisms/SsoSetupWizard.vue
```

Schritte:

1. **Provider wählen:** Keycloak, authentik, Nextcloud, Microsoft Entra ID, generisch. Bestimmt Anleitungstexte und Vorschläge (Gruppen-Claim, ACR-Werte). Die bestehenden Nextcloud-Texte in `OidcSettingsForm.vue` wandern nach `providerGuides.ts`.
2. **Beim Provider anlegen:** Anleitung mit Kopierfeldern für Redirect-URI, Step-up-Redirect-URI, Back-Channel-Logout-URL, Post-Logout-URL, benötigte Scopes, Client-Typ „vertraulich“, PKCE S256. Je Provider konkret, z. B. Keycloak: „Client authentication: On“, „Proof Key for Code Exchange: S256“, „Backchannel logout session required: On“, Mapper „Group Membership“ mit „Full group path: Off“, ACR-to-LoA unter „Advanced → ACR to LoA Mapping“, „Max Age“ 0 für Stufe 2. Hinweis: Beim Deaktivieren eines Kontos zusätzlich dessen Sitzungen abmelden. authentik: Provider-Typ „OAuth2/OpenID“, „Client type: Confidential“, Grant Type „Authorization Code“, Logout-Methode „Back-channel“ mit Logout-URI, eigenes E-Mail-Mapping mit `email_verified: True` (ab Werk `False`, JF-Manager lehnt neue Konten sonst ab), eigener Anmelde-Flow mit „Last validation threshold“ 0. `groups` ist im Standard-Scope `profile` enthalten.
3. **Issuer prüfen:** erweitert den bestehenden `test-discovery`-Endpunkt um eine Fähigkeitsprüfung: HTTPS, Endpunkte auf dem Issuer-Host, `S256` in `code_challenge_methods_supported`, `acr_values_supported`, `claims_parameter_supported`, `backchannel_logout_supported`. Ergebnis als Ampel mit Erklärung, was fehlt und wofür es gebraucht wird.
4. **Zugangsdaten:** Client-ID und Secret (wie heute, Secret nur schreibbar).
5. **Probeanmeldung:** `POST /api/v1/auth/oidc/test-login/start/` (Recht `change_oidc_settings` + Step-up) öffnet ein Popup mit eigenem Flow-Schlüssel. Der Callback legt **kein Konto an, meldet niemanden an und synchronisiert keine Rollen.** Er speichert nur einen Bericht in der Sitzung der einrichtenden Person: welche Claims kamen (Namen, bei `groups`/`acr`/`amr`/`auth_time`/`email_verified` auch Werte), was daraus würde (Stufe, Rollen laut Mapping, wäre das Konto privilegiert, gäbe es einen Konflikt mit einem bestehenden Konto gleicher E-Mail). Danach optional „Step-up testen“ mit `max_age=10`. Der Bericht wird nach dem Abruf gelöscht und nie protokolliert.
6. **Gruppen und Abteilungen:** bestehende Mappings, ergänzt um eine Vorschau „Gruppen aus der Probeanmeldung → Abteilungsrollen“ und Warnungen: Mapping vergibt privilegierte Rechte; `revoke_on_mismatch` aus (Rollen bleiben nach Austritt im IdP bestehen); Mapping ohne Abteilung.
7. **MFA-Delegation:** nur sichtbar, wenn `OIDC_ALLOW_MFA_DELEGATION` gesetzt ist; sonst Hinweis mit dem `jfctl`-Befehl. Auswahl `mfa_mode`, ACR-Mapping (Vorschläge aus Discovery und Probeanmeldung), Step-up-ACR. Der Modus `provider_*` lässt sich erst speichern, wenn eine Probeanmeldung Stufe 2 **und** ein Step-up-Test mit frischem Nachweis erfolgreich waren (Serverprüfung über einen kurzlebigen Nachweis in der Sitzung). Der Step-up-Test läuft zweimal hintereinander. Ob der IdP dabei wirklich beide Male nach dem zweiten Faktor gefragt hat, kann der Server nicht sehen; der Assistent fragt es ausdrücklich ab und erklärt bei „nein“, welche Merkdauer im IdP auf 0 gehört. Daneben stehen die einstellbaren Zeiten.
8. **Aktivieren:** Checkliste (alle vorigen Schritte grün, mindestens ein lokales Superuser-Konto mit lokalem MFA vorhanden als Notzugang), dann `enabled=true`. `hide_local_login` erst danach anbieten.

Tests: Vitest für Store und Wizard-Logik (Schrittfreigabe, gesperrte Felder bei Umgebungs-Sperre); Backend-Matrix für `test-login` (anonym, ohne Recht, Abteilungsrolle, berechtigt ohne Step-up → 403 `reauthentication_required`, berechtigt mit Step-up); Nachweis, dass `test-login` weder `CustomUser` noch `UserDepartmentRole` anlegt; Browser-E2E des Assistenten gegen Keycloak und authentik aus Phase 0, mit Screenshots fürs Handbuch (`docs/handbook/administrators/integrations.md`).

### Phase 5: SCIM (zurückgestellt am 25.12.2026)

Grundsätzlich beschlossen, aber vorerst nicht begonnen. Umfang siehe [scim-preplanning.md](scim-preplanning.md), Grenzen siehe [ADR](../architecture/adr-scim-machine-access.md). Beginnt nach Phase 3, weil das Deaktivieren die Zuordnung von Sitzungen zu IdP-Konten nutzt.

1. **Erprobung:** authentik-SCIM-Provider gegen einen kleinen Mitschnitt-Endpunkt in `dev/sso/`, um die offenen Fragen aus der Vorplanung zu klären (`externalId` = `sub`, PATCH oder PUT, Verhalten bei 409).
2. **Konten:** Maschinenzugang, `jfctl`-Befehle, Discovery-Endpunkte, `Users`, Test über alle Routen.
3. **Gruppen:** `ExternalGroup`, `Groups`, gemeinsames Mapping mit OIDC, Freigabe für privilegierte Rollen.
4. **Oberfläche:** Status und Protokoll, Schritt „SCIM“ im Einrichtungsassistenten mit Anleitung für authentik.

## 5. Anweisungen für die Entwicklung (gilt für Menschen und Agents)

1. **Jede Änderung an `users/oidc*`, `users/services/assurance.py`, `users/services/oidc_tokens.py`, `users/step_up.py`, `users/mfa_policy.py` oder `users/session_policy.py` wird gegen echte IdPs geprüft**, nicht nur gegen Mocks: `make sso-up-app`, danach `make sso-test` (Browser-Szenarien gegen Keycloak **und** authentik). Ergebnis im PR mit Versionen der Images angeben.
2. **Unit-Tests mit Mocks bleiben Pflicht** (schnell, laufen in der CI ohne Container). Die Integrationstests ersetzen sie nicht, sie prüfen die Annahmen der Mocks. Weicht ein IdP von der Annahme ab, wird zuerst der Mock angepasst und der Fall als Unit-Test ergänzt.
3. **Keine Testausnahmen im Produktionscode.** Kein `if settings.DEBUG: skip https`, kein `verify=False`, keine erlaubten `alg=none`/HS256 „für lokal“. Wer eine Prüfung lockern will, um lokal testen zu können, hat ein Problem mit der Testumgebung, nicht mit der Prüfung.
4. **Negative Fälle zuerst.** Für jeden neuen Prüfschritt zuerst den Test schreiben, der ein manipuliertes Token, einen alten Zeitstempel oder ein fremdes `sub` abweist.
5. **Claims-Matrix aktuell halten.** Bei einem Versionssprung von Keycloak oder authentik `make sso-probe` erneut laufen lassen und die Matrix im selben PR aktualisieren.
6. **Echte Geheimnisse nie in `dev/sso/`.** Testkonten, OTP-Geheimnisse und Client-Secrets dort sind öffentlich und nur für `*.localhost` gültig. Das Seed-Skript verweigert den Start außerhalb von `https://jf.localhost`.
7. **CI:** Job `sso-integration` (Keycloak, schlank) läuft bei PRs, die die oben genannten Dateien ändern. authentik (mehr Container) läuft nächtlich und per `workflow_dispatch`. Beide laden Playwright-Traces (noch einzurichten) bei Fehlern hoch.
8. **Datenschutz:** Claims werden nie mit Werten geloggt (bestehende Regel in `oidc_views.py`). Die Probeanmeldung zeigt Werte nur der einrichtenden Person selbst und speichert sie nicht.

Szenarienkatalog für `make sso-test` (je IdP, wo die Matrix es zulässt):

| Nr. | Szenario | Erwartung |
| --- | --- | --- |
| S1 | Betreuer ohne Mitgliederdaten-Pflicht, nur Passwort | angemeldet, `aal1` |
| S2 | Jugendleiter (liest Mitgliederdaten), nur Passwort, Modus `local` | Pending, lokaler zweiter Faktor |
| S3 | wie S2, Modus `provider_acr`/`provider_amr`, mit OTP beim IdP | angemeldet, `aal2`, kein lokaler Faktor |
| S4 | wie S3, IdP merkt sich den zweiten Faktor 10 Tage | Keycloak: angemeldet, `aal2`; authentik: `aal1`, Hinweis auf „Last validation threshold“ |
| S5 | Admin mit bestehender IdP-Sitzung und gemerktem zweitem Faktor | OTP wird trotzdem abgefragt, danach `aal2_fresh` |
| S6 | Step-up bei Rollenänderung | Popup, OTP, Aktion gespeichert |
| S7 | Step-up mit manipuliertem `acr_values` | abgewiesen |
| S8 | Step-up, im Popup anderes Konto gewählt | abgewiesen, Sitzung unverändert |
| S9 | Abmeldung beim IdP | JF-Sitzung beendet (Back-Channel) |
| S10 | Konto beim IdP deaktiviert | authentik: JF-Sitzung beendet; Keycloak: erst nach „alle Sitzungen abmelden“; nächster Login bei beiden abgewiesen |
| S11 | Gruppe beim IdP entzogen, `revoke_on_mismatch` an | Rolle nach nächstem Login entfernt |
| S12 | Delegation per `jfctl` zurückgenommen | Laufzeit `local`, SSO-Konten brauchen wieder lokalen Faktor |
| S13 | Probeanmeldung im Assistenten | Bericht korrekt, kein Konto angelegt |
| S14 | Step-up, während der IdP sich den zweiten Faktor merkt | OTP wird abgefragt; ein Token mit nur gemerkter Stufe 2 wird abgewiesen |
| S15 | `mfa_reverify_seconds` läuft in offener Sitzung ab | keine Abmeldung; zweiter Faktor, danach geht es weiter |
| S16 | Popup blockiert | voller Redirect, Bestätigung gilt, Hinweis zum Wiederholen |

## 6. Betrieb und `jfctl`

- Neue Variablen in `app.env` (Beschreibung in `docs/operations/session-auth.md` und `example.env`): `OIDC_ALLOW_MFA_DELEGATION`, `OIDC_SUPERUSER_FROM_CLAIM`, `MFA_REVERIFY_SECONDS`, `STEP_UP_MAX_AGE_SECONDS`, `SSO_SESSION_MAX_AGE_SECONDS`. Die drei Zeiten sind nur nötig, um einen Wert für die Oberfläche zu sperren.
- Bedienung über `jfctl config edit` (besteht, mit Syntaxprüfung). Vorschlag für eine spätere Bequemlichkeit: `jfctl security show` listet alle Sicherheitsschalter mit Quelle und Wirkung; `jfctl security set mfa-delegation on|off` schreibt `app.env` und startet die Dienste neu. Für `jfctl` gilt die bestehende Regel: Trockenlauf zuerst, Integrationstest gegen einen echten Dienst (`ops/tests/integration`).
- `jfctl doctor` und der Betriebsstatus warnen, wenn Delegation aktiv ist, aber `mfa_mode=local` (Schalter ohne Wirkung), oder wenn `OIDC_SUPERUSER_FROM_CLAIM=true` und `admin_group` gesetzt ist.
- Changelog und Update-Hinweise: Migration `trust_provider_mfa` → `mfa_mode` ist verhaltensgleich. Neu ist, dass `auth_time` in delegierten Modi Pflicht wird; IdPs ohne `auth_time` fallen dann auf `aal1` zurück. Ebenfalls neu ist die Wiederholung des zweiten Faktors nach höchstens 30 Tagen. Beides gehört in die Update-Hinweise.

## 7. Dokumentation

- `docs/operations/session-auth.md`: Abschnitt SSO neu (Modi, Freischaltung, Back-Channel-Logout, Sitzungsdauer)
- `docs/handbook/administrators/sso.md`: bebilderte Anleitung für Keycloak und authentik (gebaut mit Phase 1, Bilder aus `make sso-handbook`); mit Phase 4 um den Assistenten ergänzen
- `docs/planning/configuration-catalog.md`: neue Felder und Umgebungs-Sperren
- `docs/privacy/`: TOM ergänzen (Delegation der Authentisierung an den IdP der Organisation, Auftragsverarbeitung prüfen, falls der IdP extern betrieben wird)
- Diese Datei und `docs/architecture/sso-assurance.md` nach jeder Phase auf den gebauten Stand bringen

## 8. Quellen

- Keycloak Server Admin Guide, ACR to LoA mapping: https://www.keycloak.org/docs/latest/server_admin/index.html#_mapping-acr-to-loa-realm
- authentik Authenticator Validation Stage (Last validation threshold): https://docs.goauthentik.io/add-secure-apps/flows-stages/stages/authenticator_validate/
- authentik Back-Channel-Logout: https://docs.goauthentik.io/add-secure-apps/providers/oauth2/frontchannel_and_backchannel_logout/
- authentik Step-up/ACR (offen): https://github.com/goauthentik/authentik/issues/24270
- OpenID Connect Back-Channel Logout 1.0: https://openid.net/specs/openid-connect-backchannel-1_0.html
- Keycloak, Max Age je Stufe: https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/authentication/flows.adoc
- RFC 8176 (amr-Werte), RFC 9470 (Step-up Authentication Challenge), RFC 9207 (Issuer im Callback)
