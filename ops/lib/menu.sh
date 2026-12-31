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

_menu_exec() { # jfctl arguments -> status of the command
    local rc=0
    local -a flags=()
    [ "$JF_ASSUME_YES" != 1 ] || flags+=(--yes)
    printf '\n'
    trap : INT # Ctrl-C stops the command, not the menu
    "$BASH" "$JFCTL_SELF" "${flags[@]+"${flags[@]}"}" "$@" || rc=$?
    trap - INT
    [ "$rc" = 0 ] || printf '\n(Rückgabecode %s)\n' "$rc"
    return "$rc"
}

_menu_run() { # like _menu_exec, keeps the output on screen
    local rc=0
    _menu_exec "$@" || rc=$?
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
    while choose "Starten, stoppen, neu starten" "" "$pos" "Neu starten" "Starten" "Stoppen" "Zustand der Dienste"; do
        pos=$CHOICE
        if [ "$pos" = 3 ]; then _menu_run status || true; continue; fi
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
    local file rows version date pos=0
    local -a versions=() items=()
    printf '\nReleases werden auf GitHub abgefragt …\n'
    file=$(mktemp)
    if ! releases_fetch "$file"; then
        rm -f "$file"
        warn "GitHub ist nicht erreichbar, die Version lässt sich von Hand angeben."
        version=""
        ask version "Zielversion, z. B. 1.4.0 (leer = abbrechen)" ""
        [ -z "$version" ] || _menu_update_to "$version"
        return 0
    fi
    rows=$(releases_newer "$file")
    while IFS=$'\t' read -r version date; do
        [ -n "$version" ] || continue
        versions+=("$version")
        items+=("$(printf '%-12s %s' "$version" "$date")")
    done <<<"$rows"
    if [ "${#versions[@]}" = 0 ]; then
        rm -f "$file"
        ok "Die neueste Version ist installiert (${JF_VERSION#v})."
        _menu_pause
        return 0
    fi
    items[0]+="  neueste"
    while choose "Auf neue Version aktualisieren (installiert: ${JF_VERSION#v})" "$(printf '%-12s %s' VERSION DATUM)" "$pos" "${items[@]}"; do
        pos=$CHOICE version=${versions[CHOICE]}
        while choose "Version $version" "" 0 "Neuerungen lesen" "Auf $version aktualisieren"; do
            if [ "$CHOICE" = 0 ]; then
                printf '\n'
                release_notes "$file" "$version" | fold -s -w 80
                _menu_pause
                continue
            fi
            _menu_update_to "$version"
            break
        done
    done
    rm -f "$file"
}

_menu_update_to() { # version
    _menu_run update --version "$1" || return 0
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
    if [ -n "$(_menu_installed && pending_actions)" ]; then _menu_run apply || true; fi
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

_menu_on_synology() { declare -F syno_present >/dev/null && syno_present; }

# DSM occupies ports 80 and 443, so its reverse proxy has to handle HTTPS.
_menu_synology_switch() {
    printf '\nDSM belegt die Ports 80 und 443. HTTPS übernimmt deshalb der Reverse Proxy von DSM,\nJF-Manager ist dahinter unter %s erreichbar.\n\n' "$JF_HTTP_BIND"
    confirm_yes "Einstellungen ändern und JF-Manager neu starten?" || return 0
    if _menu_exec config set JF_TRUSTED_PROXY_ADDRS "127.0.0.1 ::1" && _menu_exec config set JF_TLS proxy; then
        _menu_exec apply || true
    fi
    _menu_pause
}

_menu_synology() {
    local pos=0
    while true; do
        if [ "$JF_TLS" != proxy ]; then
            choose "Synology" "" 0 "HTTPS auf den Reverse Proxy von DSM umstellen" || return 0
            _menu_synology_switch
            _menu_installed || return 0
            [ "$JF_TLS" = proxy ] || return 0
            continue
        fi
        choose "Synology: Reverse Proxy und Zertifikat" "" "$pos" \
            "Zustand anzeigen" "Fehlendes einrichten" "Nur Reverse Proxy einrichten, ohne Zertifikat" || return 0
        pos=$CHOICE
        case $CHOICE in
            0) _menu_run synology show || true ;;
            1) _menu_run synology setup || true ;;
            2) _menu_run synology setup --no-certificate || true ;;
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

