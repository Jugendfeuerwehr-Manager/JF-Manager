# Synology: Reverse Proxy und Zertifikat

Auf einer Synology belegt DSM die Ports 80 und 443. JF-Manager läuft dort deshalb hinter dem Reverse Proxy von DSM (`JF_TLS=proxy`). `jfctl synology` legt den passenden Eintrag und das Zertifikat in DSM an.

> **Erprobungsstand:** Die Abfragen sind auf DSM 7.3.2 geprüft, das Anlegen bisher nur gegen eine nachgestellte DSM. Synology dokumentiert die verwendeten Schnittstellen nicht. Nach einem DSM-Update können sie sich ändern. `jfctl` bricht dann ab und nennt die Schritte für die DSM-Oberfläche. Bereits angelegte Einträge laufen ohne `jfctl` weiter.

Die Synology ist keine zugesicherte Plattform ([Installation](ops-install.md)). Der Befehl hilft dort, wo JF-Manager bereits mit `jfctl` auf der Synology läuft.

## Voraussetzungen

- Der DNS-Eintrag der Domain (`JF_DOMAIN`) zeigt auf euren Internetanschluss.
- Port 443 führt aus dem Internet zur Synology.
- Port 80 ebenfalls. Let's Encrypt prüft darüber die Domain, bei der Ausstellung und bei jeder Verlängerung.
- `JF_TLS=proxy`, und `JF_TRUSTED_PROXY_ADDRS` enthält `127.0.0.1`. Der Installationsassistent schlägt beides auf einer Synology vor.

Bei einer Installation mit integriertem HTTPS zuerst umstellen, in dieser Reihenfolge:

```sh
sudo jfctl config set JF_TRUSTED_PROXY_ADDRS '127.0.0.1 ::1'
sudo jfctl config set JF_TLS proxy
sudo jfctl restart
```

## Ablauf

```sh
sudo jfctl synology          # zeigt den Zustand und was fehlt, ändert nichts
sudo jfctl synology setup    # legt Fehlendes nach Rückfrage an
```

`setup` arbeitet in dieser Reihenfolge und prüft jeden Schritt in DSM nach:

1. Reverse Proxy von `https://DOMAIN` auf die Adresse aus `JF_HTTP_BIND` anlegen.
2. Ein gültiges Zertifikat für die Domain suchen, auch ein Wildcard-Zertifikat. Gibt es keines, beantragt DSM eines bei Let's Encrypt.
3. Das Zertifikat dem Eintrag zuordnen.
4. `https://DOMAIN` auf dem Gerät selbst aufrufen. Ob die Adresse aus dem Internet erreichbar ist, danach zum Beispiel über Mobilfunk prüfen.

| Option | Wirkung |
| --- | --- |
| `--email ADRESSE` | Kontakt für Let's Encrypt; sonst `JF_ACME_EMAIL` oder Rückfrage |
| `--no-certificate` | Nur den Reverse Proxy anlegen |
| `--yes` (vor dem Befehl) | Ohne Rückfrage |

Andere Einträge und das Standardzertifikat der Synology bleiben unverändert. Zeigt ein vorhandener Eintrag für die Domain auf ein anderes Ziel, ändert `jfctl` ihn nicht, sondern bricht ab. Schlägt ein Schritt fehl, bleibt das bis dahin Angelegte bestehen. Nach der Korrektur macht `setup` dort weiter.

## Verlängerung

DSM verlängert das Zertifikat selbst: Es prüft wöchentlich und erneuert ab 30 Tagen vor Ablauf. `jfctl doctor` meldet ein Problem, wenn weniger als 14 Tage übrig sind. Die häufigste Ursache ist ein geschlossener Port 80.

## Von Hand einrichten

1. **Systemsteuerung > Anmeldeportal > Erweitert > Reverse Proxy > Erstellen.** Quelle: HTTPS, Domain, Port 443. Ziel: HTTP, `localhost`, Port aus `JF_HTTP_BIND` (Standard 8080).
2. **Systemsteuerung > Sicherheit > Zertifikat > Hinzufügen.** Zertifikat von Let's Encrypt abrufen, Domain und E-Mail-Adresse angeben.
3. Im selben Fenster unter **Einstellungen** beim Dienst mit eurer Domain das neue Zertifikat wählen.
4. `sudo jfctl synology` zeigt, ob alles passt.

## Rückgängig machen

Den Eintrag „JF-Manager (jfctl)“ im Anmeldeportal und das Zertifikat „JF-Manager“ unter Sicherheit löschen. `jfctl` löscht in DSM nichts.
