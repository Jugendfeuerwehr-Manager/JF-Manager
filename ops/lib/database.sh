# shellcheck shell=bash
# Database character set: detection for jfctl doctor, a dry run and the switch to UTF8.
#
# Native installations in a Debian LXC without locale got a SQL_ASCII cluster;
# jsonb then refuses every escaped umlaut ("Straße" in a form label, issue #49).
# The switch dumps the database, loads it into a new UTF8 database (the adapter
# creates it with an explicit encoding), checks it and swaps both names. The old
# database stays as jf_manager_before_utf8 until the next switch.
#
# jfctl doctor always runs the dry run first: the same dump and load into a
# scratch database while the application keeps running. Only when it succeeds
# is the switch offered.

DB_UTF8_TARGET=jf_manager_utf8
DB_UTF8_PROBE=jf_manager_utf8_probe
DB_UTF8_PREVIOUS=jf_manager_before_utf8
# Exactly the value that failed in issue #49 (json.dumps escapes non-ASCII).
DB_UTF8_PROBE_SQL="SELECT ('{\"key\": \"strasse_hausnr\", \"label\": \"Stra\\u00dfe, Hausnr.\"}'::jsonb)->>'label'"

db_encoding() { ad_psql 'SHOW server_encoding' jf_manager 2>/dev/null || true; }

# Exact number of rows over all application tables of a database.
db_row_total() { # database
    ad_psql "SELECT coalesce(sum((xpath('/row/c/text()', query_to_xml(format('SELECT count(*) AS c FROM %I.%I', schemaname, tablename), false, true, '')))[1]::text::bigint), 0) FROM pg_tables WHERE schemaname = 'public'" "$1"
}

db_table_count() { ad_psql "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'" "$1"; }

# Dump jf_manager and load it into DATABASE as UTF8; checks encoding, tables and
# the umlaut value from issue #49. Leaves DATABASE in place (caller drops it).
_db_utf8_transfer() { # database staging-dir
    local db=$1 staging=$2 tables
    rm -rf "$staging"; mkdir -p "$staging"; chmod 700 "$staging"
    ad_psql "DROP DATABASE IF EXISTS \"$db\"" >/dev/null 2>&1
    if ! ad_db_dump "$staging/db.dump" || [ ! -s "$staging/db.dump" ]; then
        err "Datenbankdump fehlgeschlagen"; return 1
    fi
    # Bytes that are no valid UTF-8 stop pg_restore (--exit-on-error) here.
    if ! ad_db_restore_into "$db" "$staging/db.dump" >/dev/null; then
        err "Einspielen in eine UTF8-Datenbank fehlgeschlagen (ungültige Zeichen in der alten Datenbank?)"; return 1
    fi
    [ "$(ad_psql 'SHOW server_encoding' "$db")" = UTF8 ] || { err "Neue Datenbank ist nicht UTF8"; return 1; }
    tables=$(db_table_count jf_manager)
    [ "$(db_table_count "$db")" = "$tables" ] || { err "Tabellenzahl weicht ab (alt $tables, neu $(db_table_count "$db"))"; return 1; }
    [ "$(ad_psql "SELECT count(*) FROM django_migrations" "$db" 2>/dev/null || echo 0)" -gt 0 ] ||
        { err "Neue Datenbank enthält keine Migrationen"; return 1; }
    [ "$(ad_psql "$DB_UTF8_PROBE_SQL" "$db" 2>/dev/null)" = "Straße, Hausnr." ] ||
        { err "Neue Datenbank speichert Umlaute in JSON nicht"; return 1; }
    ok "UTF8-Kopie gültig ($tables Tabellen, Umlaute in JSON speicherbar)"
}

