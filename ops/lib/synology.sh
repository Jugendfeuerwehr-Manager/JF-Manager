# shellcheck shell=bash
# Synology DSM: reverse proxy entry and Let's Encrypt certificate for this
# installation (jfctl synology). DSM keeps owning both: it terminates HTTPS and
# renews the certificate itself, jfctl only creates what is missing.
#
# DSM offers no documented interface for this. The calls below are the ones its
# own Control Panel makes, sent through synowebapi as root (no DSM password).
# They may change with a DSM update, so every answer is checked, existing
# entries are never modified, and each failure leads to the manual steps.

SYNO_WEBAPI=${JFCTL_SYNO_WEBAPI:-/usr/syno/bin/synowebapi}
SYNO_VERSION_FILE=${JFCTL_SYNO_VERSION_FILE:-/etc.defaults/VERSION}
SYNO_WAIT=${JFCTL_SYNO_WAIT:-120} # DSM rewrites and reloads nginx, up to a minute on small models
SYNO_CALL_TIMEOUT=${JFCTL_SYNO_CALL_TIMEOUT:-400}

syno_present() { [ -x "$SYNO_WEBAPI" ]; }

syno_dsm_version() {
    printf '%s' "$(kv_get "$SYNO_VERSION_FILE" productversion || echo unbekannt)"
}

# syno_call API METHOD [name=json …] -> prints .data, on an API error its code
# (nothing when DSM gave no usable answer). Arguments are JSON values; synowebapi
# silently passes broken JSON on as text, so always build them with jq.
syno_call() {
    local api=$1 method=$2 out code
    shift 2
    # The exit code is 0 even for API errors; only .success counts. DSM's own
    # assistant allows six minutes for a certificate.
    out=$(timeout "$SYNO_CALL_TIMEOUT" "$SYNO_WEBAPI" --exec "api=$api" "method=$method" version=1 "$@" 2>/dev/null) || true
    if ! jq -e 'type == "object" and has("success")' >/dev/null 2>&1 <<<"$out"; then
        _log_file "ERROR DSM $api $method: unlesbare Antwort"
        return 1
    fi
    if [ "$(jq -r .success <<<"$out")" != true ]; then
        code=$(jq -r '.error.code // "?"' <<<"$out")
        _log_file "ERROR DSM $api $method: Fehler $code"
        printf '%s' "$code"
        return 1
    fi
    jq -c '.data // {}' <<<"$out"
}

# --- reading ------------------------------------------------------------------
syno_proxy_list() { syno_call SYNO.Core.AppPortal.ReverseProxy list | jq -ce '.entries | arrays' 2>/dev/null; }
syno_cert_list()  { syno_call SYNO.Core.Certificate.CRT list | jq -ce '.certificates | arrays' 2>/dev/null; }

# Host and port DSM has to forward to, from JF_HTTP_BIND.
_syno_backend_host() {
    local host=${JF_HTTP_BIND%:*}
    case $host in 127.*|0.0.0.0|'[::1]'|'[::]') echo localhost ;; *) echo "$host" ;; esac
}
_syno_backend_port() { printf '%s' "${JF_HTTP_BIND##*:}"; }

# Entry for our domain on HTTPS 443, whoever created it (empty: none).
_syno_entry() { # entries
    jq -c --arg d "$JF_DOMAIN" '[.[] | select((.frontend.fqdn // "" | ascii_downcase) == ($d | ascii_downcase)
        and .frontend.port == 443)][0] // empty' <<<"$1"
}

