# shellcheck shell=bash
# Menu on the Proxmox host for containers created by jf-lxc.sh. It only calls
# pct and vzdump; nothing is installed on the host. JF-Manager itself is
# managed by the jfctl inside the container.

# Containers of this node as "id<TAB>status<TAB>name". Recognised by the tag,
# older ones by the description that jf-lxc.sh sets.
host_containers() {
    local id status name
    while read -r id status name; do
        pct config "$id" 2>/dev/null </dev/null | grep -Eq '^tags:.*[ ;,]jf-manager([;,]|$)|^description: JF-Manager ' || continue
        printf '%s\t%s\t%s\n' "$id" "$status" "$name"
    done < <(pct list 2>/dev/null | awk 'NR > 1 {print $1, $2, $NF}')
}

_host_pause() {
    printf '\nWeiter mit Eingabetaste … '
    read -r _ || true
}

_host_run() { # command… -> its status; Proxmox expects the usual umask
    local rc=0
    printf '\n'
    (umask 022; "$@") || rc=$?
    [ "$rc" = 0 ] || err "Fehlgeschlagen (Rückgabecode $rc): $*"
    return "$rc"
}

_host_status() { pct status "$1" 2>/dev/null | awk '{print $2}'; }

_host_jfctl() { # id
    if [ "$(_host_status "$1")" != running ]; then
        confirm_yes "Der Container läuft nicht. Jetzt starten?" || return 0
        _host_run pct start "$1" || { _host_pause; return 0; }
        for _ in $(seq 1 30); do
            pct exec "$1" -- systemctl is-active -q multi-user.target 2>/dev/null && break
            sleep "${JFCTL_HOST_RETRY:-1}"
        done
    fi
    # Newer Proxmox versions pass no environment on, the menu needs TERM.
    pct exec "$1" -- env "TERM=${TERM:-linux}" LANG=C.UTF-8 \
        PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin jfctl || _host_pause
}

_host_snapshot() { # id
    local name
    name="jf-$(date +%Y%m%d-%H%M%S)"
    if _host_run pct snapshot "$1" "$name" --description "JF-Manager"; then ok "Snapshot $name angelegt"
    else log "Nicht jeder Storage kann Snapshots. Alternative: Container mit vzdump sichern."; fi
    _host_pause
}

_host_rollback() { # id name
    local -a names
    # pct marks each line with "`->"; "current" is the running state.
    mapfile -t names < <(pct listsnapshot "$1" 2>/dev/null | sed 's/^[^A-Za-z0-9]*//' | awk '$1 != "" && $1 != "current" {print $1}')
    if [ "${#names[@]}" = 0 ]; then printf '\nNoch kein Snapshot vorhanden.\n'; _host_pause; return 0; fi
    choose "Container $1 zurücksetzen auf" "" $((${#names[@]} - 1)) "${names[@]}" || return 0
    printf '\n'
    warn "Alles, was seit ${names[CHOICE]} eingetragen wurde, geht verloren."
    if confirm_phrase "Container $1 zurücksetzen?" "$2" && _host_run pct rollback "$1" "${names[CHOICE]}"; then
        # A rollback leaves the container stopped.
        [ "$(_host_status "$1")" = running ] || _host_run pct start "$1" || true
        ok "Container $1 steht wieder auf ${names[CHOICE]}"
    else
        log "Nicht zurückgesetzt."
    fi
    _host_pause
}

_host_vzdump() { # id
    local storage=""
    local -a storages
    mapfile -t storages < <(pvesm status -content backup 2>/dev/null | awk 'NR > 1 && $3 == "active" {print $1}')
    if [ "${#storages[@]}" = 0 ]; then printf '\nKein aktiver Storage erlaubt Backups.\n'; _host_pause; return 0; fi
    choose "Wohin sichern?" "" 0 "${storages[@]}" || return 0
    storage=${storages[CHOICE]}
    if _host_run vzdump "$1" --storage "$storage" --mode snapshot --compress zstd; then ok "Container $1 auf $storage gesichert"; fi
    _host_pause
}

_host_container() { # id name
    local id=$1 name=$2 pos=0 status
    while true; do
        status=$(_host_status "$id") || true
        choose "Container $id ($name, $([ "$status" = running ] && echo läuft || echo gestoppt))" "" "$pos" \
            "JF-Manager verwalten (jfctl im Container)" \
            "$([ "$status" = running ] && echo "Container neu starten" || echo "Container starten")" \
            "Container herunterfahren" \
            "Snapshot anlegen" \
            "Auf einen Snapshot zurücksetzen" \
            "Ganzen Container sichern (vzdump)" || return 0
        pos=$CHOICE
        case $pos in
            0) _host_jfctl "$id" ;;
            1)
                if [ "$status" != running ]; then _host_run pct start "$id" || _host_pause; continue; fi
                confirm_yes "Die Anwendung ist kurz nicht erreichbar. Fortfahren?" || continue
                _host_run pct reboot "$id" || _host_pause ;;
            2)
                [ "$status" = running ] || continue
                confirm_yes "Die Anwendung ist dann nicht erreichbar. Fortfahren?" || continue
                _host_run pct shutdown "$id" || _host_pause ;;
            3) _host_snapshot "$id" ;;
            4) _host_rollback "$id" "$name" ;;
            5) _host_vzdump "$id" ;;
        esac
    done
}

# Status 0 = set up a new container, 1 = finished.
host_menu() {
    local pos=0 id status name
    local -a ids names items
    while true; do
        ids=() names=() items=()
        while IFS=$'\t' read -r id status name; do
            [ -n "$id" ] || continue
            ids+=("$id") names+=("$name")
            if [ "$status" = running ]; then items+=("✓ $id  $name  läuft"); else items+=("! $id  $name  gestoppt"); fi
        done < <(host_containers)
        [ "${#ids[@]}" -gt 0 ] || return 0
        choose "JF-Manager auf Proxmox" "" "$pos" "${items[@]}" "Neuen Container anlegen" || return 1
        pos=$CHOICE
        [ "$pos" -lt "${#ids[@]}" ] || return 0
        _host_container "${ids[pos]}" "${names[pos]}"
    done
}
