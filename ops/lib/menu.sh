# shellcheck shell=bash
# Interactive menu (jfctl without arguments). Every entry starts the scripted
# command as its own process, so the menu adds no separate logic and errexit
# and ERR traps (rollback in jfctl update) work as on the command line.

_menu_pause() {
    # Keys pressed while the command ran must not select anything.
    if [ -t 0 ]; then while IFS= read -rsn1 -t 0.01 _; do :; done; fi
    printf '\nWeiter mit Eingabetaste … '
    read -r _ || true
}

_menu_run() { # jfctl arguments -> status of the command
    local rc=0
    local -a flags=()
    [ "$JF_ASSUME_YES" != 1 ] || flags+=(--yes)
    printf '\n'
    trap : INT # Ctrl-C stops the command, not the menu
    "$BASH" "$JFCTL_SELF" "${flags[@]+"${flags[@]}"}" "$@" || rc=$?
    trap - INT
    [ "$rc" = 0 ] || printf '\n(Rückgabecode %s)\n' "$rc"
    _menu_pause
    return "$rc"
}

# Continue with the jfctl of the installed release (after install and update).
_menu_restart() {
    local next="$JF_OPT/current/ops/jfctl"
    [ -r "$next" ] || return 0
    exec "$BASH" "$next"
}

_menu_service() {
    local pos=0 action
    while choose "Starten, stoppen, neu starten" "" "$pos" "Neu starten" "Starten" "Stoppen"; do
        pos=$CHOICE
        case $CHOICE in 0) action=restart ;; 1) action=start ;; *) action=stop ;; esac
        if [ "$action" != start ]; then
            confirm_yes "Die Anwendung ist dann nicht erreichbar. Fortfahren?" || continue
        fi
        _menu_run "$action" || true
    done
}

_menu_logs() {
    local pos=0
    local -a services=(backend worker push-worker frontend)
    [ "$JF_MODE" != native ] || services=(web worker push nginx)
    services+=(jfctl)
    while choose "Protokolle" "" "$pos" "Alle Dienste" "${services[@]}"; do
        pos=$CHOICE
        if [ "$pos" = 0 ]; then _menu_run logs || true; continue; fi
        _menu_run logs "${services[pos - 1]}" || true
    done
}

_menu_backup_kind() {
    case $1 in
        manual) echo "manuell" ;;
        scheduled) echo "geplant" ;;
        pre-update) echo "vor Update" ;;
        pre-restore) echo "vor Wiederherstellung" ;;
        pre-encoding) echo "vor Zeichensatzwechsel" ;;
        pre-department-move) echo "vor Abteilungsumzug" ;;
        *) echo "$1" ;;
    esac
}

_menu_backup_list() {
    local rows header id time version kind host pos=0
    local -a ids items
    printf -v header '%-10s %-18s %-10s %s' ID "ZEIT (UTC)" VERSION ART
    while true; do
        printf '\nSicherungen werden gelesen …\n'
        rows=$(backup_rows) || { _menu_pause; return 0; }
        ids=() items=()
        while IFS=$'\t' read -r id time version kind host; do
            [ -n "$id" ] || continue
            ids+=("$id")
            items+=("$(printf '%-10s %-18s %-10s %s' "$id" "${time:8:2}.${time:5:2}.${time:0:4} ${time:11:5}" "$version" "$(_menu_backup_kind "$kind")")")
        done <<<"$rows"
        if [ "${#ids[@]}" = 0 ]; then echo "Noch keine Sicherung vorhanden."; _menu_pause; return 0; fi
        choose "Sicherungen" "$header" "$pos" "${items[@]}" || return 0
        pos=$CHOICE
        id=${ids[pos]}
        choose "Sicherung ${items[pos]}" "" 0 "Prüfen" "Wiederherstellen" || continue
        case $CHOICE in
            0) _menu_run backup verify "$id" || true ;;
            1) _menu_run restore "$id" || true ;;
        esac
    done
}

_menu_backups() {
    local pos=0
    while choose "Sicherungen" "" "$pos" "Sicherungen anzeigen, prüfen, wiederherstellen" "Jetzt sichern" "Neueste Sicherung prüfen"; do
        pos=$CHOICE
        case $CHOICE in
            0) _menu_backup_list ;;
            1) _menu_run backup create || true ;;
            2) _menu_run backup verify latest || true ;;
        esac
    done
}

_menu_update() {
    local version=""
    ask version "Zielversion, z. B. 1.4.0 (leer = abbrechen)" ""
    [ -n "$version" ] || return 0
    _menu_run update --version "$version" || return 0
    _menu_restart
}