# Status and doctor as one list; a problem with a known remedy offers it.
_menu_check() {
    local report kind text problems hints first command
    local -a items fixes
    report=$(mktemp)
    while true; do
        : >"$report"
        printf '\nStatus wird ermittelt und geprüft …\n'
        JF_ASSUME_YES=0 JFCTL_REPORT=$report "$BASH" "$JFCTL_SELF" --non-interactive doctor || true
        items=() fixes=() problems=0 hints=0 first=-1
        while IFS=$'\t' read -r kind text; do
            command=""
            case $kind in
                STEP) text="── $text" ;;
                INFO) text="  $text" ;;
                OK)
                    [ "$text" != "Keine Probleme gefunden" ] || continue
                    text="✓ $text" ;;
                WARN)
                    hints=$((hints + 1)); command=$(_menu_remedy "$text"); text="! $text" ;;
                ERROR)
                    [[ $text != *"Problem(e) gefunden" ]] || continue
                    problems=$((problems + 1)); command=$(_menu_remedy "$text"); text="✗ $text" ;;
                *) continue ;;
            esac
            if [ "$first" -lt 0 ] && [[ $kind == ERROR || $kind == WARN ]]; then first=${#items[@]}; fi
            items+=("$text") fixes+=("$command")
        done <"$report"
        [ "$first" -ge 0 ] || first=0
        text="alles in Ordnung"
        [ "$problems$hints" = 00 ] || text="Probleme: $problems, Hinweise: $hints"
        while true; do
            choose "Status und Prüfung – $text" "" "$first" "${items[@]}" "Erneut prüfen" || { rm -f "$report"; return 0; }
            first=$CHOICE
            [ "$first" != "${#items[@]}" ] || break
            case ${items[first]} in '! '*|'✗ '*) ;; *) continue ;; esac
            printf '\n'
            fold -s -w 80 <<<"${items[first]}"
            command=${fixes[first]}
            if [ -z "$command" ]; then _menu_pause; continue; fi
            printf '\n'
            confirm_yes "Vorschlag: jfctl $command. Jetzt ausführen?" || continue
            local -a arguments
            read -ra arguments <<<"$command"
            _menu_run "${arguments[@]}" || true
            break
        done
        _menu_installed || true
    done
}

_menu_remedy() { # message of doctor -> jfctl arguments, empty when unknown
    case $1 in
        "Noch nicht wirksam"*) echo "apply" ;;
        "Backup-Repository "*" fehlt "*) echo "backup init" ;;
        "Noch keine Sicherung"|"Letzte Sicherung fehlgeschlagen"*|"Letzte erfolgreiche Sicherung älter"*) echo "backup create" ;;
        "Backup-Timer nicht aktiv") echo "maintenance install-timers" ;;
        "Backend antwortet nicht"|"Nginx antwortet nicht"|"Worker laufen nicht") echo "restart" ;;
        "Kein DSM-Reverse-Proxy für "*|"DSM-Reverse-Proxy hat kein gültiges Zertifikat"*) echo "synology setup" ;;
        "DSM-Reverse-Proxy für "*" zeigt auf ein anderes Ziel"*) echo "synology show" ;;
        "Worker angehalten"*) echo "workers release" ;;
        "Datenbank-Zeichensatz "*" statt UTF8"*) echo "doctor" ;;
    esac
}

_menu_backup_age() { # last backup for the title line, read from the status file
    local status finished
    status=$(jq -r '.status // empty' "$JF_STATE_DIR/last-backup.json" 2>/dev/null) || status=""
    finished=$(jq -r '.finished // empty' "$JF_STATE_DIR/last-backup.json" 2>/dev/null) || finished=""
    case $status in
        "") echo "noch keine Sicherung" ;;
        ok) echo "letzte Sicherung ${finished:8:2}.${finished:5:2}. ${finished:11:5} UTC" ;;
        *) echo "letzte Sicherung FEHLGESCHLAGEN" ;;
    esac
}

cmd_menu() {
    local pos=0 pending
    _menu_installed || _menu_not_installed || return 0
    local -a items extra
    while true; do
        items=("Status und Prüfung"
            "Starten, stoppen, neu starten"
            "Protokolle"
            "Sicherungen"
            "Auf neue Version aktualisieren"
            "Konfiguration ansehen und ändern"
            "Zugänge"
            "Daten in andere Abteilung verschieben")
        extra=()
        if _menu_on_synology; then
            extra+=(synology) items+=("Synology: Reverse Proxy und Zertifikat")
        fi
        pending=$(pending_actions)
        # Last entry, so that the others keep their place.
        [ -z "$pending" ] || extra+=(apply) items+=("! Geänderte Einstellungen übernehmen (${pending%%$'\t'*})")
        choose "JF-Manager – Betrieb ($JF_INSTANCE, Version ${JF_VERSION:-?}, $JF_MODE)" "$(_menu_backup_age)" "$pos" "${items[@]}" || return 0
        pos=$CHOICE
        case $CHOICE in
            0) _menu_check ;;
            1) _menu_service ;;
            2) _menu_logs ;;
            3) _menu_backups ;;
            4) _menu_update ;;
            5) _menu_config ;;
            6) _menu_access ;;
            7) _menu_departments ;;
            *) case ${extra[CHOICE - 8]} in synology) _menu_synology ;; apply) _menu_run apply || true ;; esac ;;
        esac
        _menu_installed || true
    done
}
