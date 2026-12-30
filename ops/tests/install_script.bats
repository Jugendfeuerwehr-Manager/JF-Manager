#!/usr/bin/env bats
# One-command installer: version, checksums, tools and the hand-over to jfctl.

load helpers

setup() {
    jf_test_env
    local name=jf-manager-3.4.5 rel="$BATS_TEST_TMPDIR/rel"
    export CALLS="$BATS_TEST_TMPDIR/calls" REL="$rel"
    : >"$CALLS"
    mkdir -p "$rel/$name/ops/proxmox"
    printf 'echo "jfctl $*" >>"$CALLS"\nexit "${JFCTL_RC:-0}"\n' >"$rel/$name/ops/jfctl"
    printf 'echo "lxc $*" >>"$CALLS"\n' >"$rel/$name/ops/proxmox/jf-lxc.sh"
    tar -czf "$rel/$name.tar.gz" -C "$rel" "$name"
    echo '{}' >"$rel/release-manifest.json"
    (cd "$rel" && sha256sum "$name.tar.gz" release-manifest.json >SHA256SUMS)
    jf_stub curl 'url="${*: -1}"; out=""
while [ $# -gt 0 ]; do [ "$1" != -o ] || out=$2; shift; done
echo "curl $url" >>"$CALLS"
case $url in
  */releases/latest) printf "https://github.com/x/releases/tag/v3.4.5" ;;
  */v3.4.5/*) cp "$REL/${url##*/}" "$out" ;;
  *) exit 22 ;;
esac'
    jf_stub docker 'exit 0'
}

@test "newest release is checked and handed to the assistant" {
    run bash -c "$(cat "$OPS_DIR/install.sh")" -- --yes --expert
    [ "$status" -eq 0 ] || { echo "$output"; return 1; }
    grep -qx "jfctl install --version 3.4.5 --release-dir $JFCTL_OPT/installer --yes --expert" "$CALLS"
    [ ! -e "$JFCTL_OPT/installer" ]
}

@test "the script also works through a pipe" {
    run bash -c "bash -s -- --yes <'$OPS_DIR/install.sh'"
    [ "$status" -eq 0 ]
    grep -q "^jfctl install" "$CALLS"
}

@test "a truncated script does nothing" {
    head -n -1 "$OPS_DIR/install.sh" >"$BATS_TEST_TMPDIR/cut.sh"
    run bash "$BATS_TEST_TMPDIR/cut.sh" --yes
    [ ! -s "$CALLS" ]
}

@test "wrong checksums stop before anything runs" {
    echo tampered >>"$REL/jf-manager-3.4.5.tar.gz"
    run bash "$OPS_DIR/install.sh" --yes
    [ "$status" -eq 1 ]
    [[ $output == *"Prüfsummen stimmen nicht"* ]]
    ! grep -q "^jfctl" "$CALLS"
}

@test "a failed installation keeps its files and its version for the next run" {
    JFCTL_RC=3 run bash "$OPS_DIR/install.sh" --yes
    [ "$status" -eq 3 ]
    [ -d "$JFCTL_OPT/installer" ]
    printf 'JF_VERSION=3.4.5\n' >"$JFCTL_ETC/jfctl.conf"
    : >"$CALLS"
    run bash "$OPS_DIR/install.sh" --yes
    [ "$status" -eq 0 ]
    grep -q "^jfctl install --version 3.4.5" "$CALLS"
    ! grep -q "releases/latest" "$CALLS"
}

@test "an existing installation is left alone" {
    : >"$JFCTL_ETC/jfctl.conf"; echo "STEP_verify=done" >"$JFCTL_ETC/install.state"
    run bash "$OPS_DIR/install.sh" --yes
    [ "$status" -eq 0 ]
    [[ $output == *"bereits installiert"* ]]
    [ ! -s "$CALLS" ]
}

@test "a Proxmox host gets the container setup" {
    jf_stub pveversion 'exit 0'
    run bash "$OPS_DIR/install.sh" --yes --version v3.4.5
    [ "$status" -eq 0 ]
    grep -qx "lxc --release-dir $JFCTL_OPT/installer --version 3.4.5 --yes" "$CALLS"
    ! grep -q "^jfctl" "$CALLS"
}

@test "without terminal and without --yes nothing is installed unasked" {
    jf_stub docker 'exit 1'
    jf_stub apt-get 'echo "apt-get $*" >>"$CALLS"'
    run setsid bash "$OPS_DIR/install.sh" </dev/null
    ! grep -q "^apt-get" "$CALLS"
}
