#!/usr/bin/env bats
# Interactive menu: arrow keys in a pseudo terminal, numbered fallback, and
# the explained configuration parameters.

load helpers

setup() {
    jf_minimal_install compose
    export JF_NONINTERACTIVE=0 TERM=xterm LC_ALL=C.UTF-8
    jf_stub docker 'echo "docker $*" >>"$BATS_TEST_TMPDIR/calls"'
    # 30 backups: id00 is the newest (30 December), id29 the oldest.
    jf_stub restic '[ "$1" = snapshots ] || exit 1
for i in $(seq 0 29); do
    printf "{\"short_id\":\"id%02d\",\"time\":\"2026-12-%02dT02:30:00.1Z\",\"hostname\":\"h\",\"tags\":[\"jf-manager\",\"kind=scheduled\",\"version=3.17.0\"]}\n" "$i" $((30 - i))
done | jq -s .'
}

keys() { run python3 "$BATS_TEST_DIRNAME/pty_keys.py" "${SIZE:-24x80}" "$OPS_DIR/jfctl" "$@"; }

started() { grep -q "CMD   jfctl $1" "$JFCTL_LOG_DIR/jfctl.log"; }

@test "arrow keys open an entry, q leaves the menu and restores the screen" {
    keys "Status und Prüfung" '\e[B\e[B\e[B\r' "Jetzt sichern" 'q' "4 von 8" 'q'
    [ "$status" -eq 0 ]
    # Alternate screen and cursor are switched back as often as they were changed.
    [ "$(grep -o $'\033\[?1049h' <<<"$output" | wc -l)" = "$(grep -o $'\033\[?1049l' <<<"$output" | wc -l)" ]
    [ "$(grep -o $'\033\[?25l' <<<"$output" | wc -l)" = "$(grep -o $'\033\[?25h' <<<"$output" | wc -l)" ]
}

@test "backups can be paged and the selected one is verified" {
    # 24 rows show 18 backups; page down moves by one page.
    keys "Status und Prüfung" '\e[B\e[B\e[B\r' "Jetzt sichern" '\r' "1 von 30" '\e[6~' "19 von 30" '\e[B' \
        "20 von 30" '\r' "Wiederherstellen" '\r' "Weiter mit" '\r' "20 von 30" 'q' "Jetzt sichern" 'q' "4 von 8" 'q'
    [ "$status" -eq 0 ]
    [[ $output == *"id19       11.12.2026 02:30   3.17.0     geplant"* ]]
    started "backup verify id19"
}

@test "restore from the menu still needs the instance name" {
    keys "Status und Prüfung" '\e[B\e[B\e[B\r' "Jetzt sichern" '\r' "1 von 30" '\r' "Wiederherstellen" '\e[B\r' "Weiter mit" '\x03'
    started "restore id00"
    ! started "restore id00 --confirm"
}

@test "stop asks first and does nothing without a yes" {
    keys "Status und Prüfung" '\e[B\r' "Stoppen" '\e[B\e[B\r' "Fortfahren? [j/N]" '\r' "3 von 4" 'q' "2 von 8" 'q'
    [ "$status" -eq 0 ]
    ! started stop
}

@test "small windows, unknown terminals and Ctrl-C work" {
    SIZE=8x30 TERM=nosuchterm keys "1 von 8" '\e[F' "8 von 8" '\x03'
    [ "$status" -eq 130 ]
    [[ $output == *$'\033[?1049l'* ]]
}

@test "dumb terminals and JFCTL_PLAIN get the numbered menu" {
    TERM=dumb keys "4) Sicherungen" '4\r' "2) Jetzt sichern" 'x\r' "Unbekannte Auswahl" 'q\r' "Auswahl: " 'q\r'
    [ "$status" -eq 0 ]
    [[ $output != *$'\033['* ]]
    JFCTL_PLAIN=1 keys "8) Daten" 'q\r'
    [ "$status" -eq 0 ]
    [[ $output != *$'\033['* ]]
}

@test "without an installation only install and migrate are offered" {
    rm "$JFCTL_ETC/jfctl.conf"
    keys "nicht installiert" 'q'
    [ "$status" -eq 0 ]
    [[ $output == *"1 von 2"* ]]
}

