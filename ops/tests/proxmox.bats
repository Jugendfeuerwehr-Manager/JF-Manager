#!/usr/bin/env bats
# Proxmox host component with stubbed pct/pveam/pvesm. A real Proxmox VE run
# is still required for acceptance (roadmap 5.4 "Betrieb").

load helpers

setup() {
    jf_test_env
    export JFCTL_LOG_DIR="$BATS_TEST_TMPDIR/log"
    : >"$BATS_TEST_TMPDIR/calls"
    jf_stub pveversion 'echo "pve-manager/9.0.6/abcdef (running kernel: 6.14)"'
    jf_stub pvesh 'echo 123'
    jf_stub qm 'exit 1'
    jf_stub pvesm 'echo "pvesm $*" >>"$BATS_TEST_TMPDIR/calls"
case "$*" in
  *"-content rootdir"*) printf "Name Type Status Total Used Available %%\nlocal-lvm lvmthin active 100 1 99999999 1\n" ;;
  *"-content vztmpl"*) printf "Name Type Status Total Used Available %%\nlocal dir active 100 1 99999999 1\n" ;;
  *"-storage local-lvm"*) printf "Name Type Status Total Used Available %%\nlocal-lvm lvmthin active 100 1 99999999 1\n" ;;
esac'
    jf_stub pveam 'echo "pveam $*" >>"$BATS_TEST_TMPDIR/calls"
case "$1" in
  list) echo "local:vztmpl/debian-13-standard_13.1-2_amd64.tar.zst 123" ;;
esac'
    jf_stub pct 'echo "pct $*" >>"$BATS_TEST_TMPDIR/calls"
[ "$1" = create ] && echo "pct-create-umask $(umask)" >>"$BATS_TEST_TMPDIR/calls"
case "$1" in
  status) [ -n "${CT_TAKEN:-}" ] && exit 0; exit 2 ;;
  push) cp "$3" "$BATS_TEST_TMPDIR/pushed-$(basename "$4")"; stat -c %a "$3" >"$BATS_TEST_TMPDIR/pushed-$(basename "$4").mode" ;;
  exec) case "$*" in *"hostname -I"*) echo 192.168.1.50 ;; esac ;;
esac
exit 0'
    jf_stub ip 'exit 0'
    jf_stub dpkg 'echo amd64'
    jf_stub apt-get 'echo "HOST apt-get $*" >>"$BATS_TEST_TMPDIR/calls"'
    rel="$BATS_TEST_TMPDIR/rel"; mkdir -p "$rel"
    echo payload >"$rel/jf-manager-1.0.0.tar.gz"; echo '{}' >"$rel/release-manifest.json"
    (cd "$rel" && sha256sum jf-manager-1.0.0.tar.gz release-manifest.json >SHA256SUMS)
    ans="$BATS_TEST_TMPDIR/ct.env"
    cat >"$ans" <<ANS
CT_ID=123
CT_HOSTNAME=jf-test
JF_VERSION=1.0.0
JF_DOMAIN=jf.example.org
JF_TLS=caddy
JF_ACME_EMAIL=it@example.org
JF_BACKUP_PASSWORD='backup-passwort-lang'
JF_ADMIN_PASSWORD='admin-passwort-lang'
ANS
    chmod 600 "$ans"
}

@test "creates an unprivileged Debian 13 container and runs the native core inside" {
    run "$OPS_DIR/proxmox/jf-lxc.sh" --release-dir "$rel" --answers "$ans" --yes
    [ "$status" -eq 0 ]
    grep -q "pct create 123 local:vztmpl/debian-13-standard_13.1-2_amd64.tar.zst .*--unprivileged 1 --features nesting=1" "$BATS_TEST_TMPDIR/calls"
    # the mapped container root must be able to write the new rootfs (real PVE 9 run)
    grep -q "pct-create-umask 0022" "$BATS_TEST_TMPDIR/calls"
    grep -q "pct exec 123 -- /root/jf-release/jf-manager-1.0.0/ops/jfctl install --answers /root/jf-answers.env --yes" "$BATS_TEST_TMPDIR/calls"
    grep -q "pct exec 123 -- rm -f /root/jf-answers.env" "$BATS_TEST_TMPDIR/calls"
    grep -q "^JF_MODE=native" "$BATS_TEST_TMPDIR/pushed-jf-answers.env"
    [ "$(cat "$BATS_TEST_TMPDIR/pushed-jf-answers.env.mode")" = 600 ]
    ! grep -q "HOST apt-get" "$BATS_TEST_TMPDIR/calls"
}

