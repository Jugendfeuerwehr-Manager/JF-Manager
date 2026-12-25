# SSO-Entwicklungsumgebung

Echte Identity Provider für die Arbeit an der SSO-Anmeldung: Keycloak und authentik hinter Caddy mit TLS. **Nur für die Entwicklung.** Passwörter und OTP-Geheimnisse stehen offen im Repository, erreichbar ist nur `127.0.0.1:443`.

Hintergrund: [Architektur](../../docs/architecture/sso-assurance.md), [Plan](../../docs/planning/sso-mfa-delegation-plan.md).

## Start

Voraussetzungen: Docker mit etwa 3 GB freiem Speicher, freier Port 443, Node, Chrome.

```bash
make sso-up        # Keycloak und authentik
make sso-up-app    # zusätzlich JF-Manager aus dem Arbeitsstand
make sso-down      # stoppen, Daten bleiben
docker compose -f dev/sso/compose.yml --profile app down -v   # stoppen und Daten löschen
```

Der erste Start dauert einige Minuten, weil authentik seine Datenbank anlegt und die Images gebaut werden. Der Keycloak-Realm wird bei jedem neuen Container frisch importiert, der authentik-Blueprint bei jedem Start eingespielt.

| Adresse | Zugang |
| --- | --- |
| <https://keycloak.localhost/admin/> | `admin` / `nur-dev-admin`, Realm `jf-dev` |
| <https://authentik.localhost/> | `akadmin` / `nur-dev-admin` |
| <https://jf.localhost/> | über SSO, nach `make sso-test` oder `seed_jf.py` |

Für Handtests warnt der Browser vor der unbekannten CA. Sie liegt nach dem ersten Start in `dev/sso/.ca/root.crt`. Wer sie im System als vertrauenswürdig einträgt, sollte sie danach wieder entfernen: Mit dem Schlüssel daneben lassen sich Zertifikate für beliebige Adressen ausstellen.

## Testkonten

Passwort überall `nur-dev-passwort`. In authentik beginnen die Namen mit `ak.` statt `kc.`.

| Konto | Gruppen | Zweiter Faktor |
| --- | --- | --- |
| `kc.admin` | `jf-admin` | ja |
| `kc.jugendwart` | `jf-jugendwart`, `jf-wache1` | ja |
| `kc.betreuer` | `jf-wache1` | nein |
| `kc.inventar` | `jf-wache2` | nein |

Geheimnis für eine Authenticator-App (Base32): `JJDEIRKWJ5KFAU2FINJEKVBQGEZDGNBV`.

## Messen und testen

Beide Skripte steuern das installierte Chrome über `playwright-core`:

```bash
npm install --prefix /tmp/jf-e2e --no-save playwright-core@1.56.1
export PLAYWRIGHT_MODULE=/tmp/jf-e2e/node_modules/playwright-core

make sso-probe     # Verhalten der IdPs messen, schreibt claims-matrix.md (etwa 2 min)
make sso-test      # An- und Abmeldung in JF-Manager über beide IdPs
make sso-handbook  # SSO nach Handbuch einrichten, Bilder aufnehmen (etwa 3 min)
```

| Variable | Wirkung |
| --- | --- |
| `PROBE_IDP=keycloak` / `authentik` | nur ein IdP; die Matrix wird dann nicht geschrieben |
| `PROBE_ONLY=11,14` | nur diese Szenarien; ebenso ohne Schreiben |
| `HEADED=1` | Browser sichtbar |
| `CHROME_PATH` | anderer Browserpfad |
| `JF_SSO_IDP=keycloak` / `authentik` | `make sso-test` und `make sso-handbook` nur gegen einen IdP |
| `JF_SSO_SHOTS=<ordner>` | `make sso-test` legt dort Bildschirmfotos ab, `make sso-handbook` statt in `docs/handbook/images/` |
| `PROBE_BIND=0.0.0.0` | unter Linux nötig, damit Caddy das Messskript auf dem Host erreicht |

`make sso-test` prüft je IdP beide Einstellungen (JF-Manager oder der IdP prüft den zweiten Faktor), danach die Wiederholung nach Ablauf der Frist, eine Bestätigung im Popup und eine mit Seitenwechsel und eine manipulierte Anfrage. Danach prüft es mit zwei Browsern, dass Abmelden und Sperren beim IdP die Sitzungen in JF-Manager beenden. Zum Schluss geht es den Einrichtungsassistenten durch: Probeanmeldung ohne neues Konto, beide Prüfungen des zweiten Faktors, Einschalten. Es setzt dafür die OIDC-Einstellungen und Testkonten in `jf.localhost` jedes Mal zurück.

`make sso-handbook` klickt die [Anleitung im Handbuch](../../docs/handbook/administrators/sso.md) in den echten Oberflächen durch (Keycloak-Realm `feuerwehr`, authentik-Anwendung `jugendfeuerwehr`) richtet JF-Manager über den Assistenten ein und meldet sich damit an. Bricht es ab, passt die Anleitung nicht mehr zur Version.

Nach einem Versionssprung der Images: `make sso-probe` laufen lassen, die Änderung an `claims-matrix.md` prüfen und mit einchecken.
