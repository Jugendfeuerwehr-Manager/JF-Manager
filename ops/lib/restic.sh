# shellcheck shell=bash
# Restic managed by jfctl. JF_RESTIC=bundled (default): jfctl keeps the latest
# official release binary from github.com/restic/restic in $JF_TOOLS_DIR/bin,
# checked against the release's SHA256SUMS. It needs no package manager and runs
# on NAS systems and any Linux VM. JF_RESTIC=system uses the restic on PATH.
# Repositories are the same either way, so switching needs no migration.

JF_TOOLS_DIR=${JFCTL_TOOLS_DIR:-$JF_OPT/tools}
JF_RESTIC_API=${JFCTL_RESTIC_API:-https://api.github.com/repos/restic/restic/releases/latest}
JF_RESTIC_DOWNLOAD=${JFCTL_RESTIC_DOWNLOAD:-https://github.com/restic/restic/releases/download}
# Scheduled backups look for a newer restic at most this often (seconds).
JF_RESTIC_REFRESH=${JFCTL_RESTIC_REFRESH:-604800}

_restic_bundled() { printf '%s' "$JF_TOOLS_DIR/bin/restic"; }

# Path of the restic binary jfctl uses, or failure when there is none.
restic_bin() {
    if [ "${JF_RESTIC:-bundled}" != system ] && [ -x "$(_restic_bundled)" ]; then
        _restic_bundled; return 0
    fi
    type -P restic
}

restic_available() { restic_bin >/dev/null; }

# Every "restic …" call in jfctl goes through the managed binary.
restic() {
    local bin
    bin=$(restic_bin) || { err "restic ist nicht installiert (jfctl update oder jfctl doctor)"; return 127; }
    "$bin" "$@"
}

restic_version() { restic version 2>/dev/null | awk '{print $2; exit}'; }

restic_source() {
    if [ "$(restic_bin 2>/dev/null)" = "$(_restic_bundled)" ]; then echo "von jfctl verwaltet"; else echo "System"; fi
}

_restic_arch() {
    case $(uname -m) in
        x86_64|amd64) echo amd64 ;;
        aarch64|arm64) echo arm64 ;;
        armv7l|armv6l) echo arm ;;
        i386|i686) echo 386 ;;
        *) return 1 ;;
    esac
}

# NAS systems often lack bzip2 itself; busybox or Python can unpack as well.
_restic_bunzip() { # source target
    if have bzip2; then bzip2 -dc "$1" >"$2"
    elif have bunzip2; then bunzip2 -c "$1" >"$2"
    elif have busybox; then busybox bunzip2 -c "$1" >"$2"
    elif have python3; then python3 -c 'import bz2, shutil, sys; shutil.copyfileobj(bz2.open(sys.argv[1]), open(sys.argv[2], "wb"))' "$1" "$2"
    else return 1
    fi
}

_restic_checked() { date +%s >"$JF_TOOLS_DIR/restic.checked"; }

