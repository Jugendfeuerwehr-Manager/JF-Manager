#!/usr/bin/env bats
# Database character set (issue #49): new databases are UTF8, jfctl doctor finds
# a SQL_ASCII database and switches it over with a safety backup and rollback.

bats_require_minimum_version 1.5.0
load helpers

setup() {
    jf_minimal_install compose
    mkdir -p "$JFCTL_OPT/current/ops/compose"
    : >"$BATS_TEST_TMPDIR/calls"
    # docker: a SQL_ASCII database until the UTF8 copy is renamed to jf_manager.
    jf_stub docker '
echo "docker $*" >>"$BATS_TEST_TMPDIR/calls"
case "$*" in
  *"pg_dump"*) echo dumpdata ;;
  *"pg_restore"*"jf_manager_utf8_probe"*) cat >/dev/null; [ -n "${PROBE_FAILS:-}" ] && exit 1 ;;
  *"pg_restore"*) cat >/dev/null; [ -n "${RESTORE_FAILS:-}" ] && exit 1 ;;
  *"SHOW server_version_num"*) echo 170004 ;;
  *"-d jf_manager_utf8"*"SHOW server_encoding"*) echo UTF8 ;;
  *"-d jf_manager -tAc SHOW server_encoding"*)
    if [ -f "$BATS_TEST_TMPDIR/switched" ]; then echo UTF8; else echo "${DB_ENCODING:-SQL_ASCII}"; fi ;;
  *"ALTER DATABASE jf_manager_utf8 RENAME TO jf_manager"*) touch "$BATS_TEST_TMPDIR/switched" ;;
  *"-d jf_manager_utf8 "*"query_to_xml"*) echo "${NEW_ROWS:-1234}" ;;
  *"query_to_xml"*) echo 1234 ;;
  *"FROM pg_tables"*) echo 80 ;;
  *"::jsonb"*) echo "Straße, Hausnr." ;;
  *"pg_database_size"*) echo 1000 ;;
  *"django_migrations"*) echo 42 ;;
  *"ps --format"*) echo running ;;
esac
exit 0'
    jf_stub restic '
echo "restic $*" >>"$BATS_TEST_TMPDIR/calls"
case "$1" in
  backup) printf "%s\n" "{\"message_type\":\"summary\",\"snapshot_id\":\"abcdef1234567890\",\"total_files_processed\":4}" ;;
esac
exit 0'
}

@test "doctor finds a SQL_ASCII database, runs the dry run and changes nothing without confirmation" {
    run "$OPS_DIR/jfctl" doctor
    [ "$status" -ne 0 ]
    [[ $output == *"Datenbank-Zeichensatz SQL_ASCII statt UTF8"* ]]
    [[ $output == *"Probelauf erfolgreich"* ]]
    [[ $output == *"Nicht umgestellt"* ]]
    # The dry run loads a scratch copy as UTF8 and removes it again ...
    grep -q "CREATE DATABASE \"jf_manager_utf8_probe\" OWNER jf_manager TEMPLATE template0 ENCODING 'UTF8'" "$BATS_TEST_TMPDIR/calls"
    grep -q "DROP DATABASE IF EXISTS \"jf_manager_utf8_probe\"" "$BATS_TEST_TMPDIR/calls"
    # ... without stopping anything, backing up or touching jf_manager.
    run ! grep -q "RENAME\|restic backup\| stop " "$BATS_TEST_TMPDIR/calls"
}

@test "a failed dry run offers no switch and stops nothing" {
    export PROBE_FAILS=1
    run "$OPS_DIR/jfctl" --yes doctor
    [ "$status" -ne 0 ]
    [[ $output == *"Probelauf fehlgeschlagen"* ]]
    [[ $output != *"jetzt auf UTF8 umstellen"* ]]
    grep -q "DROP DATABASE IF EXISTS \"jf_manager_utf8_probe\"" "$BATS_TEST_TMPDIR/calls"
    run ! grep -q "RENAME\|restic backup\| stop " "$BATS_TEST_TMPDIR/calls"
}

@test "doctor accepts a UTF8 database without offering a switch" {
    export DB_ENCODING=UTF8
    run "$OPS_DIR/jfctl" doctor
    [[ $output == *"Datenbank-Zeichensatz UTF8"* ]]
    [[ $output != *"auf UTF8 umstellen"* ]]
    run ! grep -q "pg_dump\|RENAME" "$BATS_TEST_TMPDIR/calls"
}