_syno_entry_matches() { # entry
    jq -e --arg h "$(_syno_backend_host)" --argjson p "$(_syno_backend_port)" '
        def local: if . == "127.0.0.1" or . == "::1" then "localhost" else . end;
        .backend.port == $p and .backend.protocol == 0 and ((.backend.fqdn // "") | local) == ($h | local)' >/dev/null <<<"$1"
}

# Certificate that is valid now and covers the domain. "*.x" covers one label.
# No regular expressions: DSM ships jq 1.5, possibly built without them,
# and reserves words like "end" even as $end.
# With an id as second argument only that certificate is considered.
_syno_cert_for_domain() { # certificates [id]
    jq -c --arg d "$JF_DOMAIN" --arg id "${2:-}" '
        ($d | ascii_downcase) as $d | ("*." + ($d | split(".")[1:] | join("."))) as $w
        | [.[] | select($id == "" or .id == $id)
            | select(([.subject.common_name] + (.subject.sub_alt_name // [])) | map(strings | ascii_downcase) | any(. == $d or . == $w))
            | . as $c | (try (.valid_till | split(" ") | map(select(. != "")) | join(" ") | strptime("%b %d %H:%M:%S %Y GMT") | mktime) catch 0) as $until
            | select($until > now) | $c + {_end: $until}]
        | sort_by(._end) | last // empty' <<<"$1"
}

_syno_cert_of_service() { # certificates uuid -> {id, service} as DSM reports it
    jq -c --arg u "$2" '[.[] | .id as $id | .services[]? | select(.subscriber == "ReverseProxy" and .service == $u)
        | {id: $id, service: .}][0] // empty' <<<"$1"
}

# --- writing ------------------------------------------------------------------
_syno_proxy_payload() {
    jq -nc --arg d "$JF_DOMAIN" --arg h "$(_syno_backend_host)" --argjson p "$(_syno_backend_port)" '{
        description: "JF-Manager (jfctl)",
        proxy_connect_timeout: 60, proxy_read_timeout: 60, proxy_send_timeout: 60,
        proxy_http_version: 1, proxy_intercept_errors: false,
        frontend: {acl: null, fqdn: $d, port: 443, protocol: 1, https: {hsts: false}},
        backend: {fqdn: $h, port: $p, protocol: 0},
        customize_headers: []}'
}

# A slow DSM may answer with an error although the entry was created, so the
# list decides and not the answer to the create call.
_syno_wait_entry() {
    local end=$((SECONDS + SYNO_WAIT)) entries entry
    while :; do
        if entries=$(syno_proxy_list) && entry=$(_syno_entry "$entries") && [ -n "$entry" ]; then
            printf '%s' "$entry"; return 0
        fi
        [ "$SECONDS" -lt "$end" ] || return 1
        sleep 2
    done
}

_syno_wait_service() { # uuid
    local end=$((SECONDS + SYNO_WAIT)) certs service
    while :; do
        if certs=$(syno_cert_list) && service=$(_syno_cert_of_service "$certs" "$1") && [ -n "$service" ]; then
            printf '%s' "$service"; return 0
        fi
        [ "$SECONDS" -lt "$end" ] || return 1
        sleep 2
    done
}

_syno_wait_certificate() {
    local end=$((SECONDS + SYNO_WAIT)) certs cert
    while :; do
        if certs=$(syno_cert_list) && cert=$(_syno_cert_for_domain "$certs") && [ -n "$cert" ]; then
            printf '%s' "$cert"; return 0
        fi
        [ "$SECONDS" -lt "$end" ] || return 1
        sleep 2
    done
}

# Texts for the codes DSM itself translates (7.3).
_syno_error_text() {
    case $1 in
        4154) echo "DSM verwendet die Domain $JF_DOMAIN schon an anderer Stelle, zum Beispiel in einem Webportal" ;;
        4155) echo "Port 443 wird in DSM schon anders verwendet" ;;
        5521|5522|5530) echo "Let's Encrypt konnte $JF_DOMAIN nicht prüfen. Port 80 muss aus dem Internet zur Synology führen (Router, Firewall) und die Domain auf euren Anschluss zeigen" ;;
        5523|5524) echo "Let's Encrypt hat zu viele Anfragen gezählt. Bitte später noch einmal versuchen" ;;
        5525) echo "Let's Encrypt lehnt die E-Mail-Adresse ab" ;;
        5527) echo "Let's Encrypt ist gerade ausgelastet. Bitte später noch einmal versuchen" ;;
        5529) echo "Die Domain $JF_DOMAIN ist im öffentlichen DNS nicht bekannt" ;;
        '') echo "DSM hat nicht verwertbar geantwortet" ;;
        *) echo "DSM meldet Fehler $1" ;;
    esac
}

_syno_manual() { # proxy|certificate
    if [ "$1" = proxy ]; then
        cat >&2 <<TXT

  Von Hand: Systemsteuerung > Anmeldeportal > Erweitert > Reverse Proxy > Erstellen
    Quelle: HTTPS, $JF_DOMAIN, Port 443
    Ziel:   HTTP, $(_syno_backend_host), Port $(_syno_backend_port)
  Danach: jfctl synology
TXT
    else
        cat >&2 <<TXT

  Von Hand: Systemsteuerung > Sicherheit > Zertifikat
    Hinzufügen > Zertifikat von Let's Encrypt abrufen, Domainname $JF_DOMAIN
    Einstellungen > beim Dienst $JF_DOMAIN das neue Zertifikat wählen
  Danach: jfctl synology
TXT
    fi
}

