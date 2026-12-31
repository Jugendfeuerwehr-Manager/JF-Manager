# Installation

Gilt ab OPS-02. Unterstützt werden **Docker Compose** (Compose V2) und **Debian 13 nativ** auf amd64, Letzteres auch in einem unprivilegierten **Proxmox-LXC** (Proxmox VE 9.x). Weitere Plattformen werden erst nach eigener Installations- und Restoreprüfung zugesichert.

## Voraussetzungen

- Debian 13 (für Compose auch andere Linux-Systeme mit systemd, Docker Engine und Compose V2), amd64, mindestens 2 GB RAM und 5 GB freier Speicher im Datenverzeichnis.
- Domainname mit DNS-Eintrag auf den Server (integriertes HTTPS) oder ein vorhandener Reverse Proxy.
- Bei integriertem HTTPS freie Ports 80 und 443.
- Internetzugang zu `github.com`. Restic muss **nicht** vorinstalliert sein: `jfctl` lädt das Sicherungsprogramm selbst (siehe [Restic](#restic)).

## Ablauf

Auf dem Server, im LXC oder auf dem Proxmox-Host:

```sh
bash -c "$(curl -fsSL https://raw.githubusercontent.com/Jugendfeuerwehr-Manager/JF-Manager/main/ops/install.sh)"
```

Ohne `curl`:

```sh
bash -c "$(wget -qO- https://raw.githubusercontent.com/Jugendfeuerwehr-Manager/JF-Manager/main/ops/install.sh)"
```

Das Skript [`ops/install.sh`](https://github.com/Jugendfeuerwehr-Manager/JF-Manager/blob/main/ops/install.sh)

1. fragt bei Bedarf über `sudo` nach root-Rechten,
2. installiert nach Rückfrage fehlende Werkzeuge (Debian, Ubuntu) und auf Wunsch Docker,
3. lädt das neueste Release (nie einen Branch) und prüft dessen Prüfsummen,
4. startet den Assistenten, auf einem Proxmox-Host nach Rückfrage die [Einrichtung und Verwaltung von Containern](#proxmox-lxc).

Auf einem NAS muss Docker vorher über dessen Paketverwaltung installiert sein (Synology: Container Manager). Bricht die Installation ab, setzt derselbe Befehl sie fort. Eine vorhandene Installation verändert er nicht.

Optionen folgen nach `--`: `--version X.Y.Z` wählt eine Version, `--yes` beantwortet die Rückfragen, alles Weitere geht an den Assistenten, zum Beispiel `bash -c "$(curl …)" -- --expert`. Das Skript selbst wird über HTTPS aus dem Repository geladen und hat keine eigene Prüfsumme; wer es vorher lesen oder darauf verzichten möchte, geht Schritt für Schritt vor.

### Schritt für Schritt

```sh
VERSION=1.4.0
BASE=https://github.com/Jugendfeuerwehr-Manager/JF-Manager/releases/download/v$VERSION
curl -fsSLO "$BASE/jf-manager-$VERSION.tar.gz" -O "$BASE/SHA256SUMS" -O "$BASE/release-manifest.json"
sha256sum -c SHA256SUMS
tar -xzf "jf-manager-$VERSION.tar.gz"
sudo "./jf-manager-$VERSION/ops/jfctl" install --version "$VERSION" --release-dir .
```

Nach der Installation steht `jfctl` als `/usr/local/sbin/jfctl` bereit.

### Assistent

Der Assistent fragt zuerst alle Angaben ab und ändert noch nichts:

| Angabe | Standard | Hinweis |
| --- | --- | --- |
| Aktion | `install` | `restore`: Wiederherstellung einer Sicherung auf diesem neuen Host; `import`: Export einer Altinstallation übernehmen ([ops-migration.md](ops-migration.md)) |
| Betriebsmodus | `compose`, wenn Docker vorhanden, sonst `native` | |
| Domain | – | |
| HTTPS | `caddy` | `proxy`: Adresse:Port für Nginx und IP-Adresse(n) des Proxys |
| Backup-Ziel, Backup-Passwort | `/var/backups/jf-manager/restic`, wird erzeugt | Passwort verdeckt; mindestens 12 Zeichen |
| Erstes Administrationskonto | `admin`, Passwort wird erzeugt | nur bei `install` |

Mit `--expert` zusätzlich: Version (Standard: neueste), Zeitzone (`Europe/Berlin`), Sicherungsprogramm Restic (`bundled`: jfctl hält es aktuell; `system`: selbst installiert), Instanzname, Datenverzeichnis, Backup-Zeitplan und -Aufbewahrung, Prüfung des Herkunftsnachweises; im Compose-Modus auch Subnetz und Projektname (`JF_COMPOSE_PROJECT`, Standard `jf-manager`). Für eine Migration auf demselben Host einen anderen Projektnamen als der Altstack wählen, z. B. `jf-manager-v3`; er wird für alle späteren Verwaltungsbefehle gespeichert.

Bei Hosts mit weniger nutzbarem RAM lässt sich ausschließlich die RAM-Mindestgrenze ausdrücklich übergehen:

```sh
sudo jfctl install --ignore-memory-check
```

Der Installer protokolliert eine Warnung; Speicherplatz, Ports, Konfiguration und Releaseprüfung bleiben verpflichtend. Das Flag garantiert keinen stabilen Betrieb mit wenig RAM. Bei Wiederaufnahme einer Installation das Flag erneut angeben. Für Altbestände weiterhin Aktion `import` verwenden, damit Datenbank, Uploads und Schlüssel übernommen werden.

**Vorabprüfung** vor jeder Änderung: Angaben, Betriebssystem und Architektur (nativ: Debian 13), systemd, Docker Compose V2 (Compose), freier Speicher, Arbeitsspeicher, belegte Ports, DNS (Warnung), Passwortlängen, bei `restore` Lesbarkeit des Repositorys mit dem Passwort, Release laden und Prüfsummen prüfen. Erst danach folgen Zusammenfassung und Rückfrage.

**Schritte** (`/etc/jf-manager/install.state`): Pakete und Restic, Konfiguration (Geheimnisse werden erzeugt), Release, Laufzeit (Images bzw. Python-Umgebung, Web-Push-Schlüssel), Datenbank, Migration und Rollenvorlagen (bzw. Wiederherstellung), Start, Backup-Repository, Wartungs-Timer, Administrationskonto, erste Sicherung, Abschlussprüfung. Ein abgebrochener Lauf setzt beim nächsten `jfctl install` am ersten offenen Schritt fort; erzeugte Geheimnisse bleiben erhalten.

Die fachliche Einrichtung (Organisation, Abteilungen, Rollen, E-Mail-Vorlagen, SSO) folgt in der Weboberfläche. Administratoren richten bei der ersten Anmeldung MFA ein.

## Restic

Sicherungen schreibt [Restic](https://restic.net). Mit `JF_RESTIC=bundled` (Standard) kümmert sich `jfctl` selbst darum, auch auf NAS-Systemen und VMs ohne passende Paketquelle:

- Im Schritt **Pakete** lädt `jfctl` die neueste Version von `github.com/restic/restic`, prüft sie gegen die `SHA256SUMS` derselben Version und legt sie unter `/opt/jf-manager/tools/bin/restic` ab. Entpackt und probeweise gestartet wird sie ebenfalls dort, weil `/tmp` auf NAS-Systemen oft keine Programme ausführen darf. Unterstützt sind amd64, arm64, arm und 386. Zum Entpacken genügt `bzip2`, BusyBox oder Python 3.
- `jfctl update` und `jfctl backup create` (auch die geplante Sicherung, höchstens einmal pro Woche) holen neuere Restic-Versionen nach. Scheitert der Download, läuft die Sicherung mit der vorhandenen Version weiter und `jfctl` gibt eine Warnung aus.
- Ein bereits installiertes System-Restic bleibt unangetastet. `jfctl` verwendet aber die eigene Version.
- Sicherungen bleiben kompatibel: Das Repository-Format hängt nicht davon ab, welches Restic schreibt. Bestehende Installationen stellen nach dem Update auf 3.5.1 mit der nächsten Sicherung um, also spätestens mit der nächtlichen. Sofort geht es mit `jfctl backup create`.

Wer Restic selbst pflegen will, setzt `jfctl config set JF_RESTIC system`. Dann nutzt `jfctl` das Restic im `PATH` und lädt nichts herunter. `jfctl doctor` zeigt Version und Herkunft des verwendeten Restic.

## Automatisierung mit Antwortdatei

```sh
sudo install -m 600 /dev/null /root/jf-answers.env
sudo editor /root/jf-answers.env
sudo jfctl install --answers /root/jf-answers.env --yes
```

```dotenv
JF_ACTION=install
JF_MODE=native
JF_VERSION=1.4.0
JF_DOMAIN=jf.example.org
JF_TLS=caddy
JF_ACME_EMAIL=it@example.org
JF_ADMIN_USER=admin
JF_ADMIN_EMAIL=it@example.org
JF_BACKUP_REPO=sftp:backup@nas.example.org:/srv/restic/jf
# Optional: bundled (Standard) oder system
JF_RESTIC=bundled
# Optional; ohne Angabe erzeugt
JF_BACKUP_PASSWORD='…'
EMAIL_HOST=smtp.example.org
EMAIL_HOST_USER=jf@example.org
EMAIL_HOST_PASSWORD='…'
```

Die Datei muss root gehören und darf nur für den Besitzer lesbar sein; sonst bricht `jfctl` ab. Geheimnisse gelangen nie in Prozessargumente. Unbekannte Schlüssel sind ein Fehler.

## Proxmox-LXC

Auf dem Proxmox-Host (nicht im Container) genügt der [Installationsbefehl](#ablauf). Ohne ihn, mit geladenem und entpacktem Release:

```sh
sudo ./jf-manager-$VERSION/ops/proxmox/jf-lxc.sh --release-dir .
```

Das Skript fragt CT-ID, Hostname, IP (DHCP oder feste Adresse mit Gateway) und anschließend die Angaben des Assistenten ab. Storage und Netzwerkbrücke bietet es als Liste an, wenn der Host mehrere hat; gibt es nur einen, nimmt es diesen. Für die Ressourcen gelten Standardwerte: 2 CPU-Kerne, 2048 MiB RAM, 512 MiB Swap und 16 GB Platte. Mit `--expert` fragt es zusätzlich Template-Storage, CPU, RAM, Swap, Plattengröße, VLAN und DNS ab. Mit Antwortdatei gelten ohne eigene Angabe `local-lvm`, `local` und `vmbr0`. Danach prüft es Proxmox-Version, freie CT-ID, Storage und Template, legt einen **unprivilegierten** Debian-13-Container an (`nesting=1` für systemd) und führt darin `jfctl install --mode native` mit einer geschützten Antwortdatei aus. Auf dem Host werden keine Anwendungsdienste installiert. Betrieb danach im Container: `pct enter <CT-ID>` und `jfctl …`.

### Vorhandene Container verwalten

Gibt es auf dem Host schon einen Container für JF-Manager, öffnet derselbe Installationsbefehl ein Menü. Es erkennt Container am Proxmox-Tag `jf-manager`, ältere an der Beschreibung „JF-Manager …“. Fehlt beides, das Tag in Proxmox ergänzen. Angezeigt werden nur Container dieses Hosts, nicht die anderer Clusterknoten.

| Eintrag | Wirkung |
| --- | --- |
| JF-Manager verwalten | Öffnet das Menü von `jfctl` im Container |
| Starten, neu starten, herunterfahren | `pct start`, `pct reboot`, `pct shutdown` |
| Snapshot anlegen | `pct snapshot`, zum Beispiel vor einem Update. Der Storage muss Snapshots können (LVM-thin, ZFS, Ceph) |
| Auf einen Snapshot zurücksetzen | `pct rollback`. Alle Eingaben seit dem Snapshot gehen verloren, deshalb muss der Containername eingegeben werden |
| Ganzen Container sichern | `vzdump` auf einen Storage, der Backups erlaubt |

Snapshots und `vzdump` ersetzen die verschlüsselten Sicherungen von `jfctl` nicht. Sie enthalten auch die Geheimnisse der Installation im Klartext.
