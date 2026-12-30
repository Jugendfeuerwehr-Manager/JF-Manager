# shellcheck shell=bash
# Explained configuration parameters for "jfctl config list | explain" and the
# menu. ops/tests/menu.bats checks that every example passes "config set".

JF_CONFIG_GROUPS=(
    "access|Adresse und HTTPS"
    "backup|Sicherung"
    "login|Anmeldung und Sitzungen"
    "security|Browser-Schutz und Protokoll"
    "general|Allgemeines"
    "fixed|Feste Angaben (nur lesen)"
)

# KEY|group|default|then|examples (separated by " ; ")|explanation
# then: what makes a change effective: restart, timers, now or fixed.
JF_CONFIG_HELP=(
    "JF_DOMAIN|access||restart|jf.example.org|Domain, unter der die Anwendung erreichbar ist. Bei einem Wechsel auch ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS und FRONTEND_URL anpassen. Vorhandene Passkeys funktionieren danach nicht mehr."
    "JF_TLS|access|caddy|restart|caddy ; proxy|Wer HTTPS übernimmt: caddy holt und erneuert Zertifikate selbst, proxy nutzt einen vorhandenen Reverse Proxy. Vor dem Wechsel zu proxy JF_TRUSTED_PROXY_ADDRS setzen, vor dem Wechsel zu caddy JF_ACME_EMAIL."
    "JF_ACME_EMAIL|access||restart|it@example.org|Kontaktadresse für die Zertifikate von Let's Encrypt. Nur bei JF_TLS=caddy nötig."
    "JF_HTTP_BIND|access|127.0.0.1:8080|restart|127.0.0.1:8080 ; 192.168.1.20:8080 ; 0.0.0.0:8080|Adresse und Port, an denen die Anwendung auf den Reverse Proxy wartet. Nur bei JF_TLS=proxy. 0.0.0.0 öffnet den Port auf allen Netzwerkkarten."
    "JF_TRUSTED_PROXY_ADDRS|access||restart|192.168.1.10 ; 192.168.1.10 10.0.0.0/24|IP-Adressen oder Netze des Reverse Proxy, mehrere durch Leerzeichen getrennt. Nur diesen glaubt die Anwendung die Adresse der Besucher. Nur bei JF_TLS=proxy."
    "ALLOWED_HOSTS|access|aus der Domain bei der Installation|restart|jf.example.org,localhost,127.0.0.1|Namen, unter denen die Anwendung Anfragen annimmt, durch Kommas getrennt und ohne https://. localhost und 127.0.0.1 für die Selbstprüfung stehen lassen."
    "CSRF_TRUSTED_ORIGINS|access|aus der Domain bei der Installation|restart|https://jf.example.org|Vollständige Adressen, von denen Eingaben angenommen werden, durch Kommas getrennt und mit https://."
    "FRONTEND_URL|access|aus der Domain bei der Installation|restart|https://jf.example.org|Adresse der Oberfläche. Sie steht in Links von E-Mails und bestimmt, für welche Domain Passkeys gelten."
    "TRUST_PROXY_SSL_HEADER|access|true|restart|true ; false|Vertraut der Angabe des Proxys, ob der Aufruf über HTTPS kam. Nur ausschalten, wenn kein Proxy davor steht."

    "JF_BACKUP_REPO|backup|/var/backups/jf-manager/restic|now|/var/backups/jf-manager/restic ; sftp:backup@nas.example.org:/jf-manager|Ziel der Sicherungen (Restic-Repository). Ein neues Ziel danach mit jfctl backup init anlegen. Alte Sicherungen bleiben am bisherigen Ort."
    "JF_BACKUP_SCHEDULE|backup|*-*-* 02:30:00|timers|*-*-* 02:30:00 ; *-*-* 04:00:00 ; Sun *-*-* 03:00:00|Zeitplan der automatischen Sicherung in der Schreibweise von systemd: täglich 02:30, täglich 04:00, sonntags 03:00. Die Anwendung ist währenddessen kurz nicht erreichbar. jfctl doctor meldet, wenn die letzte Sicherung älter als 26 Stunden ist."
    "JF_BACKUP_KEEP_DAILY|backup|7|now|7 ; 14|So viele tägliche Sicherungen bleiben erhalten."
    "JF_BACKUP_KEEP_WEEKLY|backup|4|now|4 ; 8|So viele wöchentliche Sicherungen bleiben erhalten."
    "JF_BACKUP_KEEP_MONTHLY|backup|6|now|6 ; 12|So viele monatliche Sicherungen bleiben erhalten."

    "SESSION_IDLE_TIMEOUT_SECONDS|login|2592000|restart|2592000 ; 604800|Abmeldung normaler Konten nach dieser Zeit ohne Nutzung, in Sekunden (30 Tage ; 7 Tage). Erlaubt: 300 bis 7776000."
    "SESSION_MAX_AGE_SECONDS|login|7776000|restart|7776000 ; 2592000|Späteste Abmeldung normaler Konten nach der Anmeldung, in Sekunden (90 Tage ; 30 Tage). Erlaubt: 3600 bis 31536000."
    "PRIVILEGED_SESSION_IDLE_TIMEOUT_SECONDS|login|28800|restart|28800 ; 3600|Abmeldung von Konten mit Pflicht zur Zwei-Faktor-Anmeldung ohne Nutzung, in Sekunden (8 Stunden ; 1 Stunde). Erlaubt: 300 bis 86400."
    "PRIVILEGED_SESSION_MAX_AGE_SECONDS|login|28800|restart|28800 ; 43200|Späteste Abmeldung dieser Konten nach der Anmeldung, in Sekunden (8 Stunden ; 12 Stunden). Erlaubt: 3600 bis 604800."
    "MFA_REVERIFY_SECONDS|login|2592000|restart|2592000 ; 604800|Nach dieser Zeit wird der zweite Faktor erneut abgefragt, in Sekunden (30 Tage ; 7 Tage). Erlaubt: 86400 bis 2592000."
    "STEP_UP_MAX_AGE_SECONDS|login|300|restart|300 ; 600|So lange gilt eine Bestätigung bei heiklen Aktionen, in Sekunden (5 Minuten ; 10 Minuten). Erlaubt: 60 bis 900."
    "SSO_SESSION_MAX_AGE_SECONDS|login|2592000|restart|2592000 ; 86400|Konten mit SSO melden sich spätestens nach dieser Zeit neu beim Anmeldedienst an, in Sekunden (30 Tage ; 1 Tag). Erlaubt: 3600 bis 2592000."
    "MFA_REQUIRED_FOR_MEMBER_DATA|login|true|restart|true ; false|Verlangt die Zwei-Faktor-Anmeldung von allen, die Mitgliederdaten lesen dürfen. false lockert den Schutz der Daten von Minderjährigen."
    "OIDC_ALLOW_MFA_DELEGATION|login|false|restart|false ; true|Erlaubt, dass der SSO-Anmeldedienst den zweiten Faktor prüft statt der JF-Manager. Nur einschalten, wenn der Dienst ihn wirklich verlangt."
    "OIDC_SUPERUSER_FROM_CLAIM|login|true|restart|true ; false|Mitglieder der Admin-Gruppe im Anmeldedienst werden Superuser. Mit false kann der Dienst dieses Recht nur noch entziehen."
    "WEBAUTHN_RP_ID|login|aus FRONTEND_URL|restart|jf.example.org ; example.org|Domain, für die Passkeys gelten. example.org schließt alle Subdomains ein. Eine Änderung macht vorhandene Passkeys ungültig."
    "WEBAUTHN_ORIGINS|login|aus FRONTEND_URL|restart|https://jf.example.org ; https://jf.example.org,https://www.jf.example.org|Adressen, auf denen Passkeys verwendet werden dürfen, durch Kommas getrennt und mit https://."

    "SECURE_COOKIES|security|true|restart|true|Anmelde-Cookies nur über HTTPS. Im Betrieb immer true lassen."
    "SECURE_SSL_REDIRECT|security|wie SECURE_COOKIES|restart|true ; false|Leitet Aufrufe über HTTP auf HTTPS um."
    "SECURE_HSTS_SECONDS|security|31536000|restart|31536000 ; 3600 ; 0|Browser rufen die Adresse für diese Zeit nur noch über HTTPS auf, in Sekunden (1 Jahr ; 1 Stunde ; aus)."
    "SECURE_HSTS_INCLUDE_SUBDOMAINS|security|false|restart|false ; true|Dehnt SECURE_HSTS_SECONDS auf alle Subdomains aus. Nur einschalten, wenn dort alles über HTTPS läuft."
    "SECURE_HSTS_PRELOAD|security|false|restart|false ; true|Kennzeichen für die Aufnahme in die HTTPS-Listen der Browser. Lässt sich nur langsam zurücknehmen."
    "CSP_REPORT_ONLY|security|false|restart|false ; true|true meldet unerlaubte Inhalte nur, statt sie zu blockieren. Nur kurz zur Fehlersuche einschalten."
    "AUDIT_RETENTION_DAYS|security|180|restart|180 ; 365|So viele Tage bleibt das Protokoll der Datenexporte erhalten."

    "JF_INSTANCE|general|Name des Servers|now|jf-manager ; jf-musterstadt|Name dieser Installation. Er wird vor dem Ersetzen von Daten zur Bestätigung eingetippt und steht in den Sicherungen."
    "JF_TIMEZONE|general|Europe/Berlin|now|Europe/Berlin ; Europe/Vienna|Zeitzone, die der Assistent bei der Installation übernimmt. In der laufenden Anwendung zählt TIME_ZONE in app.env (jfctl config edit)."
    "JF_VERIFY_ATTESTATION|general|auto|now|auto ; required ; off|Prüft bei Updates, ob das Release wirklich aus dem Projekt stammt: auto prüft, wenn das Programm gh vorhanden ist, required verlangt die Prüfung, off schaltet sie ab."
    "DEFAULT_FROM_EMAIL|general|noreply@ und die Domain|restart|noreply@example.org|Ersatz-Absender für E-Mails, falls in der Oberfläche keiner eingetragen ist. Den Mailserver richtest du in der Weboberfläche ein."
    "WEB_PUSH_SUBJECT|general|aus der Admin-Adresse|restart|mailto:it@example.org|Kontaktadresse, die Push-Dienste der Browser bei Problemen verwenden, mit mailto: davor."

    "JF_MODE|fixed||fixed|compose ; native|Betriebsart: Docker Compose oder direkt auf Debian 13. Wird bei der Installation festgelegt."
    "JF_VERSION|fixed||fixed|3.17.0|Installierte Version. Ändert sich nur über jfctl update."
    "JF_DATA_DIR|fixed|/var/lib/jf-manager|fixed|/var/lib/jf-manager ; /volume1/jf-manager|Verzeichnis mit Uploads und Betriebszustand, bei Docker auch mit der Datenbank."
    "JF_BACKUP_PASSWORD_FILE|fixed|/etc/jf-manager/backup.pass|fixed|/etc/jf-manager/backup.pass|Datei mit dem Passwort der Sicherungen. Das Passwort zusätzlich außerhalb des Servers aufbewahren."
    "JF_RESTIC|fixed|bundled|fixed|bundled ; system|Woher das Sicherungsprogramm Restic kommt: von jfctl geladen und aktuell gehalten oder selbst installiert."
    "JF_COMPOSE_PROJECT|fixed|jf-manager|fixed|jf-manager|Name des Docker-Compose-Projekts."
    "JF_EDGE_SUBNET|fixed|172.30.83.0/24|fixed|172.30.83.0/24|Docker-Netz zwischen Caddy und Nginx."
)

