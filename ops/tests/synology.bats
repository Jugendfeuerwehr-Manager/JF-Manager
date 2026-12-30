#!/usr/bin/env bats
# jfctl synology against a simulated DSM: the fake synowebapi keeps entries and
# certificates in a JSON file and answers in the format read from DSM 7.3.2.
# It checks parameter names, so a wrong call fails here too.

load helpers

setup() {
    jf_minimal_install compose
    sed -i -e 's/^JF_TLS=.*/JF_TLS=proxy/' "$JFCTL_ETC/jfctl.conf"
    printf "JF_HTTP_BIND=127.0.0.1:8080\nJF_TRUSTED_PROXY_ADDRS='127.0.0.1 ::1'\n" >>"$JFCTL_ETC/jfctl.conf"
    export JFCTL_SYNO_WEBAPI="$BATS_TEST_TMPDIR/bin/synowebapi" JFCTL_SYNO_VERSION_FILE="$BATS_TEST_TMPDIR/VERSION"
    export JFCTL_SYNO_WAIT=0 JFCTL_SYNO_RETRY=0 DSM="$BATS_TEST_TMPDIR/dsm.json"
    printf 'productversion="7.3.2"\n' >"$JFCTL_SYNO_VERSION_FILE"
    jf_stub curl 'echo "curl $*" >>"$BATS_TEST_TMPDIR/calls"; exit "${FAKE_CURL_EXIT:-0}"'
    jf_stub getent 'exit 0'
    # One foreign proxy entry on the default certificate, as on a used NAS.
    jq -n '{entries: [{UUID: "other-uuid", _key: "k", description: "Fotos", customize_headers: [],
                frontend: {acl: null, fqdn: "fotos.example.org", port: 443, protocol: 1, https: {hsts: false}},
                backend: {fqdn: "localhost", port: 9000, protocol: 0}}],
            certificates: [{id: "default-id", desc: "", is_default: true, renewable: false,
                subject: {common_name: "synology", sub_alt_name: ["synology"]}, valid_till: "Jan  5 07:50:23 2090 GMT",
                services: [{display_name: "fotos.example.org", isPkg: false, multiple_cert: true, owner: "root",
                    service: "other-uuid", subscriber: "ReverseProxy", user_setable: true}]}]}' >"$DSM"
    jf_stub synowebapi '
echo "$*" >>"$BATS_TEST_TMPDIR/calls"
echo "[Line 295] Exec WebAPI" >&2
[ "$1" = --exec ] || exit 1; shift
for a in "$@"; do case $a in
    api=*) api=${a#*=} ;; method=*) method=${a#*=} ;; version=1) ;;
    entry=*) entry=${a#*=} ;; settings=*) settings=${a#*=} ;; domain_name=*) domain=${a#*=} ;;
    email=*) email=${a#*=} ;; desc=*) desc=${a#*=} ;; *) echo "{\"error\":{\"code\":120},\"success\":false}"; exit 0 ;;
esac; done
fail() { echo "{\"error\":{\"code\":$1},\"success\":false}"; exit 0; }
save() { local t; t=$(jq "$@" "$DSM") || fail 1; printf "%s" "$t" >"$DSM"; }
[ "${FAKE_BROKEN:-}" != "$api $method" ] || { echo "garbage"; exit 0; }
case "$api $method" in
    "SYNO.Core.AppPortal.ReverseProxy list") jq -c "{data: {entries: .entries}, success: true}" "$DSM" ;;
    "SYNO.Core.Certificate.CRT list") jq -c "{data: {certificates: .certificates}, success: true}" "$DSM" ;;
    "SYNO.Core.AppPortal.ReverseProxy create")
        [ -z "${FAKE_PROXY_ERROR:-}" ] || fail "$FAKE_PROXY_ERROR"
        save --argjson e "$entry" ".entries += [\$e + {UUID: \"new-uuid\", _key: \"k2\"}]
            | .certificates |= map(if .is_default then .services += [{display_name: \$e.frontend.fqdn, isPkg: false,
                multiple_cert: true, owner: \"root\", service: \"new-uuid\", subscriber: \"ReverseProxy\", user_setable: true}] else . end)"
        [ -z "${FAKE_PROXY_TIMEOUT:-}" ] || { echo ""; exit 0; }
        echo "{\"success\":true}" ;;
    "SYNO.Core.Certificate.LetsEncrypt create")
        [ -z "${FAKE_LE_ERROR:-}" ] || fail "$FAKE_LE_ERROR"
        jq -e "contains(\"@\")" <<<"$email" >/dev/null || fail 5525
        save --argjson d "$domain" --argjson t "$desc" ".certificates += [{id: \"le-id\", desc: \$t, is_default: false, renewable: true,
            subject: {common_name: \$d, sub_alt_name: [\$d]}, valid_till: \"Mar 15 07:50:23 2090 GMT\", services: []}]"
        echo "{\"data\":{\"id\":\"le-id\"},\"success\":true}" ;;
    "SYNO.Core.Certificate.Service set")
        save --argjson s "$settings" "reduce \$s[] as \$x (.; if any(.certificates[]; .id == \$x.old_id and any(.services[]; . == \$x.service))
            then .certificates |= map(if .id == \$x.old_id then .services -= [\$x.service] elif .id == \$x.id then .services += [\$x.service] else . end)
            else error(\"service object changed\") end)"
        echo "{\"data\":{\"restart_httpd\":true},\"success\":true}" ;;
    *) fail 103 ;;
esac'
}

