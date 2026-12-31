# shellcheck shell=bash
# Backups with Restic (OPS-04.1). One snapshot contains:
#   <data>/backup-staging/db.dump        pg_dump custom format
#   <data>/backup-staging/manifest.json  version, mode, checksums, sizes
#   <data>/backup-staging/config/        app.env (keys!), jfctl.conf, maintenance.conf
#   <data>/backup-uploads/uploads/       private media and attachments
#                                        (<data>/uploads/ in older backups)
# The application keeps running, see _backup_hold_uploads.
# The logical format is identical for Compose and native installs.

BACKUP_FORMAT=1
BACKUP_MAX_AGE=$((26 * 3600)) # doctor warns when the daily backup is older

_backup_window_end() {
    step "Wartungsfenster beenden"
    local started=1
    ad_app_start >/dev/null 2>&1 || { started=0; warn "Backend/Worker ließen sich nicht starten (jfctl start)"; }
    ad_entry_start >/dev/null 2>&1 || { started=0; warn "Oberfläche ließ sich nicht starten (jfctl start)"; }
    [ "$started" = 0 ] || applied_record
}

# Runs on every exit path, including failures (die -> exit).
_backup_cleanup() {
    rm -rf "$JF_DATA_DIR/backup-staging" "$JF_DATA_DIR/backup-uploads"
    [ "${BACKUP_WINDOW_OPEN:-0}" = 0 ] || { BACKUP_WINDOW_OPEN=0; _backup_window_end; }
}

# Hard-links all uploads into the held copy: no extra space, and a file the
# application deletes during the backup stays available. The application never
# changes an upload in place, so linking once before and once after the
# database dump covers the files the dump refers to.
_backup_hold_uploads() { # source target
    local try
    mkdir -p "$2" || return 1
    # cp also fails when a file disappears while it reads the directory.
    for try in 1 2 3; do
        cp -alf "$1/." "$2/" 2>/dev/null && return 0
        [ "$try" = 3 ] || sleep 1
    done
    return 1
}

restic_env() {
    export RESTIC_REPOSITORY="$JF_BACKUP_REPO"
    export RESTIC_PASSWORD_FILE="$JF_BACKUP_PASSWORD_FILE"
    export RESTIC_CACHE_DIR="${RESTIC_CACHE_DIR:-/var/cache/jf-manager/restic}"
    mkdir -p "$RESTIC_CACHE_DIR" 2>/dev/null || true
    # Optional credentials for remote repositories (s3, sftp …), parsed not sourced.
    if [ -r "$JF_ETC/restic.env" ]; then
        local k
        while read -r k; do export "$k=$(kv_get "$JF_ETC/restic.env" "$k")"; register_secret "${!k}"; done < <(kv_keys "$JF_ETC/restic.env")
    fi
}

