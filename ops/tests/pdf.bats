#!/usr/bin/env bats
# Optional PDF conversion (JF_PDF): off by default, never in the way of the application.
load helpers

setup() {
    jf_source_libs
    jf_minimal_install compose
    mkdir -p "$JFCTL_OPT/current/ops/compose"
    cp "$OPS_DIR/compose/compose.yml" "$JFCTL_OPT/current/ops/compose/"
    : >"$BATS_TEST_TMPDIR/calls"
    jf_stub docker 'echo "$*" >>"$BATS_TEST_TMPDIR/calls"; [[ "$*" == *"up -d --no-deps pdf"* && -n "${PDF_BROKEN:-}" ]] && exit 1; exit 0'
}

@test "off by default: no container, no address for the application" {
    run "$OPS_DIR/jfctl" start
    [ "$status" -eq 0 ]
    ! grep -q "up -d --no-deps pdf" "$BATS_TEST_TMPDIR/calls"
    run "$OPS_DIR/jfctl" config set JF_TIMEZONE Europe/Berlin
    [ "$status" -eq 0 ]
    ! grep -q JF_PDF_SERVICE_URL "$JFCTL_ETC/compose.env"
}

@test "on: container starts and the application gets its address" {
    run "$OPS_DIR/jfctl" config set JF_PDF on
    [ "$status" -eq 0 ]
    grep -qx "JF_PDF_SERVICE_URL=http://pdf:3000" "$JFCTL_ETC/compose.env"
    run "$OPS_DIR/jfctl" start
    [ "$status" -eq 0 ]
    grep -q -- "--profile pdf up -d --no-deps pdf" "$BATS_TEST_TMPDIR/calls"
}

@test "switching off removes container and address" {
    "$OPS_DIR/jfctl" config set JF_PDF on
    "$OPS_DIR/jfctl" config set JF_PDF off
    ! grep -q JF_PDF_SERVICE_URL "$JFCTL_ETC/compose.env"
    run "$OPS_DIR/jfctl" start
    [ "$status" -eq 0 ]
    grep -q -- "--profile pdf rm -sf pdf" "$BATS_TEST_TMPDIR/calls"
}

@test "a broken conversion does not keep the application down" {
    "$OPS_DIR/jfctl" config set JF_PDF on
    PDF_BROKEN=1 run "$OPS_DIR/jfctl" start
    [ "$status" -eq 0 ]
    [[ $output == *"PDF-Umwandlung startet nicht"* ]]
}

@test "unknown values are refused" {
    run "$OPS_DIR/jfctl" config set JF_PDF vielleicht
    [ "$status" -eq "$EX_USAGE" ]
    [[ $output == *"JF_PDF muss on oder off sein"* ]]
}
