#!/usr/bin/env bash
# One-command installation of JF-Manager:
#
#   bash -c "$(curl -fsSL https://raw.githubusercontent.com/Jugendfeuerwehr-Manager/JF-Manager/main/ops/install.sh)"
#
# Downloads the newest release (never a branch), checks its checksums and
# starts "jfctl install" from it, on a Proxmox host the container setup.
# Options: --version X.Y.Z, -y/--yes; everything else goes to the assistant,
# e.g. bash -c "$(curl …)" -- --expert
set -Eeuo pipefail

REPO_URL=https://github.com/Jugendfeuerwehr-Manager/JF-Manager
WORK=${JFCTL_OPT:-/opt/jf-manager}/installer
CONF=${JFCTL_ETC:-/etc/jf-manager}

say() { printf '%s\n' "$*"; }
fail() { printf 'Fehler: %s\n' "$*" >&2; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }

confirm() {
    local answer
    [ "$ASSUME_YES" = 0 ] || return 0
    [ -t 0 ] || fail "Kein Terminal für Rückfragen. Ohne Rückfragen: --yes (und --answers DATEI)."
    printf '%s [J/n] ' "$1"
    IFS= read -r answer || return 1
    [[ $answer =~ ^([jJyY].*)?$ ]]
}

apt_install() { DEBIAN_FRONTEND=noninteractive apt-get install -y -q "$@"; }

install_tools() {
    local tool
    local -a missing=()
    for tool in curl jq openssl sha256sum flock tar gzip awk; do have "$tool" || missing+=("$tool"); done
    [ "${#missing[@]}" -gt 0 ] || return 0
    have apt-get || fail "Es fehlen: ${missing[*]}. Bitte über die Paketverwaltung des Systems installieren."
    confirm "Es fehlen: ${missing[*]}. Jetzt installieren?" || fail "Abgebrochen."
    apt-get update -q
    apt_install curl jq openssl ca-certificates coreutils util-linux tar gzip mawk
}

# Sets MODE when the choice is clear; empty leaves it to the assistant.
choose_mode() {
    local id="" version="" answer package
    MODE=""
    ! docker compose version >/dev/null 2>&1 || return 0
    if [ -r /etc/os-release ]; then
        # shellcheck source=/dev/null
        id=$(. /etc/os-release && printf '%s' "${ID:-}") version=$(. /etc/os-release && printf '%s' "${VERSION_ID:-}")
    fi
    if [ "$id" = debian ] && [ "$version" = 13 ]; then
        MODE=native
        [ "$ASSUME_YES" = 0 ] && [ -t 0 ] || return 0
        say "" "Wie soll JF-Manager laufen?" \
            "  1) Direkt auf Debian 13 (empfohlen, wenn der Server nur dafür da ist)" \
            "  2) In Docker-Containern (Docker wird installiert)"
        printf 'Auswahl [1]: '
        IFS= read -r answer || return 0
        [ "$answer" = 2 ] || return 0
    else
        have apt-get || fail "Docker mit Compose V2 fehlt. Auf einem NAS zuerst das Docker-Paket installieren (Synology: Container Manager), sonst siehe https://docs.docker.com/engine/install/"
        confirm "Docker mit Compose V2 fehlt. Jetzt installieren?" || fail "Abgebrochen."
    fi
    MODE=compose
    apt-get update -q
    have docker || apt_install docker.io
    # The Compose V2 plugin has a different name per distribution.
    for package in docker-compose-v2 docker-compose-plugin docker-compose; do
        ! docker compose version >/dev/null 2>&1 || return 0
        apt_install "$package" 2>/dev/null || true
    done
    docker compose version >/dev/null 2>&1 || fail "Docker Compose V2 ließ sich nicht installieren, siehe https://docs.docker.com/engine/install/"
}

latest_version() { # GitHub redirects /releases/latest to the tag, without API limit
    local url
    url=$(curl -fsSLI --proto '=https' --max-time 30 -o /dev/null -w '%{url_effective}' "$REPO_URL/releases/latest") || return 1
    printf '%s' "${url##*/v}"
}