@test "configuration: explanation, examples and a new value" {
    keys "Status und Prüfung" '\e[B\e[B\e[B\e[B\e[B\r' "Adresse und HTTPS" '\e[B\r' "1 von 5" '\e[B\e[B\r' \
        "Neuer Wert" '14\r' "Weiter mit" '\r' "3 von 5" 'q' "2 von 7" 'q' "6 von 8" 'q'
    [ "$status" -eq 0 ]
    [[ $output == *"tägliche Sicherungen"* ]]
    grep -qx "JF_BACKUP_KEEP_DAILY=14" "$JFCTL_ETC/jfctl.conf"
}

@test "config list and explain show values, defaults and examples" {
    run "$OPS_DIR/jfctl" config list
    [ "$status" -eq 0 ]
    [[ $output == *"JF_DOMAIN "*"jf.example.org"* ]]
    [[ $output == *"MFA_REVERIFY_SECONDS "*"nicht gesetzt (Standard: 2592000)"* ]]
    [[ $output != *secret-value* ]]
    run "$OPS_DIR/jfctl" config explain JF_BACKUP_SCHEDULE
    [ "$status" -eq 0 ]
    [[ $output == *"Sun *-*-* 03:00:00"* ]]
    run "$OPS_DIR/jfctl" config explain DJANGO_SECRET_KEY
    [ "$status" -eq 2 ]
}

@test "every changeable setting is explained and every example is accepted" {
    . "$OPS_DIR/lib/common.sh"; . "$OPS_DIR/lib/basic.sh"; . "$OPS_DIR/lib/config-help.sh"
    local key entry example
    for key in "${JF_CONFIG_EDITABLE[@]}"; do config_help_load "$key" || { echo "missing $key"; return 1; }; done
    # Values that depend on each other: JF_TLS=proxy needs a proxy address.
    printf 'JF_TRUSTED_PROXY_ADDRS=192.168.1.10\n' >>"$JFCTL_ETC/jfctl.conf"
    for entry in "${JF_CONFIG_HELP[@]}"; do
        config_help_load "${entry%%|*}"
        [ -n "$HELP_TEXT" ] && [ -n "$HELP_EXAMPLES" ] || { echo "incomplete $entry"; return 1; }
        [ "$HELP_THEN" != fixed ] || continue
        while IFS= read -r example; do
            run "$OPS_DIR/jfctl" config set "${entry%%|*}" "$example"
            [ "$status" -eq 0 ] || { echo "${entry%%|*}=$example: $output"; return 1; }
        done <<<"${HELP_EXAMPLES// ; /$'\n'}"
    done
}

@test "changed settings are noticed until the application restarts" {
    run "$OPS_DIR/jfctl" apply --list
    [[ $output == *"Alle Änderungen sind wirksam"* ]]
    run "$OPS_DIR/jfctl" config set MFA_REVERIFY_SECONDS 604800
    [ "$status" -eq 0 ]
    [[ $output == *"Noch nicht wirksam, geändert: MFA_REVERIFY_SECONDS. Nötig: jfctl restart"* ]]
    # Edited by hand, without jfctl.
    sed -i 's|^FRONTEND_URL=.*|FRONTEND_URL=https://neu.example.org|' "$JFCTL_ETC/app.env"
    run "$OPS_DIR/jfctl" apply --list
    [[ $output == *"geändert: FRONTEND_URL, MFA_REVERIFY_SECONDS"* ]]
    # No values in the record, and changing back closes the follow-up.
    ! grep -q "secret-value\|example.org" "$JFCTL_ETC/applied.state" || return 1
    run "$OPS_DIR/jfctl" --yes apply
    [ "$status" -eq 0 ]
    started restart
    run "$OPS_DIR/jfctl" apply --list
    [[ $output == *"Alle Änderungen sind wirksam"* ]]
}

