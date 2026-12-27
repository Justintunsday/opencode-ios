#!/bin/sh
# OpenCode iOS (rootful, iOS 13.0+) on-device smoke test.
# Usage: sh /usr/share/doc/opencode/device-smoke.sh
set -u

FAILURES=0
WARNINGS=0

ok()   { printf 'OK   %s\n' "$*"; }
bad()  { printf 'FAIL %s\n' "$*"; FAILURES=$((FAILURES + 1)); }
warn() { printf 'WARN %s\n' "$*"; WARNINGS=$((WARNINGS + 1)); }
have() { command -v "$1" >/dev/null 2>&1; }

printf 'OpenCode iOS rootful device smoke test\n'
printf 'kernel: %s\n' "$(uname -a 2>/dev/null || echo unknown)"
printf 'date:   %s\n\n' "$(date 2>/dev/null || echo unknown)"

RUNTIME_NODE=/usr/lib/node26/node
COMPAT=/usr/lib/node26/libios-posix-compat.dylib
runtime_node() {
    if [ -f "$COMPAT" ]; then
        DYLD_INSERT_LIBRARIES="$COMPAT${DYLD_INSERT_LIBRARIES:+:$DYLD_INSERT_LIBRARIES}" \
            "$RUNTIME_NODE" --single-threaded --no-warnings "$@"
    else
        "$RUNTIME_NODE" --single-threaded --no-warnings "$@"
    fi
}

SMOKE_DIR="$(mktemp -d "${HOME:-/var/mobile}/.opencode-ios-smoke.XXXXXX" 2>/dev/null || mktemp -d /tmp/.opencode-ios-smoke.XXXXXX)" || {
    printf 'FAIL cannot create temporary smoke-test directory\n'
    exit 1
}
cleanup() { rm -rf -- "$SMOKE_DIR" 2>/dev/null || true; }
trap cleanup EXIT INT TERM

[ -x "$RUNTIME_NODE" ] && ok "runtime present: $RUNTIME_NODE" || bad "missing runtime: $RUNTIME_NODE"
[ -f "$COMPAT" ] && ok "posix compat shim present: $COMPAT" || warn "missing posix compat shim: $COMPAT"
[ -f /usr/lib/opencode/cli/opencode.mjs ] && ok "CLI bundle present" || bad "missing /usr/lib/opencode/cli/opencode.mjs"
[ -x /usr/bin/opencode ] && ok "launcher present: /usr/bin/opencode" || bad "missing /usr/bin/opencode"
[ -f /usr/lib/opencode/cli/assets/@opentui/core-ios-arm64/libopentui.dylib ] && ok "OpenTUI renderer present" || bad "missing libopentui.dylib"
have opencode && ok "opencode in PATH: $(command -v opencode)" || bad "opencode not in PATH"
have sh && ok "sh in PATH: $(command -v sh)" || warn "sh not in PATH"

if [ -x "$RUNTIME_NODE" ]; then
    CAPS="$(runtime_node -e 'process.stdout.write([process.platform, typeof WebAssembly, process.config.variables.v8_enable_webassembly, typeof fetch, typeof Intl, typeof Intl.Segmenter].join(","))' 2>&1)"
    case "$CAPS" in
        ios,object,1,function,object,function) ok "runtime capabilities: $CAPS" ;;
        *) bad "unexpected runtime capabilities: $CAPS" ;;
    esac
    if runtime_node -e "new WebAssembly.Module(Buffer.from('0061736d01000000','hex'))" >/dev/null 2>&1; then
        ok "WebAssembly module compilation works"
    else
        bad "WebAssembly module compilation failed"
    fi
fi

VER="$(opencode --version 2>&1)" && ok "opencode --version: $VER" || bad "opencode --version failed: $VER"
HELP="$(opencode --help 2>&1)" && ok "opencode --help ($(printf '%s\n' "$HELP" | wc -l | tr -d ' ') lines)" || bad "opencode --help failed: $HELP"

printf '\n'
if [ "$FAILURES" -eq 0 ]; then
    printf 'DEVICE SMOKE TEST: PASS (offline checks only)\n'
    [ "$WARNINGS" -gt 0 ] && printf 'Warnings: %s\n' "$WARNINGS"
    exit 0
fi
printf 'DEVICE SMOKE TEST: FAIL (%s failing check(s))\n' "$FAILURES"
exit 1