_db_utf8_space() {
    local size need free
    size=$(ad_psql "SELECT pg_database_size('jf_manager')")
    # Safety backup dump + own dump + new database, with headroom.
    need=$(( ${size:-0} * 3 + 512 * 1024 * 1024 ))
    free=$(free_bytes "$JF_DATA_DIR")
    if [ "${free:-0}" -lt "$need" ]; then
        err "Zu wenig Speicher: $(human_bytes "$free") frei, $(human_bytes "$need") nötig"; return 1
    fi
    ok "Speicher ausreichend ($(human_bytes "$free") frei)"
}

_db_utf8_backup_possible() {
    local last
    restic_env
    restic_available || { err "restic ist nicht installiert – keine Sicherung vor der Umstellung möglich"; return 1; }
    case $(backup_repo_state) in
        ok) ok "Backup-Repository lesbar" ;;
        missing)
            last=$(jq -r '.last_success.finished // empty' "$JF_STATE_DIR/last-backup.json" 2>/dev/null || true)
            [ -z "$last" ] || { err "Backup-Repository $JF_BACKUP_REPO fehlt (zuletzt gesichert $last)"; return 1; }
            ok "Backup-Repository wird bei der Umstellung angelegt" ;;
        *) err "Backup-Repository $JF_BACKUP_REPO nicht lesbar – keine Sicherung vor der Umstellung möglich"; return 1 ;;
    esac
}

# Dry run: everything the switch does except stopping, backing up and swapping.
# Changes nothing; the application keeps running.
db_utf8_dry_run() {
    local rc=0 staging="$JF_DATA_DIR/utf8-probe"
    step "Probelauf: Umstellung auf UTF8 (Anwendung läuft weiter, nichts wird verändert)"
    if [ -z "${JFCTL_ALLOW_NONROOT:-}" ] && [ "$(id -u)" -ne 0 ]; then
        err "Probelauf benötigt root-Rechte (sudo jfctl doctor)"; return 1
    fi
    acquire_lock "database utf8 dry run"
    _db_utf8_backup_possible && _db_utf8_space && _db_utf8_transfer "$DB_UTF8_PROBE" "$staging" || rc=1
    ad_psql "DROP DATABASE IF EXISTS \"$DB_UTF8_PROBE\"" >/dev/null 2>&1 || true
    rm -rf "$staging"
    release_lock
    [ "$rc" = 0 ] && ok "Probelauf erfolgreich – die Umstellung kann durchgeführt werden"
    return "$rc"
}

_db_utf8_rollback() {
    ad_psql "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='jf_manager' AND pid <> pg_backend_pid()" >/dev/null 2>&1 || true
    if [ "$(ad_psql "SELECT 1 FROM pg_database WHERE datname='$DB_UTF8_PREVIOUS'" 2>/dev/null)" = 1 ]; then
        ad_psql 'DROP DATABASE IF EXISTS jf_manager' >/dev/null 2>&1 || true
        ad_psql "ALTER DATABASE $DB_UTF8_PREVIOUS RENAME TO jf_manager" >/dev/null 2>&1 || true
    fi
}

_db_utf8_abort() { # message (services stopped, nothing swapped yet)
    ad_psql "DROP DATABASE IF EXISTS $DB_UTF8_TARGET" >/dev/null 2>&1 || true
    rm -rf "$JF_DATA_DIR/utf8-staging"
    ad_app_start; ad_entry_start
    die "$EX_ERROR" "$1 – Datenbank unverändert."
}