# config_help_load KEY -> HELP_GROUP HELP_DEFAULT HELP_THEN HELP_EXAMPLES HELP_TEXT
config_help_load() {
    local entry
    for entry in "${JF_CONFIG_HELP[@]}"; do
        [ "${entry%%|*}" = "$1" ] || continue
        IFS='|' read -r _ HELP_GROUP HELP_DEFAULT HELP_THEN HELP_EXAMPLES HELP_TEXT <<<"$entry"
        return 0
    done
    return 1
}

config_help_keys() { # group -> keys, one per line
    local entry
    for entry in "${JF_CONFIG_HELP[@]}"; do
        entry=${entry%|*|*|*|*}
        [ "${entry#*|}" != "$1" ] || printf '%s\n' "${entry%%|*}"
    done
}

config_value() { # key -> current value, empty when not set
    case $1 in
        JF_*) printf '%s' "${!1:-}" ;;
        *) kv_get "$JF_APP_ENV" "$1" || true ;;
    esac
}

config_value_label() { # key -> value or default for lists
    local value
    value=$(config_value "$1")
    if [ -n "$value" ]; then printf '%s' "$value"; return 0; fi
    config_help_load "$1"
    printf 'nicht gesetzt%s' "${HELP_DEFAULT:+ (Standard: $HELP_DEFAULT)}"
}