_dsm() { jq -r "$1" "$DSM"; }
_no_writes() { ! grep -Eq 'method=(create|set|update|delete)' "$BATS_TEST_TMPDIR/calls"; }
_not_called() { ! grep -q "$1" "$BATS_TEST_TMPDIR/calls"; }
_with_entry() { # backend-port
    jq --argjson p "$1" '.entries += [{UUID: "jf-uuid", description: "JF Manager", customize_headers: [],
            frontend: {acl: null, fqdn: "JF.example.org", port: 443, protocol: 1, https: {hsts: true}},
            backend: {fqdn: "localhost", port: $p, protocol: 0}}]
        | .certificates[0].services += [{service: "jf-uuid", subscriber: "ReverseProxy", display_name: "x"}]' "$DSM" >"$DSM.new"
    mv "$DSM.new" "$DSM"
}
_with_cert() { # name valid_till
    jq --arg n "$1" --arg t "$2" '.certificates += [{id: "own-id", desc: "", is_default: false, renewable: true,
        subject: {common_name: $n, sub_alt_name: [$n]}, valid_till: $t, services: []}]' "$DSM" >"$DSM.new"
    mv "$DSM.new" "$DSM"
}

@test "show reports what is missing and changes nothing" {
    run "$OPS_DIR/jfctl" synology
    [ "$status" -eq 0 ]
    [[ $output == *"7.3.2"* ]]
    [[ $output == *"Proxy:"*"fehlt"*"http://localhost:8080"* ]]
    [[ $output == *"Zertifikat:"*"fehlt"* ]]
    [[ $output == *"jfctl synology setup"* ]]
    _no_writes
}

@test "setup creates proxy and certificate and leaves everything else alone" {
    local before; before=$(_dsm '.entries[0] | tojson')
    run "$OPS_DIR/jfctl" --yes synology setup
    echo "$output"
    [ "$status" -eq 0 ]
    [ "$(_dsm '.entries | length')" = 2 ]
    [ "$(_dsm '.entries[0] | tojson')" = "$before" ]
    [ "$(_dsm '.entries[1] | [.frontend.fqdn, .frontend.port, .frontend.protocol, .backend.fqdn, .backend.port, .backend.protocol] | tojson')" = '["jf.example.org",443,1,"localhost",8080,0]' ]
    [ "$(_dsm '.certificates[] | select(.id == "le-id") | .services[].service')" = new-uuid ]
    [ "$(_dsm '.certificates[] | select(.id == "default-id") | [.is_default, .services[].service] | tojson')" = '[true,"other-uuid"]' ]
    _not_called as_default
    grep -q "resolve jf.example.org:443:127.0.0.1 https://jf.example.org/health" "$BATS_TEST_TMPDIR/calls"
}

@test "a second setup has nothing to do" {
    "$OPS_DIR/jfctl" --yes synology setup
    : >"$BATS_TEST_TMPDIR/calls"
    run "$OPS_DIR/jfctl" --yes synology setup
    [ "$status" -eq 0 ]
    [[ $output == *"Nichts zu tun"* ]]
    _no_writes
}

@test "without confirmation nothing is changed" {
    run "$OPS_DIR/jfctl" synology setup
    [ "$status" -eq 5 ]
    _no_writes
}

@test "an entry pointing elsewhere is never changed" {
    _with_entry 9999
    run "$OPS_DIR/jfctl" --yes synology setup
    [ "$status" -eq 3 ]
    [[ $output == *"localhost:9999"* ]]
    [[ $output == *"Anmeldeportal"* ]]
    _no_writes
}

@test "an existing valid wildcard certificate is assigned instead of requesting one" {
    _with_entry 8080
    _with_cert '*.example.org' 'Mar  5 07:50:23 2090 GMT'
    run "$OPS_DIR/jfctl" --yes synology setup
    [ "$status" -eq 0 ]
    [ "$(_dsm '.certificates[] | select(.id == "own-id") | .services[].service')" = jf-uuid ]
    _not_called LetsEncrypt
}

@test "an expired certificate counts as missing" {
    _with_cert jf.example.org 'Mar  5 07:50:23 2020 GMT'
    run "$OPS_DIR/jfctl" synology
    [[ $output == *"Zertifikat:"*"fehlt"* ]]
}

@test "a create call that runs into a timeout is judged by the list" {
    FAKE_PROXY_TIMEOUT=1 run "$OPS_DIR/jfctl" --yes synology setup
    [ "$status" -eq 0 ]
    [ "$(_dsm '.entries | length')" = 2 ]
}