@test "new schedule and backup target name their own follow-up" {
    export JFCTL_SYSTEMD_DIR="$BATS_TEST_TMPDIR/systemd"; mkdir -p "$JFCTL_SYSTEMD_DIR"
    printf 'OnCalendar=*-*-* 02:30:00\n' >"$JFCTL_SYSTEMD_DIR/jf-manager-backup.timer"
    "$OPS_DIR/jfctl" config set JF_BACKUP_SCHEDULE '*-*-* 04:00:00'
    "$OPS_DIR/jfctl" config set JF_BACKUP_REPO "$BATS_TEST_TMPDIR/other"
    run "$OPS_DIR/jfctl" apply --list
    [[ $output == *"jfctl backup init "* ]]
    [[ $output == *"jfctl maintenance install-timers "* ]]
    [[ $output != *"jfctl restart"* ]]
}

@test "a new domain is carried over to the dependent settings" {
    run "$OPS_DIR/jfctl" --yes config set JF_DOMAIN neu.example.org
    [ "$status" -eq 0 ]
    grep -qx "ALLOWED_HOSTS=neu.example.org" "$JFCTL_ETC/app.env"
    grep -qx "FRONTEND_URL=https://neu.example.org" "$JFCTL_ETC/app.env"
    run "$OPS_DIR/jfctl" config set JF_DOMAIN anders.example.org </dev/null
    [[ $output == *"enthält noch neu.example.org"* ]]
    grep -qx "ALLOWED_HOSTS=neu.example.org" "$JFCTL_ETC/app.env"
}

@test "the menu offers to apply open changes" {
    "$OPS_DIR/jfctl" config set MFA_REVERIFY_SECONDS 604800
    keys "Geänderte Einstellungen übernehmen (restart)" '\e[F\r' "Jetzt ausführen?" 'n\r' "Weiter mit" '\r' "9 von 9" 'q'
    [ "$status" -eq 0 ]
    started apply
}

@test "status and doctor appear as a list that offers a remedy" {
    keys "1 von 8" '\r' "Probleme: " '\e[H' "── Überblick" 'q' "1 von 8" 'q'
    [ "$status" -eq 0 ]
    [[ $output == *"✓ DJANGO_SECRET_KEY gesetzt"* ]]
    [[ $output == *$'\033[1;31m   ✗ '* ]]
    [[ $output == *"Instanz: test-instanz (compose)"* ]]
    . "$OPS_DIR/lib/menu.sh"
    [ "$(_menu_remedy "Noch keine Sicherung")" = "backup create" ]
    [ "$(_menu_remedy "Backup-Repository /x fehlt (anlegen: jfctl backup init)")" = "backup init" ]
    [ -z "$(_menu_remedy "app.env fehlt")" ]
}

@test "NO_COLOR and pipes stay without colour, messages keep their symbols" {
    NO_COLOR=1 keys "1 von 8" '\e[B\r' "Neu starten" 'q' "2 von 8" 'q'
    [[ $output != *$'\033[1;36m'* ]]
    [[ $output == *$'\033[7m'* ]]
    run "$OPS_DIR/jfctl" config set JF_BACKUP_KEEP_DAILY 9
    [[ $output == *"✓ JF_BACKUP_KEEP_DAILY gespeichert"* ]]
    [[ $output != *$'\033['* ]]
}

stub_releases() {
    jf_stub curl 'while [ $# -gt 0 ]; do [ "$1" != -o ] || out=$2; shift; done
cat >"$out" <<JSON
[{"tag_name":"v1.2.0","draft":false,"prerelease":false,"published_at":"2026-12-28T10:00:00Z","body":"## Neu\n- Zweite Neuerung"},
 {"tag_name":"v1.10.0","draft":false,"prerelease":false,"published_at":"2026-12-29T10:00:00Z","body":"## Neu\n- Erste Neuerung"},
 {"tag_name":"v2.0.0-rc.1","draft":false,"prerelease":true,"published_at":"2026-12-30T10:00:00Z","body":""},
 {"tag_name":"v0.9.0","draft":false,"prerelease":false,"published_at":"2026-01-01T10:00:00Z","body":""}]
JSON'
}