@test "secrets never appear in pct arguments or the log" {
    run "$OPS_DIR/proxmox/jf-lxc.sh" --release-dir "$rel" --answers "$ans" --yes
    ! grep -q "backup-passwort-lang\|admin-passwort-lang" "$BATS_TEST_TMPDIR/calls"
    ! grep -rq "backup-passwort-lang\|admin-passwort-lang" "$BATS_TEST_TMPDIR/log"
}

@test "taken CT id fails the preflight without creating anything" {
    export CT_TAKEN=1
    run "$OPS_DIR/proxmox/jf-lxc.sh" --release-dir "$rel" --answers "$ans" --yes
    [ "$status" -eq 3 ]
    ! grep -q "pct create" "$BATS_TEST_TMPDIR/calls"
}

@test "tampered release fails the preflight" {
    echo x >>"$rel/jf-manager-1.0.0.tar.gz"
    run "$OPS_DIR/proxmox/jf-lxc.sh" --release-dir "$rel" --answers "$ans" --yes
    [ "$status" -eq 3 ]
    ! grep -q "pct create" "$BATS_TEST_TMPDIR/calls"
}

@test "refuses to run outside Proxmox" {
    rm "$BATS_TEST_TMPDIR/bin/pct"
    PATH="$BATS_TEST_TMPDIR/bin:/usr/bin:/bin" run "$OPS_DIR/proxmox/jf-lxc.sh" --answers "$ans" --yes
    [ "$status" -eq 3 ]
}

# --- With a terminal -------------------------------------------------------------
host_keys() {
    TERM=xterm LC_ALL=C.UTF-8 JF_NONINTERACTIVE=0 run python3 "$BATS_TEST_DIRNAME/pty_keys.py" 24x100 \
        "$OPS_DIR/proxmox/jf-lxc.sh" "$@"
}

existing_containers() {
    jf_stub pct 'echo "pct $*" >>"$BATS_TEST_TMPDIR/calls"
case "$1" in
  list) printf "VMID       Status     Lock         Name                \n100        running                 dns\n105        running                 jf-manager\n106        stopped    backup       jf-alt\n" ;;
  config) case $2 in 100) echo "description: Pi-hole" ;; 105) echo "tags: apps;jf-manager" ;; 106) echo "description: JF-Manager 3.17.0 (jfctl, nativer Betrieb)" ;; esac ;;
  status) if [ "$2" = 106 ]; then echo "status: stopped"; else echo "status: running"; fi ;;
  listsnapshot) printf "%s\n" "\`-> jf-1                    2026-12-29 10:00:00     JF-Manager" " \`-> jf-2                   2026-12-30 10:00:00     JF-Manager" "  \`-> current                                        You are here!" ;;
esac
exit 0'
    jf_stub vzdump 'echo "vzdump $*" >>"$BATS_TEST_TMPDIR/calls"'
}

called() { grep -qx -- "$1" "$BATS_TEST_TMPDIR/calls"; }

@test "existing containers are listed, jfctl opens inside the chosen one" {
    existing_containers
    host_keys "1 von 3" '\r' "jfctl im Container" '\r' "1 von 6" 'q' "1 von 3" 'q'
    [ "$status" -eq 0 ]
    [[ $output == *"105  jf-manager  läuft"* && $output == *"106  jf-alt  gestoppt"* && $output != *"100  dns"* ]]
    grep -q "^pct exec 105 -- env TERM=xterm .* jfctl$" "$BATS_TEST_TMPDIR/calls"
    ! grep -q "pct create" "$BATS_TEST_TMPDIR/calls"
}