_menu_config_key() { # key
    local key=$1 value=""
    config_explain "$key"
    printf '\n'
    if [ "$HELP_THEN" = fixed ]; then _menu_pause; return 0; fi
    ask value "Neuer Wert (leer = nichts ändern)" ""
    [ -n "$value" ] || return 0
    _menu_run config set "$key" "$value" || return 0
    case $HELP_THEN in
        restart) confirm_yes "Anwendung jetzt neu starten, damit die Änderung wirkt?" && { _menu_run restart || true; } ;;
        timers) confirm_yes "Zeitplan jetzt übernehmen? Ist die neue Uhrzeit heute schon vorbei, startet sofort eine Sicherung." && { _menu_run maintenance install-timers || true; } ;;
    esac
    return 0
}

_menu_config_group() { # group title
    local pos=0 key
    local -a keys items
    mapfile -t keys < <(config_help_keys "$1")
    while true; do
        items=()
        for key in "${keys[@]}"; do items+=("$(printf '%-40s %s' "$key" "$(config_value_label "$key")")"); done
        choose "$2" "$(printf '%-40s %s' PARAMETER WERT)" "$pos" "${items[@]}" || return 0
        pos=$CHOICE
        _menu_config_key "${keys[pos]}"
        _menu_installed || return 0
    done
}

_menu_config() {
    local pos=0 entry
    local -a titles=()
    for entry in "${JF_CONFIG_GROUPS[@]}"; do titles+=("${entry#*|}"); done
    while choose "Konfiguration" "" "$pos" "${titles[@]}" "Alles auf einmal anzeigen"; do
        pos=$CHOICE
        if [ "$pos" = "${#titles[@]}" ]; then _menu_run config show || true; continue; fi
        _menu_config_group "${JF_CONFIG_GROUPS[pos]%%|*}" "${titles[pos]}"
    done
}

_menu_access() {
    local pos=0
    while choose "Zugänge" "" "$pos" "Administratorzugang wiederherstellen" "Zwei-Faktor-Anmeldung zurücksetzen"; do
        pos=$CHOICE
        case $CHOICE in
            0) _menu_run admin recover || true ;;
            1) _menu_run admin reset-mfa || true ;;
        esac
    done
}

_menu_departments() {
    local from="" to="" areas="" target_name="" execute=""
    _menu_run departments list || return 0
    ask from "Quellkürzel (global = ohne Abteilung)" "global"
    ask to "Zielkürzel (oder global)" "jugendfeuerwehr"
    ask target_name "Name für neues Ziel (leer bei bestehendem Ziel)" ""
    printf 'Bereiche: members,groups,lists,events,services,training,templates,email,inventory,orders\n'
    ask areas "Zu verschiebende Bereiche als Kommaliste" "members,groups,lists,events,services,training,templates,email"
    local -a move=(departments move --from "$from" --to "$to" --areas "$areas" --create-target "$target_name")
    _menu_run "${move[@]}" || return 0
    ask execute "Ausführen? Zur Bestätigung Instanznamen eingeben (leer = abbrechen)" ""
    [ "$execute" = "$JF_INSTANCE" ] || return 0
    _menu_run "${move[@]}" --apply --confirm "$execute" || true
}

_menu_not_installed() {
    local pos=0 from
    while choose "JF-Manager – Betrieb (nicht installiert)" "" "$pos" \
        "Installieren oder aus Sicherung wiederherstellen" "Alte Compose-Installation übernehmen"; do
        pos=$CHOICE
        if [ "$pos" = 0 ]; then
            _menu_run install || true
        else
            from=""
            ask from "Verzeichnis der alten Installation (mit docker-compose.yml)" "/opt/jf-manager-alt"
            _menu_run migrate legacy-compose --from "$from" || true
        fi
        _menu_installed && return 0
    done
    return 1
}

_menu_installed() { conf_load 2>/dev/null && [ -n "${JF_MODE:-}" ]; }

cmd_menu() {
    local pos=0
    _menu_installed || _menu_not_installed || return 0
    while choose "JF-Manager – Betrieb ($JF_INSTANCE, Version ${JF_VERSION:-?}, $JF_MODE)" "" "$pos" \
        "Status anzeigen" \
        "Installation prüfen (doctor)" \
        "Starten, stoppen, neu starten" \
        "Protokolle" \
        "Sicherungen" \
        "Auf neue Version aktualisieren" \
        "Konfiguration ansehen und ändern" \
        "Zugänge" \
        "Daten in andere Abteilung verschieben"; do
        pos=$CHOICE
        case $CHOICE in
            0) _menu_run status || true ;;
            1) _menu_run doctor || true ;;
            2) _menu_service ;;
            3) _menu_logs ;;
            4) _menu_backups ;;
            5) _menu_update ;;
            6) _menu_config ;;
            7) _menu_access ;;
            8) _menu_departments ;;
        esac
        _menu_installed || true
    done
}
