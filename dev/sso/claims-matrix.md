# Claims-Matrix (gemessen)

Erzeugt von `make sso-probe` am 2026-12-22, nicht von Hand ändern. Images: `ghcr.io/goauthentik/server:2026.11.1`, `quay.io/keycloak/keycloak:26.8.4`.
Auswertung: `docs/architecture/sso-assurance.md`, Abschnitt 4.3.

## Keycloak

| Nr. | Schritt | Abgefragt / Ergebnis | `acr` | `amr` | `auth_time` | Weiteres |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Nur Passwort, kein Faktor eingerichtet: ohne Vorgabe | benutzer + passwort | `aal1` | `["pwd"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 2–3 | Zweiter Faktor, danach stille Wiederanmeldung: `acr_values=aal2` | benutzer + passwort + code | `aal2` | `["pwd","otp"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 2–3 | Zweiter Faktor, danach stille Wiederanmeldung: gleiche Anfrage noch einmal | **nichts** | `aal2` | `["pwd","otp"]` | **unverändert** | sid ja, email_verified true, groups ["jf-wache1"] |
| 4/10 | Faktor ist gemerkt, dann `max_age=0`: erste Anmeldung | benutzer + passwort + code | `aal2` | `["pwd","otp"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 4/10 | Faktor ist gemerkt, dann `max_age=0`: `max_age=0` | passwort + code | `aal2` | `["pwd","otp"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 5/10 | Faktor ist gemerkt, dann `prompt=login`: erste Anmeldung | benutzer + passwort + code | `aal2` | `["pwd","otp"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 5/10 | Faktor ist gemerkt, dann `prompt=login`: `prompt=login` | passwort + code | `aal2` | `["pwd","otp"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 8 | Abmeldung beim IdP: Abmeldung | POST nach 6.5 s; sid passt; sub passt; events ok; nonce fehlt (richtig) | | | | |
| 9 | Konto beim IdP deaktiviert: Deaktivierung per API | KEIN POST innerhalb von 10 s | | | | |
| 9 | Konto beim IdP deaktiviert: zusätzlich „alle Sitzungen abmelden“ | POST nach 1.4 s; sid passt; sub passt; events ok; nonce fehlt (richtig) | | | | |
| 11 | Step-up mit `max_age=10` zweimal hintereinander, Faktor ist gemerkt: erste Anmeldung | benutzer + passwort + code | `aal2` | `["pwd","otp"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 11 | Step-up mit `max_age=10` zweimal hintereinander, Faktor ist gemerkt: Step-up 1 | passwort + code | `aal2` | `["pwd","otp"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 11 | Step-up mit `max_age=10` zweimal hintereinander, Faktor ist gemerkt: Step-up 2 | passwort + code | `aal2` | `["pwd","otp"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 12 | Step-up im Popup (Chrome): Popup | passwort + benutzer + passwort + code | `aal2` | `["pwd","otp"]` | neu | COOP: keiner; BroadcastChannel: kommt an; window.opener: vorhanden |
| 6–7 | Von Stufe 1 auf Stufe 2: ohne Vorgabe | benutzer + passwort | `aal1` | `["pwd"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 6–7 | Von Stufe 1 auf Stufe 2: `acr_values=aal2` | code | `aal2` | `["pwd","otp"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 7b | Stufe 2 verlangt, kein Faktor eingerichtet: `acr` essential `aal2` | FAKTOR EINRICHTEN (Anmeldung geht erst danach weiter) | | | | |
| 7c | Unbekannte Stufe: `acr_values=gibtsnicht` | benutzer + passwort | `aal1` | `["pwd"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 13 | Manipulation: Passwortstufe abgelaufen, Faktor gemerkt, `max_age` aus der URL entfernt: erste Anmeldung | benutzer + passwort + code | `aal2` | `["pwd","otp"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 13 | Manipulation: Passwortstufe abgelaufen, Faktor gemerkt, `max_age` aus der URL entfernt: Step-up ohne `max_age` | passwort | `aal2` | `["pwd","otp"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 13 | Manipulation: Passwortstufe abgelaufen, Faktor gemerkt, `max_age` aus der URL entfernt: Step-up mit `max_age` | passwort + code | `aal2` | `["pwd","otp"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 14 | Step-up mit PAR (Parameter nicht im Browser): erste Anmeldung | benutzer + passwort + code | `aal2` | `["pwd","otp"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 14 | Step-up mit PAR (Parameter nicht im Browser): Step-up per PAR | passwort + code | `aal2` | `["pwd","otp"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |

Discovery:

- `acr_values_supported`: `["aal1","aal2","0","1","2"]`
- `claims_parameter_supported`: `true`
- `backchannel_logout_supported`: `true`
- `backchannel_logout_session_supported`: `true`
- `code_challenge_methods_supported`: `["plain","S256"]`
- `pushed_authorization_request_endpoint`: `"https://keycloak.localhost/realms/jf-dev/protocol/openid-connect/ext/par/request"`

## authentik

| Nr. | Schritt | Abgefragt / Ergebnis | `acr` | `amr` | `auth_time` | Weiteres |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Nur Passwort, kein Faktor eingerichtet: ohne Vorgabe | benutzer + passwort | `goauthentik.io/providers/oauth2/default` | `["pwd"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 2–3 | Zweiter Faktor, danach stille Wiederanmeldung: ohne Vorgabe | benutzer + passwort + code | `goauthentik.io/providers/oauth2/default` | `["pwd","mfa"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 2–3 | Zweiter Faktor, danach stille Wiederanmeldung: gleiche Anfrage noch einmal | **nichts** | `goauthentik.io/providers/oauth2/default` | `["pwd","mfa"]` | **unverändert** | sid ja, email_verified true, groups ["jf-wache1"] |
| 4/10 | Faktor ist gemerkt, dann `max_age=0`: erste Anmeldung | benutzer + passwort + code | `goauthentik.io/providers/oauth2/default` | `["pwd","mfa"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 4/10 | Faktor ist gemerkt, dann `max_age=0`: `max_age=0` | benutzer + passwort | `goauthentik.io/providers/oauth2/default` | `["pwd"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 5/10 | Faktor ist gemerkt, dann `prompt=login`: erste Anmeldung | benutzer + passwort + code | `goauthentik.io/providers/oauth2/default` | `["pwd","mfa"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 5/10 | Faktor ist gemerkt, dann `prompt=login`: `prompt=login` | benutzer + passwort | `goauthentik.io/providers/oauth2/default` | `["pwd"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 8 | Abmeldung beim IdP: Abmeldung | POST nach 11.0 s; sid passt; sub passt; events ok; nonce fehlt (richtig) | | | | |
| 9 | Konto beim IdP deaktiviert: Deaktivierung per API | POST nach 10.7 s; sid passt; sub passt; events ok; nonce fehlt (richtig) | | | | |
| 11 | Step-up mit `max_age=10` zweimal hintereinander, Faktor ist gemerkt: erste Anmeldung | benutzer + passwort + code | `goauthentik.io/providers/oauth2/default` | `["pwd","mfa"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 11 | Step-up mit `max_age=10` zweimal hintereinander, Faktor ist gemerkt: Step-up 1 | benutzer + passwort | `goauthentik.io/providers/oauth2/default` | `["pwd"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 11 | Step-up mit `max_age=10` zweimal hintereinander, Faktor ist gemerkt: Step-up 2 | benutzer + passwort | `goauthentik.io/providers/oauth2/default` | `["pwd"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 12 | Step-up im Popup (Chrome): Popup | benutzer + passwort + code | `goauthentik.io/providers/oauth2/default` | `["pwd","mfa"]` | neu | COOP: keiner; BroadcastChannel: kommt an; window.opener: vorhanden |
| 13 | Faktor immer abgefragt (threshold 0), `prompt=login` mehrfach: erste Anmeldung | benutzer + passwort + code | `goauthentik.io/providers/oauth2/default` | `["pwd","mfa"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 13 | Faktor immer abgefragt (threshold 0), `prompt=login` mehrfach: `prompt=login` 1 | benutzer + passwort + code | `goauthentik.io/providers/oauth2/default` | `["pwd","mfa"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 13 | Faktor immer abgefragt (threshold 0), `prompt=login` mehrfach: `prompt=login` 2 | **nichts** | `goauthentik.io/providers/oauth2/default` | `["pwd","mfa"]` | **unverändert** | sid ja, email_verified true, groups ["jf-wache1"] |
| 14 | Faktor immer abgefragt (threshold 0), Step-up mit `max_age=10`: erste Anmeldung | benutzer + passwort + code | `goauthentik.io/providers/oauth2/default` | `["pwd","mfa"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 14 | Faktor immer abgefragt (threshold 0), Step-up mit `max_age=10`: stille Wiederanmeldung | **nichts** | `goauthentik.io/providers/oauth2/default` | `["pwd","mfa"]` | **unverändert** | sid ja, email_verified true, groups ["jf-wache1"] |
| 14 | Faktor immer abgefragt (threshold 0), Step-up mit `max_age=10`: Step-up 1 | benutzer + passwort + code | `goauthentik.io/providers/oauth2/default` | `["pwd","mfa"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |
| 14 | Faktor immer abgefragt (threshold 0), Step-up mit `max_age=10`: Step-up 2 | benutzer + passwort + code | `goauthentik.io/providers/oauth2/default` | `["pwd","mfa"]` | neu | sid ja, email_verified true, groups ["jf-wache1"] |

Discovery:

- `acr_values_supported`: `["goauthentik.io/providers/oauth2/default"]`
- `claims_parameter_supported`: `false`
- `backchannel_logout_supported`: `true`
- `backchannel_logout_session_supported`: `true`
- `code_challenge_methods_supported`: `["plain","S256"]`
- `pushed_authorization_request_endpoint`: `fehlt`