# --- state --------------------------------------------------------------------
# Sets SYNO_ENTRY, SYNO_PROXY (ok|missing|conflict), SYNO_CERT and
# SYNO_CERT_STATE (ok|assign|missing). Reads only. Fails when anything cannot be
# read: "unknown" must never look like "missing" and lead to a new request.
_syno_inspect() {
    local entries certs bound
    entries=$(syno_proxy_list) || return 1
    certs=$(syno_cert_list) || return 1
    SYNO_ENTRY=$(_syno_entry "$entries") || return 1
    if [ -z "$SYNO_ENTRY" ]; then SYNO_PROXY=missing
    elif _syno_entry_matches "$SYNO_ENTRY"; then SYNO_PROXY=ok
    else SYNO_PROXY=conflict; fi

    SYNO_CERT=""
    if [ -n "$SYNO_ENTRY" ]; then
        bound=$(_syno_cert_of_service "$certs" "$(jq -r .UUID <<<"$SYNO_ENTRY")") || return 1
        if [ -n "$bound" ]; then SYNO_CERT=$(_syno_cert_for_domain "$certs" "$(jq -r .id <<<"$bound")") || return 1; fi
    fi
    if [ -n "$SYNO_CERT" ]; then SYNO_CERT_STATE=ok; return 0; fi
    SYNO_CERT=$(_syno_cert_for_domain "$certs") || return 1
    if [ -n "$SYNO_CERT" ]; then SYNO_CERT_STATE=assign; else SYNO_CERT_STATE=missing; fi
}

_syno_cert_days() { jq -r '((._end - now) / 86400) | floor' <<<"$1"; }

_syno_cert_line() { # certificate
    printf 'gültig noch %s Tage, %s' "$(_syno_cert_days "$1")" \
        "$([ "$(jq -r .renewable <<<"$1")" = true ] && echo 'DSM verlängert es selbst' || echo 'DSM verlängert es NICHT selbst')"
}

_syno_target() { printf 'https://%s -> http://%s:%s' "$JF_DOMAIN" "$(_syno_backend_host)" "$(_syno_backend_port)"; }

_syno_show() {
    printf 'DSM:         %s\n' "$(syno_dsm_version)"
    case $SYNO_PROXY in
        ok) printf 'Proxy:       vorhanden, %s\n' "$(_syno_target)" ;;
        missing) printf 'Proxy:       fehlt, würde angelegt: %s\n' "$(_syno_target)" ;;
        conflict) printf 'Proxy:       vorhandener Eintrag für %s zeigt auf %s statt auf %s:%s\n' "$JF_DOMAIN" \
            "$(jq -r '"\(.backend.fqdn):\(.backend.port)"' <<<"$SYNO_ENTRY")" "$(_syno_backend_host)" "$(_syno_backend_port)" ;;
    esac
    case $SYNO_CERT_STATE in
        ok) printf 'Zertifikat:  zugeordnet, %s\n' "$(_syno_cert_line "$SYNO_CERT")" ;;
        assign) printf 'Zertifikat:  vorhanden (%s), würde dem Proxy zugeordnet\n' "$(_syno_cert_line "$SYNO_CERT")" ;;
        missing) printf "Zertifikat:  fehlt, DSM würde es bei Let's Encrypt beantragen\n" ;;
    esac
}

