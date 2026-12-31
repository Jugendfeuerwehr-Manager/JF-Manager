#!/usr/bin/env bats
# Backup while the application keeps writing: real PostgreSQL, real restic,
# real jfctl backup/verify/restore. A writer adds and deletes rows with their
# upload files all the time; after the restore every row must have its file.
#   JF_PG_INTEGRATION=1 bats ops/tests/integration   (CI job "ops-postgres")

bats_require_minimum_version 1.5.0
load ../helpers
OPS_DIR="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"

sql() { runuser -u postgres -- psql -v ON_ERROR_STOP=1 -X -q -tA -d "$1" -c "$2"; }

setup_file() {
    [ "${JF_PG_INTEGRATION:-}" = 1 ] || skip "nur mit JF_PG_INTEGRATION=1 (echtes PostgreSQL)"
    local version
    version=$(ls /usr/lib/postgresql | sort -n | tail -1)
    # Closed descriptors: bats would wait for the ones a server holds.
    pg_ctlcluster "$version" main start </dev/null >/dev/null 2>&1 3>&- 4>&- || true
}

setup() {
    [ "${JF_PG_INTEGRATION:-}" = 1 ] || skip "nur mit JF_PG_INTEGRATION=1 (echtes PostgreSQL)"
    jf_minimal_install native
    : >"$BATS_TEST_TMPDIR/calls"
    export JFCTL_SYSTEMD_DIR="$BATS_TEST_TMPDIR/systemd" RESTIC_CACHE_DIR="$BATS_TEST_TMPDIR/cache"
    uploads="$BATS_TEST_TMPDIR/data/uploads"; mkdir -p "$uploads/members"
    jf_stub systemctl 'echo "systemctl $*" >>"$BATS_TEST_TMPDIR/calls"; exit 0'
    jf_stub curl 'exit 0'
    for db in jf_manager jf_manager_restore jf_manager_before_restore; do sql postgres "DROP DATABASE IF EXISTS $db"; done
    sql postgres "DROP ROLE IF EXISTS jf_manager"
    sql postgres "CREATE ROLE jf_manager LOGIN"
    sql postgres "CREATE DATABASE jf_manager OWNER jf_manager TEMPLATE template0 ENCODING 'UTF8'"
    # The filler makes the dump take long enough for writes to overlap with it.
    sql jf_manager "SET ROLE jf_manager;
        CREATE TABLE django_migrations (id serial PRIMARY KEY, name text);
        INSERT INTO django_migrations (name) VALUES ('0001_initial');
        CREATE TABLE upload (id int PRIMARY KEY);
        INSERT INTO upload SELECT generate_series(1, 300);
        CREATE TABLE filler AS SELECT md5(i::text) AS a, md5((i + 1)::text) AS b FROM generate_series(1, 400000) i"
    for i in $(seq 1 300); do echo "file $i" >"$uploads/members/$i.jpg"; done
}

# As the application does it: file first, then the row; row first, then the file.
_writer() {
    local new=1001 old=1
    while [ ! -e "$BATS_TEST_TMPDIR/stop" ]; do
        echo "file $new" >"$uploads/members/$new.jpg"
        sql jf_manager "INSERT INTO upload VALUES ($new); DELETE FROM upload WHERE id = $old"
        rm -f "$uploads/members/$old.jpg"
        new=$((new + 1)); old=$((old + 1))
    done
}

@test "backup under write load restores a matching database and uploads" {
    _writer 3>&- 4>&- &
    writer=$!
    sleep 1
    run "$OPS_DIR/jfctl" backup create
    touch "$BATS_TEST_TMPDIR/stop"; wait "$writer"
    echo "$output"
    [ "$status" -eq 0 ]
    # No service was touched, nothing is left behind.
    [ ! -s "$BATS_TEST_TMPDIR/calls" ]
    [ ! -e "$BATS_TEST_TMPDIR/data/backup-uploads" ]
    snapshot=$(jq -r .snapshot "$BATS_TEST_TMPDIR/data/state/last-backup.json")

    run "$OPS_DIR/jfctl" backup verify "$snapshot"
    echo "$output"
    [ "$status" -eq 0 ]

    jf_source_libs
    # shellcheck source=../../lib/restic.sh
    . "$OPS_DIR/lib/restic.sh"; . "$OPS_DIR/lib/backup.sh"; . "$OPS_DIR/lib/restore.sh"; . "$OPS_DIR/lib/adapter-native.sh"
    conf_load
    restore_preflight "$snapshot" "$JF_DATA_DIR/restore-staging"
    _restore_db_prepare
    _restore_db_activate
    _restore_uploads_activate

    rows=0 deleted_since=0
    for id in $(sql jf_manager "SELECT id FROM upload"); do
        rows=$((rows + 1))
        [ "$(cat "$uploads/members/$id.jpg")" = "file $id" ]
        [ -e "$uploads.before-restore/members/$id.jpg" ] || deleted_since=$((deleted_since + 1))
    done
    echo "rows $rows, deleted while the backup ran $deleted_since"
    [ "$rows" -eq 300 ]
    # The load really hit the backup: files in the dump were gone at the end.
    [ "$deleted_since" -gt 0 ]
}
