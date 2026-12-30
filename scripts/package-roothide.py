#!/usr/bin/env python3
"""Repackage a verified rootless CLI or runtime for RootHide's randomized bootstrap."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging/verify"))
from deb_archive import build_deb, read_deb, sha256

HEADER = b"""#!/bin/sh
# Resolve the active bootstrap at launch, including after a re-jailbreak.
if command -v jbroot >/dev/null 2>&1; then
    OC_ROOT=$(jbroot / 2>/dev/null || jbroot 2>/dev/null || true)
fi
case "${OC_ROOT:-}" in
    /*) ;;
    *) OC_ROOT=$(CDPATH= cd -P "$(dirname "$0")/../.." && pwd -P) || exit 1 ;;
esac
OC_ROOT=${OC_ROOT%/}
export OPENCODE_IOS_PREFIX="$OC_ROOT"
case "${HOME:-}" in
    /var/mobile|/var/root) HOME="$OC_ROOT$HOME"; export HOME ;;
esac
case "${TMPDIR:-}" in
    ""|/tmp|/tmp/|/var/tmp|/var/tmp/) TMPDIR="$OC_ROOT/tmp"; export TMPDIR ;;
esac
"""

def convert(source, output, pins):
    fields, files, links = read_deb(source)
    package = fields["Package"]
    if fields["Architecture"] != "iphoneos-arm64" or package not in ("opencode", "node26"):
        raise ValueError("Expected a rootless OpenCode or node26 package")
    expected_version = pins["node_package_version" if package == "node26" else "opencode_version"]
    if fields.get("Version") != expected_version:
        raise ValueError(f"Unexpected {package} version")
    if package == "node26":
        if sha256(source.read_bytes()) != pins["node_package_sha256"]:
            raise ValueError("Unexpected node26 package")
    else:
        dependency = f"firmware (>= 15.0), node26 (= {pins['node_package_version']})"
        if fields.get("Depends") != dependency:
            raise ValueError("Unexpected OpenCode runtime dependency")
        for name, key in (("opencode.mjs", "cli_sha256"),
                          ("assets/@opentui/core-ios-arm64/libopentui.dylib", "renderer_sha256")):
            if sha256(files["var/jb/usr/lib/opencode/cli/" + name][0]) != pins[key]:
                raise ValueError(name)
    if not all(k.startswith("var/jb/usr/") for k in (*files, *links)):
        raise ValueError("Unexpected layout")
    relocated = {}
    for path, (data, mode) in files.items():
        name = path.removeprefix("var/jb/")
        if data.startswith(b"#!/var/jb/bin/sh\n"):
            body = data.split(b"\n", 1)[1]
            body = body.replace(b'PREFIX="${OPENCODE_IOS_PREFIX:-/var/jb}"', b'PREFIX="$OC_ROOT"')
            data = HEADER + body.replace(b"/var/jb", b"${OC_ROOT}")
        relocated[name] = (data, mode)
    symlinks = {k.removeprefix("var/jb/"): v for k, v in links.items()}
    fields["Architecture"] = "iphoneos-arm64e"
    fields["Description"] = fields["Description"].replace("rootless", "RootHide") + " (RootHide)"
    control = "".join(f"{k}: {v}\n" for k, v in fields.items()).encode()
    output.mkdir(parents=True, exist_ok=True)
    dest = output / f"{package}_{fields['Version']}_iphoneos-arm64e.deb"
    dest.write_bytes(build_deb(control, relocated, symlinks, int(pins["source_date_epoch"])))
    if read_deb(dest) != (fields, relocated, symlinks):
        raise ValueError("Package round trip failed")
    print(sha256(dest.read_bytes()), dest)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pin", type=Path, default=ROOT / "packaging/node26-dependent/pins.json")
    args = parser.parse_args()
    convert(args.source, args.output, json.loads(args.pin.read_text()))