# Nothing is changed when one of these fails.
_syno_preflight() {
    syno_present || die "$EX_PRECHECK" "Das ist keine Synology mit DSM ($SYNO_WEBAPI fehlt)."
    if [ "$JF_TLS" != proxy ]; then
        err "JF-Manager ist mit integriertem HTTPS eingerichtet (JF_TLS=$JF_TLS). Auf der Synology belegt DSM die Ports 80 und 443."
        die "$EX_PRECHECK" "Zuerst umstellen: jfctl config set JF_TRUSTED_PROXY_ADDRS '127.0.0.1 ::1', dann jfctl config set JF_TLS proxy, dann jfctl restart"
    fi
    config_validate || die "$EX_PRECHECK" "Betriebsangaben ungültig, nichts geändert."
    [[ $JF_DOMAIN =~ ^[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$ ]] || die "$EX_PRECHECK" "JF_DOMAIN ist kein vollständiger Domainname: '$JF_DOMAIN'"
    # DSM's nginx connects from this host; without this X-Forwarded-Proto is ignored.
    [[ " $JF_TRUSTED_PROXY_ADDRS " =~ \ (127\.|::1) ]] ||
        die "$EX_PRECHECK" "JF-Manager vertraut dem Proxy auf diesem Gerät nicht. Zuerst: jfctl config set JF_TRUSTED_PROXY_ADDRS '127.0.0.1 ::1', dann jfctl restart"
}

_syno_create_proxy() {
    local code="" entry
    step "Reverse Proxy anlegen (kann eine Minute dauern)"
    # Known refusals (41xx) are final; anything else is decided by the list.
    code=$(syno_call SYNO.Core.AppPortal.ReverseProxy create "entry=$(_syno_proxy_payload)") && code="" || true
    if [[ $code != 41* ]] && entry=$(_syno_wait_entry) && _syno_entry_matches "$entry"; then
        SYNO_ENTRY=$entry
        ok "Reverse Proxy: $(_syno_target)"
        return 0
    fi
    err "Reverse Proxy nicht angelegt: $(_syno_error_text "$code")."
    _syno_manual proxy
    return 1
}

_syno_request_certificate() { # email
    local code answered=1
    step "Zertifikat bei Let's Encrypt beantragen (bis zu sechs Minuten)"
    # No as_default: the default certificate of this NAS stays as it is.
    if code=$(syno_call SYNO.Core.Certificate.LetsEncrypt create \
        "domain_name=$(jq -nc --arg v "$JF_DOMAIN" '$v')" "email=$(jq -nc --arg v "$1" '$v')" 'desc="JF-Manager"'); then
        code=""
    else
        answered=0
    fi
    # An error code is final. Without a usable answer the list decides.
    if { [ "$answered" = 1 ] || [ -z "$code" ]; } && SYNO_CERT=$(_syno_wait_certificate); then
        ok "Zertifikat: $(_syno_cert_line "$SYNO_CERT")"
        return 0
    fi
    err "Kein Zertifikat erhalten: $(_syno_error_text "$code")."
    _syno_manual certificate
    return 1
}

_syno_assign_certificate() {
    local uuid new current code="" settings
    uuid=$(jq -r .UUID <<<"$SYNO_ENTRY"); new=$(jq -r .id <<<"$SYNO_CERT")
    step "Zertifikat dem Reverse Proxy zuordnen"
    # DSM expects its own service object back unchanged.
    if current=$(_syno_wait_service "$uuid"); then
        if [ "$(jq -r .id <<<"$current")" = "$new" ]; then ok "Zertifikat ist zugeordnet"; return 0; fi
        settings=$(jq -c --arg new "$new" '[{service: .service, old_id: .id, id: $new}]' <<<"$current")
        code=$(syno_call SYNO.Core.Certificate.Service set "settings=$settings") && code="" || true
        local end=$((SECONDS + SYNO_WAIT))
        while :; do
            if current=$(_syno_wait_service "$uuid") && [ "$(jq -r .id <<<"$current")" = "$new" ]; then
                ok "Zertifikat ist zugeordnet"; return 0
            fi
            [ -z "$code" ] && [ "$SECONDS" -lt "$end" ] || break
            sleep 2
        done
    fi
    err "Zertifikat nicht zugeordnet: $(_syno_error_text "$code")."
    _syno_manual certificate
    return 1
}

# Asks DSM's nginx on this host, so it works without hairpin NAT in the router.
_syno_check_https() {
    local i
    for i in 1 2 3 4 5; do
        curl -fsS -o /dev/null --max-time 10 --resolve "$JF_DOMAIN:443:127.0.0.1" "https://$JF_DOMAIN/health" 2>/dev/null && return 0
        [ "$i" = 5 ] || sleep "${JFCTL_SYNO_RETRY:-3}"
    done
    return 1
}

_syno_setup() {
    local email=${JF_ACME_EMAIL:-} certificate=1
    while [ $# -gt 0 ]; do
        case $1 in
            --email) [ $# -ge 2 ] || die "$EX_USAGE" "--email braucht eine Adresse"; email=$2; shift 2 ;;
            --no-certificate) certificate=0; shift ;;
            *) die "$EX_USAGE" "Unbekannte Option $1" ;;
        esac
    done
    acquire_lock synology
    _syno_inspect || { _syno_manual proxy; _syno_manual certificate; die "$EX_PRECHECK" "DSM $(syno_dsm_version) antwortet nicht wie erwartet, nichts geändert. Bitte von Hand einrichten."; }
    _syno_show
    [ "$certificate" = 1 ] || SYNO_CERT_STATE=skip
    if [ "$SYNO_PROXY" = conflict ]; then
        _syno_manual proxy
        die "$EX_PRECHECK" "Vorhandene Einträge ändert jfctl nicht. Bitte den Eintrag in DSM anpassen."
    fi
    if [ "$SYNO_PROXY" = ok ] && [[ $SYNO_CERT_STATE =~ ^(ok|skip)$ ]]; then echo; ok "Nichts zu tun"; return 0; fi
    if [ "$SYNO_CERT_STATE" = missing ]; then
        ask email "E-Mail-Adresse für Let's Encrypt" "$email"
        [[ $email =~ ^[^@[:space:]]+@[^@[:space:]]+$ ]] || die "$EX_USAGE" "Für das Zertifikat fehlt eine gültige E-Mail-Adresse (--email)."
        have getent && ! getent ahosts "$JF_DOMAIN" >/dev/null 2>&1 && warn "$JF_DOMAIN lässt sich nicht auflösen. Let's Encrypt braucht einen öffentlichen DNS-Eintrag."
        log "Let's Encrypt prüft die Domain über Port 80. Er muss aus dem Internet zur Synology führen, auch später für die Verlängerung."
    fi
    echo
    confirm_yes "Fehlendes jetzt in DSM anlegen? Andere Einträge und das Standardzertifikat bleiben unverändert." ||
        die "$EX_ABORTED" "Abgebrochen, nichts geändert."

    if [ "$SYNO_PROXY" = missing ]; then _syno_create_proxy || return "$EX_VERIFY"; fi
    if [ "$SYNO_CERT_STATE" = skip ]; then
        warn "Ohne passendes Zertifikat zeigt der Browser eine Warnung. Später ergänzen: jfctl synology setup"
        return 0
    fi
    if [ "$SYNO_CERT_STATE" = missing ]; then _syno_request_certificate "$email" || return "$EX_VERIFY"; fi
    if [ "$SYNO_CERT_STATE" != ok ]; then _syno_assign_certificate || return "$EX_VERIFY"; fi
    if _syno_check_https; then ok "https://$JF_DOMAIN antwortet mit gültigem Zertifikat"; return 0; fi
    err "https://$JF_DOMAIN antwortet auf diesem Gerät noch nicht richtig. Bitte in einer Minute prüfen: jfctl doctor"
    return "$EX_VERIFY"
}

