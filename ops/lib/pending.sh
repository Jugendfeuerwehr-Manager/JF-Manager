# shellcheck shell=bash
# Notices configuration changes that still need a follow-up command.
#
# applied.state holds a SHA-256 per setting as of the last start of the
# application (never the values). A difference means "restart needed", no
# matter whether the change came from jfctl, an editor or a deployment tool.

_applied_file() { printf '%s' "$JF_ETC/applied.state"; }
_hash() { local sum; sum=$(printf '%s' "$1" | sha256sum); printf '%s' "${sum%% *}"; }

# Settings that only take effect with a restart -> KEY=HASH lines
_config_fingerprint() {
    local entry key
    for entry in "${JF_CONFIG_HELP[@]}"; do
        key=${entry%%|*}
        [[ $key == JF_* && $entry == *"|restart|"* ]] && printf '%s=%s\n' "$key" "$(_hash "${!key:-}")"
    done
    while read -r key; do
        printf '%s=%s\n' "$key" "$(_hash "$(kv_get "$JF_APP_ENV" "$key")")"
    done < <(kv_keys "$JF_APP_ENV")
}

_applied_write() { # keep-repo|new-repo
    local file tmp repo
    file=$(_applied_file)
    repo=$(kv_get "$file" _REPO 2>/dev/null) || repo=$(_hash "$JF_BACKUP_REPO")
    [ "$1" = keep-repo ] || repo=$(_hash "$JF_BACKUP_REPO")
    tmp=$(mktemp "$file.XXXXXX") || return 0
    { _config_fingerprint; printf '_REPO=%s\n' "$repo"; } >"$tmp"
    mv -f "$tmp" "$file"
}

# After the application started with the current settings.
applied_record() { [ ! -r "$JF_APP_ENV" ] || _applied_write keep-repo || true; }

# Before jfctl changes a setting: installations from older versions have no
# record yet, the settings in place count as applied.
applied_baseline() { [ -f "$(_applied_file)" ] || applied_record; }

# After the backup repository was created or written to.
applied_repo() {
    [ -f "$(_applied_file)" ] || return 0
    kv_set "$(_applied_file)" _REPO "$(_hash "$JF_BACKUP_REPO")"
}

_pending_restart_keys() {
    local file line key
    file=$(_applied_file)
    [ -r "$file" ] && [ -r "$JF_APP_ENV" ] || return 0
    {
        while IFS= read -r line; do
            grep -qxF -- "$line" "$file" && continue
            key=${line%%=*}
            # A JF_ setting unknown to the record came with a newer jfctl.
            [[ $key == JF_* ]] && ! grep -q "^$key=" "$file" && continue
            printf '%s\n' "$key"
        done < <(_config_fingerprint)
        while read -r key; do # removed from app.env
            [[ $key == JF_* || $key == _REPO ]] || kv_get "$JF_APP_ENV" "$key" >/dev/null || printf '%s\n' "$key"
        done < <(kv_keys "$file")
    } | sort -u
}

# Follow-up commands -> "jfctl arguments<TAB>reason" lines, empty when nothing is open
pending_actions() {
    local keys repo timer
    repo=$(kv_get "$(_applied_file)" _REPO 2>/dev/null || true)
    if [ -n "$repo" ] && [ "$repo" != "$(_hash "$JF_BACKUP_REPO")" ]; then
        printf 'backup init\tneues Sicherungsziel (JF_BACKUP_REPO)\n'
    fi
    timer="$SYSTEMD_DIR/jf-manager-backup.timer"
    if [ -r "$timer" ] && ! grep -qxF "OnCalendar=$JF_BACKUP_SCHEDULE" "$timer"; then
        printf 'maintenance install-timers\tneuer Zeitplan (JF_BACKUP_SCHEDULE)\n'
    fi
    keys=$(_pending_restart_keys | paste -sd' ')
    [ -z "$keys" ] || printf 'restart\tgeändert: %s\n' "${keys// /, }"
}

pending_warn() { # one warning per open follow-up
    local command reason
    while IFS=$'\t' read -r command reason; do
        [ -z "$command" ] || warn "Noch nicht wirksam, $reason. Nötig: jfctl $command (alles auf einmal: jfctl apply)"
    done < <(pending_actions)
}

cmd_apply() {
    need_root; require_installed
    local list_only=0 command reason
    case ${1:-} in
        "") ;;
        --list) list_only=1 ;;
        *) die "$EX_USAGE" "jfctl apply [--list]" ;;
    esac
    local -a commands=() arguments
    while IFS=$'\t' read -r command reason; do
        [ -n "$command" ] || continue
        commands+=("$command")
        printf '  jfctl %-28s %s\n' "$command" "$reason"
    done < <(pending_actions)
    if [ "${#commands[@]}" = 0 ]; then ok "Alle Änderungen sind wirksam."; return 0; fi
    [ "$list_only" = 0 ] || return 0
    confirm_yes "Jetzt ausführen? Die Anwendung kann dabei kurz nicht erreichbar sein." ||
        die "$EX_ABORTED" "Nichts ausgeführt."
    for command in "${commands[@]}"; do
        read -ra arguments <<<"$command"
        "$BASH" "$JFCTL_SELF" "${arguments[@]}" || die "$EX_ERROR" "jfctl $command ist fehlgeschlagen."
    done
    ok "Änderungen übernommen."
}
