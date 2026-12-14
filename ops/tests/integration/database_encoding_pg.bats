#!/usr/bin/env bats
# Issue #49 against a real PostgreSQL: a SQL_ASCII cluster as Debian creates it
# in an LXC without locale, the real jfctl doctor with its dry run and switch,
# real pg_dump/pg_restore. Only systemd, restic and the web health check are
# stubbed. Runs as root in Debian 13 with the postgresql package installed:
#   JF_PG_INTEGRATION=1 bats ops/tests/integration   (CI job "ops-postgres")

bats_require_minimum_version 1.5.0
load ../helpers
OPS_DIR="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"

# German addresses and names as they appear in member data (fictional people).
SEED_SQL=$(cat <<'SQL'
CREATE TABLE django_migrations (id serial PRIMARY KEY, app text, name text);
INSERT INTO django_migrations (app, name) VALUES ('members', '0001_initial'), ('admissions', '0001_initial');
CREATE TABLE members_member (id serial PRIMARY KEY, name text, lastname text, street text, zip_code text, city text);
INSERT INTO members_member (name, lastname, street, zip_code, city) VALUES
  ('Jörg', 'Müller-Lüdenscheidt', 'Hauptstraße 12a', '63762', 'Großostheim'),
  ('Ömer', 'Öztürk', 'Äußere Sulzbacher Straße 118', '90491', 'Nürnberg'),
  ('Zoë', 'Weiß', 'Straße des 17. Juni 135', '10623', 'Berlin'),
  ('Ute', 'Groß', 'Am Römerhügel 3', '37520', 'Osterode am Harz'),
  ('Björn', 'Kühn', 'Königsallee 5–7', '40212', 'Düsseldorf'),
  ('Ina', 'Fuß', 'GROẞER MARKT 1', '02999', 'Groß Särchen');
CREATE TABLE admissions_admissionform (id serial PRIMARY KEY, title text, draft_schema jsonb);
INSERT INTO admissions_admissionform (title, draft_schema) VALUES
  ('Aufnahmeantrag', '{"label": "Straße, Hausnr.", "help": "„Bitte vollständig“"}');
SQL
)

psql_as() { # role database sql (role empty: superuser postgres)
    local role=()
    [ -n "$1" ] && role=(-c "SET ROLE $1")
    runuser -u postgres -- psql -v ON_ERROR_STOP=1 -X -q -tA -d "$2" "${role[@]}" -c "$3" 2>&1
}

# Runs a command that starts a server with every descriptor above 2 closed:
# bats waits for its own descriptors, and a server would hold them forever.
detached() {
    (
        for fd in /proc/$BASHPID/fd/*; do
            fd=${fd##*/}
            [ "$fd" -gt 2 ] 2>/dev/null && eval "exec $fd>&-"
        done
        exec "$@" </dev/null >/dev/null 2>&1
    )
}

setup_file() {
    [ "${JF_PG_INTEGRATION:-}" = 1 ] || skip "nur mit JF_PG_INTEGRATION=1 (echtes PostgreSQL)"
    local version
    version=$(ls /usr/lib/postgresql | sort -n | tail -1)
    # A cluster exactly like the one in an LXC without locale.
    detached pg_dropcluster --stop "$version" main || true
    LANG='' LC_ALL='' detached pg_createcluster --encoding SQL_ASCII --locale C "$version" main --start
}

setup() {
    [ "${JF_PG_INTEGRATION:-}" = 1 ] || skip "nur mit JF_PG_INTEGRATION=1 (echtes PostgreSQL)"
    jf_minimal_install native
    : >"$BATS_TEST_TMPDIR/calls"
    jf_stub systemctl 'echo "systemctl $*" >>"$BATS_TEST_TMPDIR/calls"; exit 0'
    jf_stub curl 'exit 0'
    jf_stub restic '
echo "restic $*" >>"$BATS_TEST_TMPDIR/calls"
case "$1" in
  backup) printf "%s\n" "{\"message_type\":\"summary\",\"snapshot_id\":\"abcdef1234567890\",\"total_files_processed\":4}" ;;
esac
exit 0'
    for db in jf_manager jf_manager_utf8 jf_manager_utf8_probe jf_manager_before_utf8; do
        psql_as "" postgres "DROP DATABASE IF EXISTS $db" >/dev/null
    done
    psql_as "" postgres "DROP ROLE IF EXISTS jf_manager" >/dev/null
    # The installation as jfctl created it before the fix: no explicit encoding.
    psql_as "" postgres "CREATE ROLE jf_manager LOGIN" >/dev/null
    psql_as "" postgres "CREATE DATABASE jf_manager OWNER jf_manager" >/dev/null
    runuser -u postgres -- psql -v ON_ERROR_STOP=1 -X -q -d jf_manager -c "SET ROLE jf_manager" -c "$SEED_SQL" >/dev/null
}