cmd_synology() {
    need_root; require_installed
    local sub=${1:-show}
    [ $# -eq 0 ] || shift
    case $sub in
        show)
            _syno_preflight
            _syno_inspect || die "$EX_ERROR" "DSM $(syno_dsm_version) antwortet nicht wie erwartet. Bitte in der DSM-Oberfläche prüfen."
            _syno_show
            if [ "$SYNO_PROXY" = missing ] || [ "$SYNO_CERT_STATE" != ok ]; then printf '\nEinrichten: jfctl synology setup\n'; fi ;;
        setup) _syno_preflight; _syno_setup "$@" ;;
        *) die "$EX_USAGE" "jfctl synology [show | setup [--email ADRESSE] [--no-certificate]]" ;;
    esac
}

# --- doctor -------------------------------------------------------------------
# Another proxy may be in use on purpose, so a missing entry is only a hint.
syno_doctor() { # prints; returns 1 for a real problem
    if ! _syno_inspect; then warn "DSM-Einstellungen nicht lesbar (DSM $(syno_dsm_version))"; return 0; fi
    case $SYNO_PROXY in
        missing) warn "Kein DSM-Reverse-Proxy für $JF_DOMAIN (anlegen: jfctl synology setup)"; return 0 ;;
        conflict) err "DSM-Reverse-Proxy für $JF_DOMAIN zeigt auf ein anderes Ziel (jfctl synology)"; return 1 ;;
    esac
    ok "DSM-Reverse-Proxy: $(_syno_target)"
    if [ "$SYNO_CERT_STATE" != ok ]; then err "DSM-Reverse-Proxy hat kein gültiges Zertifikat für $JF_DOMAIN (jfctl synology setup)"; return 1; fi
    # DSM renews 30 days ahead, once a week.
    if [ "$(_syno_cert_days "$SYNO_CERT")" -lt 14 ]; then
        err "DSM-Zertifikat für $JF_DOMAIN: $(_syno_cert_line "$SYNO_CERT"). Ist Port 80 aus dem Internet erreichbar?"; return 1
    fi
    ok "DSM-Zertifikat: $(_syno_cert_line "$SYNO_CERT")"
}