restic_latest() {
    local tag
    tag=$(curl -fsSL --proto '=https' --max-time 30 "$JF_RESTIC_API" | jq -r '.tag_name // empty') || return 1
    tag=${tag#v}
    [[ $tag =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || return 1
    printf '%s' "$tag"
}

# Installs or updates the bundled restic to the latest release. On any failure
# the previous binary stays untouched and the function returns 1.
restic_install_bundled() {
    local arch latest current tmp file
    arch=$(_restic_arch) || { err "Für die Prozessorarchitektur $(uname -m) gibt es kein Restic-Release"; return 1; }
    latest=$(restic_latest) || { err "Neueste Restic-Version nicht ermittelbar (Internetzugang zu github.com prüfen)"; return 1; }
    current=""
    [ -x "$(_restic_bundled)" ] && current=$("$(_restic_bundled)" version 2>/dev/null | awk '{print $2; exit}')
    mkdir -p "$JF_TOOLS_DIR"
    if [ "$current" = "$latest" ]; then _restic_checked; ok "Restic $latest ist aktuell"; return 0; fi
    # Not in /tmp: the download is started once to test it, and NAS systems
    # (Synology) mount /tmp noexec.
    tmp=$(mktemp -d "$JF_TOOLS_DIR/.restic.XXXXXX") || { err "$JF_TOOLS_DIR ist nicht beschreibbar"; return 1; }
    file="restic_${latest}_linux_${arch}.bz2"
    if ! curl -fsSL --proto '=https' --max-time 300 -o "$tmp/$file" "$JF_RESTIC_DOWNLOAD/v$latest/$file" ||
        ! curl -fsSL --proto '=https' --max-time 30 -o "$tmp/SHA256SUMS" "$JF_RESTIC_DOWNLOAD/v$latest/SHA256SUMS"; then
        rm -rf "$tmp"; err "Restic $latest konnte nicht geladen werden"; return 1
    fi
    local sum
    sum=$(awk -v f="$file" '$2 == f || $2 == "*" f {print $1 "  " f; exit}' "$tmp/SHA256SUMS")
    if [ -z "$sum" ] || ! (cd "$tmp" && printf '%s\n' "$sum" | sha256sum -c --status); then
        rm -rf "$tmp"; err "Prüfsumme von Restic $latest stimmt nicht – nicht installiert"; return 1
    fi
    if ! _restic_bunzip "$tmp/$file" "$tmp/restic"; then
        rm -rf "$tmp"; err "Restic-Archiv nicht entpackbar (bzip2, busybox oder python3 nötig)"; return 1
    fi
    chmod 755 "$tmp/restic"
    if [ "$("$tmp/restic" version 2>/dev/null | awk '{print $2; exit}')" != "$latest" ]; then
        rm -rf "$tmp"; err "Geladenes Restic $latest startet nicht auf diesem System"; return 1
    fi
    mkdir -p "$JF_TOOLS_DIR/bin"
    install -m 755 "$tmp/restic" "$JF_TOOLS_DIR/bin/restic.new"
    mv -f "$JF_TOOLS_DIR/bin/restic.new" "$(_restic_bundled)"
    rm -rf "$tmp"
    _restic_checked
    ok "Restic $latest installiert${current:+ (vorher $current)}"
}

# Makes sure a usable restic exists; with JF_RESTIC=bundled updates it to the
# latest release. Falls back to an existing binary when the download fails.
restic_ensure() {
    if [ "${JF_RESTIC:-bundled}" = system ]; then
        if restic_available; then ok "Restic $(restic_version) (System)"; return 0; fi
        if have apt-get; then
            DEBIAN_FRONTEND=noninteractive apt-get install -y -q restic && return 0
        fi
        die "$EX_PRECHECK" "restic ist nicht installiert (JF_RESTIC=system). Restic installieren oder JF_RESTIC=bundled setzen."
    fi
    step "Sicherungsprogramm Restic (neueste offizielle Version)"
    restic_install_bundled && return 0
    if restic_available; then
        warn "Restic nicht aktualisiert – es bleibt Restic $(restic_version) ($(restic_source))"
        return 0
    fi
    if have apt-get; then
        warn "Restic aus der Paketquelle wird verwendet (ältere Version)"
        DEBIAN_FRONTEND=noninteractive apt-get install -y -q restic && return 0
    fi
    die "$EX_PRECHECK" "Restic konnte nicht installiert werden. Internetzugang zu github.com prüfen; alternativ Restic selbst installieren und JF_RESTIC=system setzen."
}

# Scheduled backups keep the bundled restic current without operator action.
# Never fails: a backup must not depend on GitHub being reachable.
restic_refresh_if_due() {
    [ "${JF_RESTIC:-bundled}" = system ] && return 0
    local last now
    last=$(cat "$JF_TOOLS_DIR/restic.checked" 2>/dev/null || echo 0)
    now=$(date +%s)
    [[ $last =~ ^[0-9]+$ ]] || last=0
    [ $((now - last)) -ge "$JF_RESTIC_REFRESH" ] || return 0
    restic_install_bundled || warn "Restic-Aktualisierung übersprungen; Sicherung läuft mit Restic $(restic_version)"
    return 0
}