@test "update lists the newer final releases, newest first" {
    stub_releases
    run "$OPS_DIR/jfctl" update --list
    [ "$status" -eq 0 ]
    [[ $output == *"1.10.0 "*"29.12.2026"*"1.2.0 "* ]]
    [[ $output != *2.0.0* && $output != *0.9.0* ]]
    jf_stub curl 'exit 6'
    run "$OPS_DIR/jfctl" update --list
    [ "$status" -eq 1 ]
}

@test "the menu shows release notes and updates to the chosen version" {
    stub_releases
    keys "1 von 8" '\e[B\e[B\e[B\e[B\r' "1 von 2" '\e[B\r' "Neuerungen lesen" '\r' "Zweite Neuerung" '\r' \
        "Neuerungen lesen" '\e[B\r' "Weiter mit" '\r' "2 von 2" 'q' "5 von 8" 'q'
    [ "$status" -eq 0 ]
    started "update --version 1.2.0"
}

@test "the assistant asks with selection lists and stops without changes" {
    rm "$JFCTL_ETC"/*
    keys "1 von 2" '\r' "Was möchtest du tun?" '\r' "Wie soll JF-Manager laufen?" '\e[H\r' "Domain der Anwendung" 'jf.example.org\r' \
        "Wer kümmert sich um HTTPS?" '\r' "Kontaktadresse" 'it@example.org\r' "Backup-Ziel" '\r' "Backup-Passwort" '\r' \
        "Benutzername des ersten" '\r' "E-Mail des ersten Administrators [it@example.org]" '\x03' "Weiter mit" '\x03'
    [ ! -e "$JFCTL_ETC/jfctl.conf" ]
    [[ $output != *"Text did not appear"* ]]
}

# A copy of jfctl with a stand-in for lib/synology.sh.
synology_jfctl() {
    cp -r "$OPS_DIR" "$BATS_TEST_TMPDIR/ops"
    cat >"$BATS_TEST_TMPDIR/ops/lib/synology.sh" <<'LIB'
syno_present() { return 0; }
syno_doctor() { warn "Kein DSM-Reverse-Proxy für jf.example.org (anlegen: jfctl synology setup)"; }
cmd_synology() { echo "SYNOLOGY $*"; }
LIB
    export JFCTL_UNDER_TEST="$BATS_TEST_TMPDIR/ops/jfctl"
}
syno_keys() { run python3 "$BATS_TEST_DIRNAME/pty_keys.py" 24x80 "$JFCTL_UNDER_TEST" "$@"; }

@test "Synology has its own entry, other systems do not" {
    keys "1 von 8" 'q'
    [[ $output != *Synology* ]]
    synology_jfctl
    sed -i "s/^JF_TLS=.*/JF_TLS=proxy/" "$JFCTL_ETC/jfctl.conf"
    grep -q '^JF_TLS=proxy' "$JFCTL_ETC/jfctl.conf" || echo "JF_TLS=proxy" >>"$JFCTL_ETC/jfctl.conf"
    syno_keys "1 von 9" '\e[F\r' "Fehlendes einrichten" '\e[B\r' "SYNOLOGY setup" '' "Weiter mit" '\r' "2 von 3" 'q' "9 von 9" 'q'
    [ "$status" -eq 0 ]
}

@test "Synology with built-in HTTPS is switched to the DSM proxy" {
    synology_jfctl
    sed -i '/^JF_TLS=/d;/^JF_TRUSTED_PROXY_ADDRS=/d' "$JFCTL_ETC/jfctl.conf"
    echo "JF_TLS=caddy" >>"$JFCTL_ETC/jfctl.conf"
    echo "JF_ACME_EMAIL=it@example.org" >>"$JFCTL_ETC/jfctl.conf"
    syno_keys "1 von 9" '\e[F\r' "umstellen" '\r' "neu starten? [j/N]" 'j\r' "Weiter mit" '\r' "Zustand anzeigen" 'q' "9 von" 'q'
    grep -qx "JF_TLS=proxy" "$JFCTL_ETC/jfctl.conf"
    grep -q "^JF_TRUSTED_PROXY_ADDRS=.*127.0.0.1 ::1" "$JFCTL_ETC/jfctl.conf"
    started apply
}
