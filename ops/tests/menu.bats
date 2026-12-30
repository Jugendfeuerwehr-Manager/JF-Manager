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
    keys "Status anzeigen" '\e[B\e[B\e[B\e[B\r' "Jetzt sichern" 'q' "5 von 9" 'q'
    [ "$status" -eq 0 ]
    # Alternate screen and cursor are switched back as often as they were changed.
    [ "$(grep -o $'\033\[?1049h' <<<"$output" | wc -l)" = "$(grep -o $'\033\[?1049l' <<<"$output" | wc -l)" ]
    [ "$(grep -o $'\033\[?25l' <<<"$output" | wc -l)" = "$(grep -o $'\033\[?25h' <<<"$output" | wc -l)" ]
}

@test "backups can be paged and the selected one is verified" {
    # 24 rows show 18 backups; page down moves by one page.
    keys "Status anzeigen" '\e[B\e[B\e[B\e[B\r' "Jetzt sichern" '\r' "1 von 30" '\e[6~' "19 von 30" '\e[B' \
        "20 von 30" '\r' "Wiederherstellen" '\r' "Weiter mit" '\r' "20 von 30" 'q' "Jetzt sichern" 'q' "5 von 9" 'q'
    [ "$status" -eq 0 ]
    [[ $output == *"id19       11.12.2026 02:30   3.17.0     geplant"* ]]
    started "backup verify id19"
}

@test "restore from the menu still needs the instance name" {
    keys "Status anzeigen" '\e[B\e[B\e[B\e[B\r' "Jetzt sichern" '\r' "1 von 30" '\r' "Wiederherstellen" '\e[B\r' "Weiter mit" '\x03'
    started "restore id00"
    ! started "restore id00 --confirm"
}

@test "stop asks first and does nothing without a yes" {
    keys "Status anzeigen" '\e[B\e[B\r' "Stoppen" '\e[F\r' "Fortfahren? [j/N]" '\r' "3 von 3" 'q' "3 von 9" 'q'
    [ "$status" -eq 0 ]
    ! started stop
}

@test "small windows, unknown terminals and Ctrl-C work" {
    SIZE=8x30 TERM=nosuchterm keys "1 von 9" '\e[F' "9 von 9" '\x03'
    [ "$status" -eq 130 ]
    [[ $output == *$'\033[?1049l'* ]]
}

@test "dumb terminals and JFCTL_PLAIN get the numbered menu" {
    TERM=dumb keys "5) Sicherungen" '5\r' "2) Jetzt sichern" 'x\r' "Unbekannte Auswahl" 'q\r' "Auswahl: " 'q\r'
    [ "$status" -eq 0 ]
    [[ $output != *$'\033['* ]]
    JFCTL_PLAIN=1 keys "9) Daten" 'q\r'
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
    keys "Status anzeigen" '\e[B\e[B\e[B\e[B\e[B\e[B\r' "Adresse und HTTPS" '\e[B\r' "1 von 5" '\e[B\e[B\r' \
        "Neuer Wert" '14\r' "Weiter mit" '\r' "3 von 5" 'q' "2 von 7" 'q' "7 von 9" 'q'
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