@test "the cluster reproduces issue #49: escaped umlauts in jsonb are refused" {
    [ "$(psql_as "" jf_manager 'SHOW server_encoding')" = SQL_ASCII ]
    run psql_as "" jf_manager "UPDATE admissions_admissionform SET draft_schema = '{\"label\": \"Stra\\u00dfe\"}'"
    [ "$status" -ne 0 ]
    [[ $output == *"unsupported Unicode escape sequence"* ]]
}

@test "doctor dry run leaves the SQL_ASCII database untouched" {
    run "$OPS_DIR/jfctl" doctor
    [[ $output == *"Datenbank-Zeichensatz SQL_ASCII statt UTF8"* ]]
    [[ $output == *"Probelauf erfolgreich"* ]]
    [[ $output == *"Nicht umgestellt"* ]]
    [ "$(psql_as "" jf_manager 'SHOW server_encoding')" = SQL_ASCII ]
    [ -z "$(psql_as "" postgres "SELECT datname FROM pg_database WHERE datname LIKE 'jf_manager_%'")" ]
    run ! grep -q "restic backup\|systemctl stop" "$BATS_TEST_TMPDIR/calls"
}

@test "doctor switches the real database to UTF8 and keeps every umlaut" {
    before=$(psql_as "" jf_manager "SELECT string_agg(concat_ws('|', name, lastname, street, zip_code, city), ';' ORDER BY id) FROM members_member")
    run "$OPS_DIR/jfctl" --yes doctor
    echo "$output"
    [[ $output == *"Probelauf erfolgreich"* ]]
    [[ $output == *"Datenbank auf UTF8 umgestellt"* ]]
    grep -q "restic backup .*--tag kind=pre-encoding" "$BATS_TEST_TMPDIR/calls"

    [ "$(psql_as "" jf_manager 'SHOW server_encoding')" = UTF8 ]
    [ "$(psql_as "" postgres "SELECT datctype FROM pg_database WHERE datname = 'jf_manager'")" = C.UTF-8 ]
    [ "$(psql_as "" jf_manager_before_utf8 'SHOW server_encoding')" = SQL_ASCII ]
    # Same bytes, now as real characters.
    [ "$(psql_as "" jf_manager "SELECT string_agg(concat_ws('|', name, lastname, street, zip_code, city), ';' ORDER BY id) FROM members_member")" = "$before" ]
    [ "$(psql_as "" jf_manager "SELECT length(street) FROM members_member WHERE lastname = 'Müller-Lüdenscheidt'")" = 15 ]
    [ "$(psql_as "" jf_manager "SELECT draft_schema->>'label' FROM admissions_admissionform")" = "Straße, Hausnr." ]
    # Search as the member list does it (icontains = UPPER LIKE UPPER).
    [ "$(psql_as "" jf_manager "SELECT lastname FROM members_member WHERE UPPER(lastname) LIKE UPPER('%öztürk%')")" = "Öztürk" ]
    # The save from issue #49 now works, as the application role.
    psql_as jf_manager jf_manager "UPDATE admissions_admissionform SET draft_schema = '{\"key\": \"strasse_hausnr\", \"label\": \"Stra\\u00dfe, Hausnr.\"}'" >/dev/null
    [ "$(psql_as "" jf_manager "SELECT draft_schema->>'label' FROM admissions_admissionform")" = "Straße, Hausnr." ]
    [ "$(psql_as "" jf_manager "SELECT tableowner FROM pg_tables WHERE tablename = 'members_member'")" = jf_manager ]

    # A second doctor run finds nothing to switch.
    run "$OPS_DIR/jfctl" --yes doctor
    [[ $output == *"Datenbank-Zeichensatz UTF8"* ]]
    [[ $output != *"Probelauf"* ]]
}

@test "new native installations get UTF8 even on a SQL_ASCII cluster" {
    psql_as "" postgres "DROP DATABASE jf_manager" >/dev/null
    jf_source_libs
    . "$OPS_DIR/lib/adapter-native.sh"
    ad_db_init
    [ "$(psql_as "" jf_manager 'SHOW server_encoding')" = UTF8 ]
    [ "$(psql_as "" postgres "SELECT pg_catalog.pg_get_userbyid(datdba) FROM pg_database WHERE datname = 'jf_manager'")" = jf_manager ]
}