config_list() {
    local entry key
    for entry in "${JF_CONFIG_GROUPS[@]}"; do
        paint 1 '1;36' "${entry#*|}"
        printf '\n%s\n' "$PAINTED"
        while IFS= read -r key; do
            printf '  %-40s %s\n' "$key" "$(config_value_label "$key")"
        done < <(config_help_keys "${entry%%|*}")
    done
    printf '\nErklärung und Beispiele: jfctl config explain KEY\n'
}

config_explain() { # key
    local key=$1 width=${COLUMNS:-0} example
    config_help_load "$key" || die "$EX_USAGE" "Keine Erklärung zu '$key' (Übersicht: jfctl config list)."
    [ "$width" -gt 20 ] || width=$(stty size 2>/dev/null | cut -d' ' -f2) || width=80
    [[ $width =~ ^[0-9]+$ ]] && [ "$width" -gt 20 ] && [ "$width" -lt 100 ] || width=80
    paint 1 '1;36' "$key"
    printf '\n%s\n\n' "$PAINTED"
    fold -s -w "$width" <<<"$HELP_TEXT"
    printf '\nAktuell:   %s\n' "$(config_value_label "$key")"
    [ -z "$HELP_DEFAULT" ] || printf 'Standard:  %s\n' "$HELP_DEFAULT"
    printf 'Beispiele: '
    while [ -n "$HELP_EXAMPLES" ]; do
        example=${HELP_EXAMPLES%% ; *}
        printf '%s\n' "$example"
        [ "$example" != "$HELP_EXAMPLES" ] || break
        HELP_EXAMPLES=${HELP_EXAMPLES#* ; }
        printf '           '
    done
    case $HELP_THEN in
        restart) printf 'Wirksam:   nach jfctl restart (oder jfctl apply)\n' ;;
        timers) printf 'Wirksam:   nach jfctl maintenance install-timers (oder jfctl apply)\n' ;;
        now) printf 'Wirksam:   sofort\n' ;;
        fixed) printf 'Über jfctl config nicht änderbar.\n' ;;
    esac
}