# Switches the database to UTF8. Returns 0 at once when it already is.
db_convert_utf8() {
    local current rows safety
    need_root
    current=$(db_encoding)
    [ -n "$current" ] || die "$EX_PRECHECK" "Datenbank-Zeichensatz nicht lesbar – nichts wurde verändert."
    if [ "$current" = UTF8 ]; then ok "Datenbank-Zeichensatz ist bereits UTF8"; return 0; fi
    acquire_lock "database utf8"

    step "Vorabprüfung"
    _db_utf8_space || die "$EX_PRECHECK" "Nichts wurde verändert."

    step "Wartungsfenster: Oberfläche und Worker anhalten, aktuellen Zustand sichern"
    ad_entry_stop; ad_workers_stop
    if ! backup_in_window pre-encoding "vor Umstellung des Zeichensatzes $current auf UTF8"; then
        ad_app_start; ad_entry_start
        die "$EX_ERROR" "Sicherung fehlgeschlagen – nichts wurde verändert."
    fi
    safety=$BACKUP_LAST_SNAPSHOT
    ad_app_stop
    ad_db_start

    step "Datenbank in neue UTF8-Datenbank übertragen"
    _db_utf8_transfer "$DB_UTF8_TARGET" "$JF_DATA_DIR/utf8-staging" || _db_utf8_abort "Übertragen fehlgeschlagen"
    # The application is stopped: every row must have arrived.
    rows=$(db_row_total jf_manager)
    [ "$(db_row_total "$DB_UTF8_TARGET")" = "$rows" ] ||
        _db_utf8_abort "Zeilenzahl weicht ab (alt $rows, neu $(db_row_total "$DB_UTF8_TARGET"))"
    ok "Alle $rows Datensätze übertragen"

    step "Umschalten"
    ad_psql "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname IN ('jf_manager','$DB_UTF8_TARGET') AND pid <> pg_backend_pid()" >/dev/null
    ad_psql "DROP DATABASE IF EXISTS $DB_UTF8_PREVIOUS" >/dev/null 2>&1
    if ! { ad_psql "ALTER DATABASE jf_manager RENAME TO $DB_UTF8_PREVIOUS" >/dev/null &&
           ad_psql "ALTER DATABASE $DB_UTF8_TARGET RENAME TO jf_manager" >/dev/null; }; then
        err "Umschalten fehlgeschlagen – stelle vorherigen Zustand her"
        _db_utf8_rollback; ad_app_start; ad_entry_start
        exit "$EX_ROLLEDBACK"
    fi
    rm -rf "$JF_DATA_DIR/utf8-staging"

    ad_app_start
    if ! ad_health_internal 90; then
        err "Backend antwortet mit der UTF8-Datenbank nicht – stelle vorherigen Zustand her"
        ad_app_stop; _db_utf8_rollback; ad_app_start; ad_entry_start
        exit "$EX_ROLLEDBACK"
    fi
    ad_entry_start
    ad_health_entry 30 || warn "Nginx antwortet nicht (jfctl logs frontend)"
    _log_file "AUDIT database encoding $current -> UTF8 rows=$rows safety=$safety"
    release_lock
    cat <<EOF

Datenbank auf UTF8 umgestellt.
  - Vorheriger Stand bleibt als Datenbank $DB_UTF8_PREVIOUS erhalten, zusätzlich Sicherung $safety.
  - Läuft die Anwendung einwandfrei, kann die alte Datenbank entfernt werden:
      runuser -u postgres -- psql -c 'DROP DATABASE $DB_UTF8_PREVIOUS'
EOF
}

# Called by jfctl doctor when the character set is wrong: dry run, then offer.
db_offer_utf8() { # encoding
    cat <<EOF

Die Datenbank verwendet den Zeichensatz $1 statt UTF8. Texte mit Umlauten in
Formularen (z. B. "Straße, Hausnr.") lassen sich dann nicht speichern.
EOF
    if ! db_utf8_dry_run; then
        err "Probelauf fehlgeschlagen – Umstellung wird nicht angeboten. Ursache oben beheben und jfctl doctor erneut ausführen."
        return 1
    fi
    cat <<EOF

Die Umstellung sichert zuerst, hält die Anwendung einige Minuten an, überträgt
alle Daten in eine neue UTF8-Datenbank und behält die alte als Rückfall.
EOF
    if ! confirm_yes "Datenbank jetzt auf UTF8 umstellen?"; then
        echo "Nicht umgestellt. Später: sudo jfctl doctor"
        return 1
    fi
    db_convert_utf8
}