@test "a refused proxy entry explains why and shows the manual steps" {
    FAKE_PROXY_ERROR=4154 run "$OPS_DIR/jfctl" --yes synology setup
    [ "$status" -eq 6 ]
    [[ $output == *"schon an anderer Stelle"* ]]
    [[ $output == *"Anmeldeportal"* ]]
    _not_called LetsEncrypt
}

@test "a refused certificate keeps the proxy, and the next run continues" {
    FAKE_LE_ERROR=5530 run "$OPS_DIR/jfctl" --yes synology setup
    [ "$status" -eq 6 ]
    [[ $output == *"Port 80"* ]]
    [[ $output == *"Systemsteuerung > Sicherheit > Zertifikat"* ]]
    run "$OPS_DIR/jfctl" --yes synology setup
    [ "$status" -eq 0 ]
    [ "$(_dsm '.entries | length')" = 2 ]
}

@test "a changed DSM interface changes nothing and leads to the manual steps" {
    FAKE_BROKEN="SYNO.Core.Certificate.CRT list" run "$OPS_DIR/jfctl" --yes synology setup
    [ "$status" -eq 3 ]
    [[ $output == *"nicht wie erwartet"*  ]]
    [[ $output == *"Anmeldeportal"* ]]
    _no_writes
}

@test "unreadable details stop setup instead of requesting a certificate" {
    jq '.certificates[0].services = [{subscriber: "ReverseProxy", service: "jf-uuid"}] | .certificates[0].subject = "x"
        | .entries += [{UUID: "jf-uuid", frontend: {fqdn: "jf.example.org", port: 443}, backend: {fqdn: "localhost", port: 8080, protocol: 0}}]' "$DSM" >"$DSM.new"
    mv "$DSM.new" "$DSM"
    run "$OPS_DIR/jfctl" --yes synology setup
    [ "$status" -eq 3 ]
    _no_writes
}

@test "a failed assignment is reported" {
    FAKE_BROKEN="SYNO.Core.Certificate.Service set" run "$OPS_DIR/jfctl" --yes synology setup
    [ "$status" -eq 6 ]
    [[ $output == *"nicht zugeordnet"* ]]
}

@test "no-certificate only creates the proxy" {
    run "$OPS_DIR/jfctl" --yes synology setup --no-certificate
    [ "$status" -eq 0 ]
    [ "$(_dsm '.entries | length')" = 2 ]
    _not_called LetsEncrypt
}

@test "an unreachable address after setup is an error" {
    FAKE_CURL_EXIT=60 run "$OPS_DIR/jfctl" --yes synology setup
    [ "$status" -eq 6 ]
}

@test "preconditions: DSM, tls mode, trusted proxy and email" {
    JFCTL_SYNO_WEBAPI=/nonexistent run "$OPS_DIR/jfctl" synology
    [ "$status" -eq 3 ]
    [[ $output == *"keine Synology"* ]]

    sed -i 's/^JF_ACME_EMAIL=.*/JF_ACME_EMAIL=/' "$JFCTL_ETC/jfctl.conf"
    run "$OPS_DIR/jfctl" --yes synology setup
    [ "$status" -eq 2 ]
    [[ $output == *"E-Mail"* ]]

    sed -i "s/^JF_TRUSTED_PROXY_ADDRS=.*/JF_TRUSTED_PROXY_ADDRS=192.168.1.5/" "$JFCTL_ETC/jfctl.conf"
    run "$OPS_DIR/jfctl" --yes synology setup
    [ "$status" -eq 3 ]
    [[ $output == *"vertraut dem Proxy"* ]]

    sed -i 's/^JF_TLS=.*/JF_TLS=caddy/' "$JFCTL_ETC/jfctl.conf"
    run "$OPS_DIR/jfctl" --yes synology setup
    [ "$status" -eq 3 ]
    [[ $output == *"config set JF_TLS proxy"* ]]
    [ ! -f "$BATS_TEST_TMPDIR/calls" ] || _no_writes
}

@test "doctor: missing entry is a hint, wrong target and expiring certificate are problems" {
    export JF_DOMAIN=jf.example.org JF_HTTP_BIND=127.0.0.1:8080
    jf_source_libs
    . "$OPS_DIR/lib/synology.sh"
    run syno_doctor
    [ "$status" -eq 0 ]
    [[ $output == *"jfctl synology setup"* ]]

    _with_entry 8080
    run syno_doctor
    [ "$status" -eq 1 ]
    [[ $output == *"kein gültiges Zertifikat"* ]]

    _with_cert jf.example.org "$(LC_ALL=C date -u -d '+5 days' '+%b %e %H:%M:%S %Y GMT')"
    jq '.certificates[1].services = [.certificates[0].services[1]] | .certificates[0].services |= .[:1]' "$DSM" >"$DSM.new" && mv "$DSM.new" "$DSM"
    run syno_doctor
    [ "$status" -eq 1 ]
    [[ $output == *"noch 4 Tage"* ]]
}