download() {
    local file name="jf-manager-$VERSION.tar.gz"
    say "" "JF-Manager $VERSION wird geladen …"
    rm -rf "$WORK"; mkdir -p "$WORK"; chmod 700 "$WORK"
    for file in SHA256SUMS release-manifest.json "$name"; do
        curl -fsSL --proto '=https' --tlsv1.2 --retry 3 -o "$WORK/$file" "$REPO_URL/releases/download/v$VERSION/$file" ||
            fail "Download von $file fehlgeschlagen. Gibt es Version $VERSION?"
    done
    (cd "$WORK" && sha256sum --quiet --strict -c SHA256SUMS) || fail "Prüfsummen stimmen nicht. Es wurde nichts installiert."
    tar -xzf "$WORK/$name" -C "$WORK" --no-same-owner
}

main() {
    ASSUME_YES=0 VERSION=""
    local -a args=() original=("$@")
    while [ $# -gt 0 ]; do
        case $1 in
            --version) [ $# -ge 2 ] || fail "--version braucht eine Version."; VERSION=${2#v}; shift 2 ;;
            -y|--yes) ASSUME_YES=1; args+=(--yes); shift ;;
            *) args+=("$1"); shift ;;
        esac
    done

    [ "$(uname -s)" = Linux ] || fail "JF-Manager läuft nur auf Linux."
    if [ "$(id -u)" -ne 0 ] && [ -z "${JFCTL_ALLOW_NONROOT:-}" ]; then
        # bash -c "$(curl …)" keeps the script text, so it can restart itself.
        [ -n "${BASH_EXECUTION_STRING:-}" ] && have sudo || fail "Bitte als root ausführen."
        say "Für die Installation sind root-Rechte nötig."
        exec sudo bash -c "$BASH_EXECUTION_STRING" jf-install "${original[@]+"${original[@]}"}"
    fi
    # curl … | bash: standard input is the script, questions go to the terminal.
    if [ ! -t 0 ] && [ "$ASSUME_YES" = 0 ] && { : </dev/tty; } 2>/dev/null; then exec </dev/tty; fi

    if [ -f "$CONF/jfctl.conf" ] && grep -qs '^STEP_verify=done' "$CONF/install.state"; then
        say "JF-Manager ist auf diesem Server bereits installiert. Verwaltung und Updates: sudo jfctl"
        return 0
    fi

    say "JF-Manager – Installation"
    install_tools
    # An interrupted installation continues with the version it began with.
    [ -n "$VERSION" ] || VERSION=$(sed -n "s/^JF_VERSION=//p" "$CONF/jfctl.conf" 2>/dev/null | tr -d "'") || VERSION=""
    [ -n "$VERSION" ] || VERSION=$(latest_version) || fail "GitHub ist nicht erreichbar."
    [[ $VERSION =~ ^[0-9]+\.[0-9]+\.[0-9]+([.-][0-9A-Za-z.-]+)?$ ]] || fail "Ungültige Version '$VERSION'."

    local ops="$WORK/jf-manager-$VERSION/ops" rc=0
    if have pveversion; then
        confirm "Proxmox erkannt. JF-Manager in einem eigenen Container einrichten oder verwalten?" ||
            fail "Auf dem Proxmox-Host selbst wird nichts installiert. Bitte in einer VM oder einem Container ausführen."
        download
        # Global options do not exist there, --yes is understood.
        bash "$ops/proxmox/jf-lxc.sh" --release-dir "$WORK" --version "$VERSION" "${args[@]+"${args[@]}"}" || rc=$?
    else
        choose_mode
        download
        [ -z "$MODE" ] || args+=(--mode "$MODE")
        bash "$ops/jfctl" install --version "$VERSION" --release-dir "$WORK" "${args[@]+"${args[@]}"}" || rc=$?
    fi
    # Kept after an interruption: "jfctl install" continues with these files.
    [ "$rc" -ne 0 ] || rm -rf "$WORK"
    return "$rc"
}

# One statement, so that a download cut off half-way runs nothing.
main "$@"; exit $?