@test "doctor switches a SQL_ASCII database to UTF8 after a safety backup" {
    run "$OPS_DIR/jfctl" --yes doctor
    [[ $output == *"Datenbank auf UTF8 umgestellt"* ]]
    [[ $output == *"Probelauf erfolgreich"* ]]
    [[ $output == *"Alle 1234 Datensätze übertragen"* ]]
    [[ $output == *"jf_manager_before_utf8"* ]]
    [ -f "$BATS_TEST_TMPDIR/switched" ]
    grep -q "restic backup .*--tag kind=pre-encoding" "$BATS_TEST_TMPDIR/calls"
    grep -q "CREATE DATABASE \"jf_manager_utf8\" OWNER jf_manager TEMPLATE template0 ENCODING 'UTF8'" "$BATS_TEST_TMPDIR/calls"
    # Order: dry run, safety backup, new database, then the swap of both names.
    probe=$(grep -n "CREATE DATABASE \"jf_manager_utf8_probe\"" "$BATS_TEST_TMPDIR/calls" | cut -d: -f1)
    backup=$(grep -n "restic backup" "$BATS_TEST_TMPDIR/calls" | head -1 | cut -d: -f1)
    create=$(grep -n "CREATE DATABASE \"jf_manager_utf8\"" "$BATS_TEST_TMPDIR/calls" | cut -d: -f1)
    old=$(grep -n "ALTER DATABASE jf_manager RENAME TO jf_manager_before_utf8" "$BATS_TEST_TMPDIR/calls" | cut -d: -f1)
    new=$(grep -n "ALTER DATABASE jf_manager_utf8 RENAME TO jf_manager" "$BATS_TEST_TMPDIR/calls" | cut -d: -f1)
    [ "$probe" -lt "$backup" ]
    [ "$backup" -lt "$create" ]
    [ "$create" -lt "$old" ]
    [ "$old" -lt "$new" ]
    grep -q "AUDIT database encoding SQL_ASCII -> UTF8" "$JFCTL_LOG_DIR/jfctl.log"
}

@test "a failed transfer keeps the old database and restarts the application" {
    export RESTORE_FAILS=1
    run "$OPS_DIR/jfctl" --yes doctor
    [ "$status" -eq 1 ]
    [[ $output == *"Datenbank unverändert"* ]]
    [ ! -f "$BATS_TEST_TMPDIR/switched" ]
    run ! grep -q "RENAME" "$BATS_TEST_TMPDIR/calls"
    grep -q "DROP DATABASE IF EXISTS jf_manager_utf8" "$BATS_TEST_TMPDIR/calls"
    tail -n 5 "$BATS_TEST_TMPDIR/calls" | grep -q "up -d --no-deps backend"
}

@test "lost rows abort the switch before the swap" {
    export NEW_ROWS=1200
    run "$OPS_DIR/jfctl" --yes doctor
    [ "$status" -eq 1 ]
    [[ $output == *"Zeilenzahl weicht ab (alt 1234, neu 1200)"* ]]
    [ ! -f "$BATS_TEST_TMPDIR/switched" ]
    run ! grep -q "RENAME" "$BATS_TEST_TMPDIR/calls"
}

@test "native installs create databases as UTF8 independent of the cluster locale" {
    jf_minimal_install native
    jf_source_libs
    . "$OPS_DIR/lib/adapter-native.sh"
    jf_stub systemctl 'exit 0'
    jf_stub runuser '
echo "runuser $*" >>"$BATS_TEST_TMPDIR/calls"
case "$*" in
  *pg_roles*) echo 1 ;;
  *pg_restore*|*" -c "*|*" -tAc "*|*" -tA "*) ;;
  *) cat >/dev/null ;;
esac
exit 0'
    ad_db_init
    ad_db_restore_into jf_manager_restore /dev/null
    grep -q "CREATE DATABASE jf_manager OWNER jf_manager TEMPLATE template0 ENCODING 'UTF8' LC_COLLATE 'C.UTF-8' LC_CTYPE 'C.UTF-8'" "$BATS_TEST_TMPDIR/calls"
    grep -q "CREATE DATABASE \"jf_manager_restore\" OWNER jf_manager TEMPLATE template0 ENCODING 'UTF8'" "$BATS_TEST_TMPDIR/calls"
}