@test "a snapshot is taken at once, a rollback needs the container name" {
    existing_containers
    host_keys "1 von 3" '\r' "1 von 6" '\e[B\e[B\e[B\r' "Weiter mit" '\r' "4 von 6" '\e[B\r' "2 von 2" '\r' \
        "genau" 'j\r' "Weiter mit" '\r' "5 von 6" '\r' "2 von 2" '\e[A\r' "genau" 'jf-manager\r' "Weiter mit" '\r' "5 von 6" 'q' "1 von 3" 'q'
    [ "$status" -eq 0 ]
    grep -q "^pct snapshot 105 jf-" "$BATS_TEST_TMPDIR/calls"
    called "pct rollback 105 jf-1"
    ! called "pct rollback 105 jf-2"
}

@test "shutdown asks first, vzdump uses a storage for backups" {
    existing_containers
    jf_stub pvesm '[[ $* != *"-content backup"* ]] || printf "Name Type Status Total Used Available %%\nlocal dir active 100 1 99 1\nnas nfs inactive 0 0 0 0\npbs pbs active 100 1 99 1\n"'
    host_keys "1 von 3" '\r' "1 von 6" '\e[B\e[B\r' "[j/N]" '\r' "3 von 6" '\e[F\r' "1 von 2" '\e[B\r' "Weiter mit" '\r' "6 von 6" 'q' "1 von 3" 'q'
    [ "$status" -eq 0 ]
    ! called "pct shutdown 105"
    called "vzdump 105 --storage pbs --mode snapshot --compress zstd"
}

@test "without existing containers storage, bridge and address are chosen from the host" {
    jf_stub pvesm 'case "$*" in
  *"-content rootdir"*) printf "Name Type Status Total Used Available %%\nlocal-zfs zfspool active 100 1 99999999 1\ntank zfspool active 100 1 99999999 1\n" ;;
  *"-content vztmpl"*) printf "Name Type Status Total Used Available %%\nnas nfs active 100 1 99999999 1\n" ;;
  *"-storage tank"*) printf "Name Type Status Total Used Available %%\ntank zfspool active 100 1 99999999 1\n" ;;
esac'
    jf_stub ip 'case "$*" in *"type bridge") printf "2: vmbr0: <UP>\n3: vmbr1: <UP>\n9: fwbr100i0: <UP>\n" ;; esac; exit 0'
    jf_stub pveam 'case "$1" in list) echo "nas:vztmpl/debian-13-standard_13.1-2_amd64.tar.zst 123" ;; esac'
    jf_stub lxc-args "exec '$OPS_DIR/proxmox/jf-lxc.sh' --release-dir '$rel' --version 1.0.0"
    TERM=xterm LC_ALL=C.UTF-8 JF_NONINTERACTIVE=0 run python3 "$BATS_TEST_DIRNAME/pty_keys.py" 24x100 \
        "$BATS_TEST_TMPDIR/bin/lxc-args" "CT-ID" '\r' "Hostname" '\r' "1 von 2" '\e[B\r' "Netzgröße" '192.168.1.50/24\r' "Gateway" '192.168.1.1\r' \
        "1 von 2" '\e[B\r' "1 von 2" '\e[B\r' "Domain" 'jf.example.org\r' "1 von 2" '\r' "Kontaktadresse" 'it@example.org\r' \
        "Backup-Ziel" '\r' "Backup-Passwort" '\r' "Erster" '\r' "E-Mail des" '\r' "Administratorpasswort" '\r' "installieren? [j/N]" 'j\r'
    [ "$status" -eq 0 ] || { echo "$output"; return 1; }
    grep -q "pct create 123 nas:vztmpl.* --rootfs tank:16 --net0 name=eth0,bridge=vmbr1,ip=192.168.1.50/24,gw=192.168.1.1," "$BATS_TEST_TMPDIR/calls"
}
