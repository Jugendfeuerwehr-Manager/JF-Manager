#!/usr/bin/env bats
# Restic managed by jfctl (lib/restic.sh): download of the latest release,
# checksum check, fallbacks and the choice between bundled and system restic.

load helpers

setup() {
    jf_source_libs
    . "$OPS_DIR/lib/restic.sh"
    : >"$BATS_TEST_TMPDIR/calls"
    mkdir -p "$BATS_TEST_TMPDIR/www"
    # curl serves files from $BATS_TEST_TMPDIR/www by the last URL segment.
    jf_stub curl '
out=""; url=""
while [ $# -gt 0 ]; do
  case $1 in
    -o) out=$2; shift 2 ;;
    --max-time|--proto) shift 2 ;;
    -*) shift ;;
    *) url=$1; shift ;;
  esac
done
echo "curl $url" >>"$BATS_TEST_TMPDIR/calls"
src="$BATS_TEST_TMPDIR/www/${url##*/}"
[ -f "$src" ] || exit 22
if [ -n "$out" ]; then cp "$src" "$out"; else cat "$src"; fi'
    ARCH=$(_restic_arch)
}

_publish() { # version [checksum-override]
    local file="restic_${1}_linux_${ARCH}.bz2" dir="$BATS_TEST_TMPDIR/build"
    mkdir -p "$dir"
    printf '#!/usr/bin/env bash\necho "restic %s compiled with go1.24 on linux/%s"\n' "$1" "$ARCH" >"$dir/restic"
    bzip2 -c "$dir/restic" >"$BATS_TEST_TMPDIR/www/$file"
    printf '{"tag_name": "v%s"}\n' "$1" >"$BATS_TEST_TMPDIR/www/latest"
    local sum; sum=${2:-$(sha256sum "$BATS_TEST_TMPDIR/www/$file" | awk '{print $1}')}
    printf '%s  restic_%s_linux_386.bz2\n%s  %s\n' "0000" "$1" "$sum" "$file" >"$BATS_TEST_TMPDIR/www/SHA256SUMS"
}

@test "installs the latest release into the tools directory" {
    _publish 0.99.1
    run restic_install_bundled
    [ "$status" -eq 0 ]
    [[ $output == *"Restic 0.99.1 installiert"* ]]
    [ -x "$JFCTL_OPT/tools/bin/restic" ]
    [ "$(restic_version)" = 0.99.1 ]
    [ "$(restic_source)" = "von jfctl verwaltet" ]
}

@test "never unpacks or starts the download in the temporary directory (noexec on NAS)" {
    _publish 0.99.1
    TMPDIR="$BATS_TEST_TMPDIR/does-not-exist" run restic_install_bundled
    [ "$status" -eq 0 ]
    [ "$(restic_version)" = 0.99.1 ]
    [ -z "$(find "$JFCTL_OPT/tools" -maxdepth 1 -name '.restic.*')" ]
}

@test "updates an older bundled restic and keeps a current one" {
    _publish 0.98.0
    restic_install_bundled
    _publish 0.99.1
    run restic_install_bundled
    [[ $output == *"0.99.1 installiert (vorher 0.98.0)"* ]]
    : >"$BATS_TEST_TMPDIR/calls"
    run restic_install_bundled
    [[ $output == *"Restic 0.99.1 ist aktuell"* ]]
    ! grep -q "bz2" "$BATS_TEST_TMPDIR/calls"
}

@test "wrong checksum installs nothing and keeps the previous binary" {
    _publish 0.98.0
    restic_install_bundled
    _publish 0.99.1 "$(printf 'f%.0s' {1..64})"
    run restic_install_bundled
    [ "$status" -eq 1 ]
    [[ $output == *"Prüfsumme"* ]]
    [ "$(restic_version)" = 0.98.0 ]
    [ ! -e "$JFCTL_OPT/tools/bin/restic.new" ]
}

@test "release without an entry for this architecture is rejected" {
    _publish 0.99.1
    sed -i "/linux_${ARCH}/d" "$BATS_TEST_TMPDIR/www/SHA256SUMS"
    run restic_install_bundled
    [ "$status" -eq 1 ]
    [ ! -e "$JFCTL_OPT/tools/bin/restic" ]
}

@test "GitHub unreachable: ensure falls back to an existing system restic" {
    jf_stub restic 'echo "restic 0.16.4 compiled with go"'
    run restic_ensure
    [ "$status" -eq 0 ]
    [[ $output == *"Restic nicht aktualisiert"* ]]
    [[ $output == *"0.16.4 (System)"* ]]
}

@test "GitHub unreachable and no restic: ensure fails with guidance" {
    restic_bin() { return 1; }
    have() { [ "$1" != apt-get ] && command -v "$1" >/dev/null 2>&1; }
    run restic_ensure
    [ "$status" -eq "$EX_PRECHECK" ]
    [[ $output == *"JF_RESTIC=system"* ]]
}

@test "JF_RESTIC=system ignores the bundled binary" {
    _publish 0.99.1
    restic_install_bundled
    jf_stub restic 'echo "restic 0.16.4 compiled with go"'
    JF_RESTIC=system
    [ "$(restic_version)" = 0.16.4 ]
    : >"$BATS_TEST_TMPDIR/calls"
    run restic_ensure
    [ "$status" -eq 0 ]
    [ ! -s "$BATS_TEST_TMPDIR/calls" ]
}

@test "scheduled refresh only after the interval and never fails the backup" {
    _publish 0.99.1
    restic_install_bundled
    : >"$BATS_TEST_TMPDIR/calls"
    run restic_refresh_if_due
    [ "$status" -eq 0 ]
    [ ! -s "$BATS_TEST_TMPDIR/calls" ]
    echo 0 >"$JFCTL_OPT/tools/restic.checked"
    rm "$BATS_TEST_TMPDIR/www/latest"
    run restic_refresh_if_due
    [ "$status" -eq 0 ]
    [[ $output == *"Aktualisierung übersprungen"* ]]
}

@test "config rejects unknown JF_RESTIC values" {
    . "$OPS_DIR/lib/basic.sh"
    JF_MODE=native JF_TLS=proxy JF_HTTP_BIND=127.0.0.1:8080 JF_TRUSTED_PROXY_ADDRS=10.0.0.1 JF_RESTIC=docker
    run config_validate
    [ "$status" -eq 1 ]
    [[ $output == *"JF_RESTIC muss bundled oder system sein"* ]]
}