# ok | missing | password | unreachable. restic >= 0.17 exits 10 for a missing
# repository and 12 for a wrong password; older versions only exit 1, so a
# local path without a config file also counts as missing.
backup_repo_state() {
    local rc=0
    restic cat config >/dev/null 2>&1 || rc=$?
    case $rc in
        0) echo ok ;;
        10) echo missing ;;
        12) echo password ;;
        *) if [[ $JF_BACKUP_REPO == /* ]] && [ ! -f "$JF_BACKUP_REPO/config" ]; then echo missing; else echo unreachable; fi ;;
    esac
}

_backup_password_check() {
    [ -n "${RESTIC_PASSWORD:-}" ] || [ -s "$RESTIC_PASSWORD_FILE" ] ||
        die "$EX_PRECHECK" "Backup-Passwortdatei $RESTIC_PASSWORD_FILE fehlt oder ist leer."
}

_backup_repo_die() { # state
    case $1 in
        password) die "$EX_PRECHECK" "Passwort für Backup-Repository $JF_BACKUP_REPO falsch (Passwortdatei $RESTIC_PASSWORD_FILE)." ;;
        *) die "$EX_PRECHECK" "Backup-Repository $JF_BACKUP_REPO nicht erreichbar (Pfad, Netzwerk oder Zugangsdaten in $JF_ETC/restic.env prüfen)." ;;
    esac
}

backup_repo_init() {
    restic_env
    restic_available || die "$EX_PRECHECK" "restic ist nicht installiert."
    _backup_password_check
    local state; state=$(backup_repo_state)
    case $state in
        ok) ok "Backup-Repository vorhanden ($JF_BACKUP_REPO)" ;;
        missing)
            case $JF_BACKUP_REPO in /*) mkdir -p "$JF_BACKUP_REPO"; chmod 700 "$JF_BACKUP_REPO" ;; esac
            restic init >/dev/null || die "$EX_ERROR" "Backup-Repository konnte nicht angelegt werden."
            ok "Backup-Repository angelegt ($JF_BACKUP_REPO)" ;;
        *) _backup_repo_die "$state" ;;
    esac
    applied_repo
}

# Before any change: the repository is readable, or it is created when this
# installation never completed a backup. A repository that is gone after
# successful backups is not recreated silently (unmounted disk, changed path).
backup_repo_ready() {
    restic_env
    restic_available || die "$EX_PRECHECK" "restic ist nicht installiert."
    _backup_password_check
    local state last
    state=$(backup_repo_state)
    case $state in
        ok) return 0 ;;
        missing)
            last=$(jq -r '.last_success.finished // empty' "$JF_STATE_DIR/last-backup.json" 2>/dev/null || true)
            [ -z "$last" ] ||
                die "$EX_PRECHECK" "Backup-Repository $JF_BACKUP_REPO fehlt, obwohl am $last zuletzt gesichert wurde. Laufwerk oder Freigabe eingehängt? Bewusst neu anlegen: jfctl backup init"
            warn "Backup-Repository $JF_BACKUP_REPO fehlt und wird angelegt"
            backup_repo_init ;;
        *) _backup_repo_die "$state" ;;
    esac
}

_backup_status() { # status snapshot message (the kind on success)
    local prev_success='null' prev_scheduled='null' now
    now=$(_ts)
    if [ -r "$JF_STATE_DIR/last-backup.json" ]; then
        prev_success=$(jq -c '.last_success // null' "$JF_STATE_DIR/last-backup.json" 2>/dev/null || echo null)
        prev_scheduled=$(jq -c '.last_scheduled // null' "$JF_STATE_DIR/last-backup.json" 2>/dev/null || echo null)
    fi
    if [ "$1" = ok ] && [ "$3" = scheduled ]; then prev_scheduled=$(json_str "$now"); fi
    if [ "$1" = ok ]; then applied_repo; prev_success="{\"finished\": $(json_str "$now"), \"snapshot\": $(json_str "$2")}"; fi
    state_write_json last-backup.json "{\"status\": $(json_str "$1"), \"finished\": $(json_str "$now"), \"snapshot\": $(json_str "$2"), \"message\": $(json_str "$3"), \"last_success\": $prev_success, \"last_scheduled\": $prev_scheduled}"
    write_ops_status
}

# backup_create KIND REASON [--in-window]
#   KIND: scheduled | manual | pre-update | pre-restore | pre-department-move | pre-encoding
#   --in-window: services are already stopped by the caller and stay stopped.
# Without it the application stays available. Only when the uploads cannot be
# hard-linked (separate mount) it is paused, or files could be missing.
backup_create() {
    local kind=$1 reason=$2 in_window=${3:-} staging dump snap out uploads held files bytes
    local restic_args=()
    staging="$JF_DATA_DIR/backup-staging"
    uploads=$(ad_uploads_dir)
    held="$JF_DATA_DIR/backup-uploads/uploads"
    backup_repo_ready

    BACKUP_WINDOW_OPEN=0
    _backup_cleanup # leftovers of an interrupted run
    trap _backup_cleanup EXIT
    mkdir -p "$staging/config" "$JF_DATA_DIR/backup-uploads" "$uploads"
    chmod 700 "$staging" "$JF_DATA_DIR/backup-uploads"
    # Only when needed: "up" could recreate a running database container.
    ad_pg_major >/dev/null 2>&1 || ad_db_start

    if ! _backup_hold_uploads "$uploads" "$held"; then
        rm -rf "$JF_DATA_DIR/backup-uploads"; held=""
        if [ "$in_window" != --in-window ] && ad_health_internal 1; then
            warn "Uploads lassen sich nicht im laufenden Betrieb festhalten (eigenes Laufwerk?) – die Anwendung wird für die Sicherung angehalten"
            BACKUP_WINDOW_OPEN=1
            ad_app_stop
        fi
    fi

    step "Datenbank sichern"
    dump="$staging/db.dump"
    if ! ad_db_dump "$dump" || [ ! -s "$dump" ]; then
        _backup_status failed "" "Datenbankdump fehlgeschlagen"
        die "$EX_ERROR" "Datenbankdump fehlgeschlagen – keine Sicherung erstellt."
    fi
    install -m 600 "$JF_APP_ENV" "$staging/config/app.env"
    install -m 600 "$JF_CONF" "$staging/config/jfctl.conf"
    [ -f "$JF_ETC/maintenance.conf" ] && install -m 600 "$JF_ETC/maintenance.conf" "$staging/config/maintenance.conf"

    if [ -n "$held" ]; then
        if ! _backup_hold_uploads "$uploads" "$held"; then
            _backup_status failed "" "Uploads nicht lesbar"
            die "$EX_ERROR" "Uploads konnten nicht vollständig festgehalten werden – keine Sicherung erstellt."
        fi
        uploads=$held
        # Linking changes the ctime; without this restic rereads every upload.
        # Unknown to restic < 0.12 (JF_RESTIC=system).
        if [[ $(restic backup --help 2>/dev/null) == *--ignore-ctime* ]]; then restic_args+=(--ignore-ctime); fi
    fi
    files=$(find "$uploads" -type f | wc -l)
    bytes=$(du -sb "$uploads" | awk '{print $1}')
    jq -n --argjson format "$BACKUP_FORMAT" --arg instance "$JF_INSTANCE" --arg created "$(_ts)" \
        --arg version "${JF_VERSION#v}" --arg mode "$JF_MODE" --arg kind "$kind" --arg reason "$reason" \
        --argjson pg "$(ad_pg_major)" --arg data_dir "$JF_DATA_DIR" \
        --arg dump_sha "$(sha256sum "$dump" | awk '{print $1}')" --argjson dump_bytes "$(stat -c %s "$dump")" \
        --argjson files "${files:-0}" --argjson bytes "${bytes:-0}" \
        '{format: $format, product: "jf-manager", instance: $instance, created: $created,
          app_version: $version, mode: $mode, kind: $kind, reason: $reason, postgres_major: $pg,
          data_dir: $data_dir, db_dump: {file: "db.dump", sha256: $dump_sha, bytes: $dump_bytes},
          uploads: {files: $files, bytes: $bytes}}' >"$staging/manifest.json"

    step "Verschlüsselte Sicherung schreiben ($JF_BACKUP_REPO)"
    if ! out=$(restic backup --json --quiet "${restic_args[@]+"${restic_args[@]}"}" --host "$JF_INSTANCE" \
            --tag jf-manager --tag "kind=$kind" --tag "version=${JF_VERSION#v}" \
            "$staging" "$uploads" 2>&1); then
        _backup_status failed "" "restic backup fehlgeschlagen"
        die "$EX_ERROR" "Sicherung fehlgeschlagen: $(tail -n 3 <<<"$out")"
    fi
    snap=$(jq -r 'select(.message_type == "summary") | .snapshot_id' <<<"$out" | tail -1)
    if [ -z "$snap" ] || [ "$(jq -r 'select(.message_type == "summary") | .total_files_processed' <<<"$out" | tail -1)" -lt 2 ]; then
        _backup_status failed "" "Sicherung unvollständig"
        die "$EX_ERROR" "Sicherung unvollständig – kein Erfolgsstatus."
    fi
    snap=${snap:0:8}
    _backup_status ok "$snap" "$kind"
    ok "Sicherung $snap erstellt ($kind)"
    BACKUP_LAST_SNAPSHOT=$snap

    _backup_cleanup
    trap - EXIT

    if [ "$kind" = scheduled ] || [ "$kind" = manual ]; then backup_retention || warn "Aufräumen alter Sicherungen fehlgeschlagen (Sicherung $snap ist gültig)"; fi
}

# Retention: regular backups 7 daily / 4 weekly / 6 monthly (restic keeps one
# per period) plus the newest three; safety copies taken before updates and
# restores are kept for 30 days independently, so a later backup on the same
# day never removes them.
backup_retention() {
    restic forget --quiet --group-by host \
        --tag jf-manager,kind=scheduled --tag jf-manager,kind=manual \
        --keep-last 3 --keep-daily "$JF_BACKUP_KEEP_DAILY" --keep-weekly "$JF_BACKUP_KEEP_WEEKLY" \
        --keep-monthly "$JF_BACKUP_KEEP_MONTHLY" >/dev/null &&
    restic forget --quiet --group-by host \
        --tag jf-manager,kind=pre-update --tag jf-manager,kind=pre-restore --tag jf-manager,kind=pre-department-move \
        --tag jf-manager,kind=pre-encoding \
        --keep-within 30d --keep-last 2 >/dev/null &&
    restic prune --quiet >/dev/null
}

# Time of the last scheduled backup, "never" when the repository is older than
# a day without one, empty when unknown (new installation, repository unreadable).
backup_last_scheduled() {
    local last json oldest
    last=$(jq -r '.last_scheduled // empty' "$JF_STATE_DIR/last-backup.json" 2>/dev/null || true)
    [ -z "$last" ] || { echo "$last"; return 0; }
    # Status written before this field existed: ask the repository.
    restic_env
    json=$(restic snapshots --tag jf-manager --json 2>/dev/null) || return 0
    last=$(jq -r '[.[] | select((.tags // []) | index("kind=scheduled")) | .time] | max // empty' <<<"$json" 2>/dev/null || true)
    [ -z "$last" ] || { echo "$last"; return 0; }
    oldest=$(jq -r '[.[].time] | min // empty' <<<"$json" 2>/dev/null || true)
    [ -n "$oldest" ] || return 0
    if [ "$(age_seconds "$oldest")" -gt "$BACKUP_MAX_AGE" ]; then echo never; fi
}

# One line per backup, newest first: ID, time (UTC), version, kind, host (tabs).
backup_rows() {
    restic_env
    local json
    json=$(restic snapshots --tag jf-manager --json 2>/dev/null) || die "$EX_PRECHECK" "Repository $JF_BACKUP_REPO nicht lesbar."
    jq -r 'sort_by(.time) | reverse | .[] | [.short_id, (.time | sub("\\..*"; "")),
          ((.tags // []) | map(select(startswith("version="))) | first // "-" | sub("version="; "")),
          ((.tags // []) | map(select(startswith("kind="))) | first // "-" | sub("kind="; "")),
          .hostname] | @tsv' <<<"$json"
}

backup_list() {
    local rows id time version kind host
    rows=$(backup_rows) || exit $?
    printf '%-10s %-20s %-10s %-12s %s\n' ID "ZEIT (UTC)" VERSION ART HOST
    [ -n "$rows" ] || return 0
    while IFS=$'\t' read -r id time version kind host; do
        printf '%-10s %-20s %-10s %-12s %s\n' "$id" "$time" "$version" "$kind" "$host"
    done <<<"$rows"
}

# backup_fetch ID TARGET -> restores the snapshot into TARGET and sets
# FETCH_STAGING / FETCH_UPLOADS / FETCH_MANIFEST (paths inside TARGET).
backup_fetch() {
    local id=$1 target=$2
    FETCH_FROM_DIR=0
    if [[ $id == dir:* ]]; then
        # Export directory in the backup layout (jfctl migrate legacy-compose).
        local dir=${id#dir:}
        FETCH_MANIFEST="$dir/backup-staging/manifest.json"
        [ -f "$FETCH_MANIFEST" ] || { err "$dir enthält kein Exportmanifest"; return 1; }
        FETCH_STAGING="$dir/backup-staging"; FETCH_UPLOADS="$dir/uploads"; FETCH_FROM_DIR=1
        return 0
    fi
    restic_env
    rm -rf "$target"; mkdir -p "$target"; chmod 700 "$target"
    restic restore "$id" --target "$target" --tag jf-manager >/dev/null 2>&1 ||
        { err "Sicherung $id nicht lesbar (ID, Passwort oder Repository prüfen)"; return 1; }
    FETCH_MANIFEST=$(find "$target" -path '*/backup-staging/manifest.json' -print -quit)
    [ -n "$FETCH_MANIFEST" ] || { err "Sicherung $id enthält kein JF-Manager-Manifest"; return 1; }
    FETCH_STAGING=$(dirname "$FETCH_MANIFEST")
    FETCH_UPLOADS="$target$(jq -r .data_dir "$FETCH_MANIFEST")/backup-uploads/uploads"
    [ -d "$FETCH_UPLOADS" ] || FETCH_UPLOADS="$target$(jq -r .data_dir "$FETCH_MANIFEST")/uploads"
    [ -d "$FETCH_UPLOADS" ] || FETCH_UPLOADS=$(find "$target" -type d -name uploads -not -path '*/backup-staging/*' -print -quit)
}

# Checks a fetched backup: format, product, dump checksum and dump readability.
backup_check_fetched() {
    local m=$FETCH_MANIFEST dump
    [ "$(jq -r .product "$m")" = jf-manager ] || { err "Kein JF-Manager-Backup"; return 1; }
    [ "$(jq -r .format "$m")" -le "$BACKUP_FORMAT" ] || { err "Backupformat $(jq -r .format "$m") ist neuer als dieses jfctl"; return 1; }
    dump="$FETCH_STAGING/$(jq -r .db_dump.file "$m")"
    [ "$(sha256sum "$dump" | awk '{print $1}')" = "$(jq -r .db_dump.sha256 "$m")" ] || { err "Prüfsumme des Datenbankdumps stimmt nicht"; return 1; }
    pg_dump_list "$dump" >/dev/null || { err "Datenbankdump ist nicht lesbar"; return 1; }
    [ -f "$FETCH_STAGING/config/app.env" ] && kv_get "$FETCH_STAGING/config/app.env" FIELD_ENCRYPTION_KEY >/dev/null ||
        { err "Sicherung enthält keine Anwendungsschlüssel"; return 1; }
    if [ -n "$FETCH_UPLOADS" ] && [ -d "$FETCH_UPLOADS" ]; then
        local n; n=$(find "$FETCH_UPLOADS" -type f | wc -l)
        [ "$n" -ge "$(jq -r .uploads.files "$m")" ] || { err "Uploads unvollständig ($n von $(jq -r .uploads.files "$m") Dateien)"; return 1; }
    elif [ "$(jq -r .uploads.files "$m")" -gt 0 ]; then
        err "Uploads fehlen in der Sicherung"; return 1
    fi
    return 0
}

# pg_restore --list via the database container/host tools (dump readability).
pg_dump_list() {
    if [ "$JF_MODE" = compose ]; then dc exec -T db pg_restore --list <"$1"
    else pg_restore --list "$1"; fi
}

# backup_in_window KIND REASON -> separate jfctl process (own errexit, no lock:
# the caller holds it); sets BACKUP_LAST_SNAPSHOT on success.
backup_in_window() {
    BACKUP_LAST_SNAPSHOT=""
    JFCTL_INTERNAL=1 "$JFCTL_SELF" --non-interactive __backup "$1" "$2" || return 1
    [ "$(jq -r .status "$JF_STATE_DIR/last-backup.json")" = ok ] || return 1
    BACKUP_LAST_SNAPSHOT=$(jq -r .snapshot "$JF_STATE_DIR/last-backup.json")
}

cmd___backup() {
    [ -n "${JFCTL_INTERNAL:-}" ] || die "$EX_USAGE" "Interner Befehl."
    require_installed; load_adapter
    backup_create "$1" "$2" --in-window
}

cmd_backup() {
    require_installed; load_adapter
    local sub=${1:-list}; shift || true
    case $sub in
        create)
            need_root
            local kind=manual
            [ "${1:-}" = --scheduled ] && kind=scheduled
            if [ "$kind" = scheduled ]; then
                acquire_lock_waiting "backup create --scheduled" ||
                    die "$EX_LOCKED" "Geplante Sicherung ausgefallen: Ein anderer jfctl-Vorgang läuft noch immer."
            else
                acquire_lock "backup create"
            fi
            restic_refresh_if_due
            backup_create "$kind" "jfctl backup create" ;;
        list) backup_list ;;
        init)
            need_root
            acquire_lock "backup init"
            backup_repo_init ;;
        verify)
            need_root
            local id=${1:-latest} tmp
            acquire_lock "backup verify"
            step "Repository prüfen"
            restic_env
            restic check --read-data-subset=10% >/dev/null 2>&1 || die "$EX_VERIFY" "restic check meldet Fehler im Repository."
            ok "Repository konsistent (10 % der Daten gelesen)"
            step "Sicherung $id vollständig auslesen und prüfen"
            tmp="$JF_DATA_DIR/verify-staging"
            backup_fetch "$id" "$tmp" || { rm -rf "$tmp"; die "$EX_VERIFY" "Sicherung $id nicht lesbar."; }
            if backup_check_fetched; then
                ok "Sicherung $id gültig: Version $(jq -r .app_version "$FETCH_MANIFEST"), $(jq -r .created "$FETCH_MANIFEST"), $(jq -r .uploads.files "$FETCH_MANIFEST") Uploaddateien"
                rm -rf "$tmp"
            else
                rm -rf "$tmp"; die "$EX_VERIFY" "Sicherung $id ist beschädigt oder unvollständig."
            fi ;;
        *) die "$EX_USAGE" "jfctl backup create | list | init | verify [ID]" ;;
    esac
}
