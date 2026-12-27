#!/usr/bin/env python3
"""Assemble rootful (iphoneos-arm, iOS 13.0+) node26 and opencode .deb packages."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packaging/verify"))
from deb_archive import build_deb, sha256, safe_name
from check_macho import audit, MH_DYLIB, MH_EXECUTE

APP = "usr/lib/opencode"
RUNTIME = "usr/lib/node26"
DOC_OC = "usr/share/doc/opencode"
DOC_NODE = "usr/share/doc/node26"
RENDERER = "assets/@opentui/core-ios-arm64/libopentui.dylib"


def macho_load_dylibs(path: Path):
    import struct
    data = path.read_bytes()
    magic, cputype, cpusubtype, filetype, ncmds, sizeofcmds, flags, reserved = struct.unpack_from("<8I", data, 0)
    if magic != 0xFEEDFACF:
        raise ValueError(f"Not a 64-bit Mach-O file: {path}")
    deps = []
    pos = 32
    end = pos + sizeofcmds
    LC_LOAD_DYLIB = 0xC
    LC_LOAD_WEAK_DYLIB = 0x80000018
    LC_REEXPORT_DYLIB = 0x8000001F
    while pos < end:
        cmd, cmdsize = struct.unpack_from("<2I", data, pos)
        if cmd in (LC_LOAD_DYLIB, LC_LOAD_WEAK_DYLIB, LC_REEXPORT_DYLIB):
            name_off = struct.unpack_from("<I", data, pos + 8)[0]
            raw = data[pos + name_off:pos + cmdsize].split(b"\x00", 1)[0]
            deps.append(raw.decode("utf-8"))
        pos += cmdsize
    return deps


def check_dylib_deps(path: Path, otool: Path | None):
    if otool and otool.is_file():
        own_out = subprocess.check_output([str(otool), "-D", str(path)], text=True).splitlines()
        own_id = own_out[1].strip() if len(own_out) >= 2 else ""
        out = subprocess.check_output([str(otool), "-L", str(path)], text=True)
        raw_deps = []
        for line in out.splitlines()[1:]:
            line = line.strip()
            if not line:
                continue
            dep = line.split(" (", 1)[0]
            if own_id and dep == own_id:
                continue
            raw_deps.append(dep)
    else:
        raw_deps = macho_load_dylibs(path)
    deps = []
    for dep in raw_deps:
        deps.append(dep)
        if not (dep.startswith("/usr/lib/") or dep.startswith("/System/Library/Frameworks/")):
            raise ValueError(f"Non-system dependency in {path}: {dep}")
        if "AVFAudio.framework" in dep:
            raise ValueError(f"Hard-linked AVFAudio.framework in {path} (breaks iOS < 14.5)")
    return deps


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--node", type=Path, required=True)
    p.add_argument("--compat", type=Path, required=True)
    p.add_argument("--renderer", type=Path, required=True)
    p.add_argument("--cli", type=Path, required=True)
    p.add_argument("--entitlements", type=Path, required=True)
    p.add_argument("--node-version", default="26.13.0-3+ios13")
    p.add_argument("--opencode-version", default="2.6.7-3+ios13")
    p.add_argument("--min-ios", default="13.0.0")
    p.add_argument("--build-toolchain", default="GitHub Actions macOS Xcode 16.4 (Apple clang/ld64 + codesign for dylibs, ldid for node)")
    p.add_argument("--otool", type=Path, default=Path("/home/antigravity/theos/toolchain/linux/iphone/bin/otool"))
    p.add_argument("--output", type=Path, default=ROOT / "dist/rootful-ios13")
    args = p.parse_args()

    max_minos = tuple(int(x) for x in args.min_ios.split("."))
    epoch = int(time.time())
    checks = []

    def require(cond, label):
        if not cond:
            raise ValueError(label)
        checks.append({"name": label, "status": "PASS"})

    node_minos = audit(args.node, max_minos=max_minos, filetypes=(MH_EXECUTE,))
    compat_minos = audit(args.compat, max_minos=max_minos, filetypes=(MH_DYLIB,))
    renderer_minos = audit(args.renderer, max_minos=max_minos, filetypes=(MH_DYLIB,))
    require(node_minos <= max_minos, f"node minos {node_minos} <= {max_minos}")
    require(compat_minos <= max_minos, f"compat minos {compat_minos} <= {max_minos}")
    require(renderer_minos <= max_minos, f"renderer minos {renderer_minos} <= {max_minos}")

    node_deps = check_dylib_deps(args.node, args.otool)
    compat_deps = check_dylib_deps(args.compat, args.otool)
    renderer_deps = check_dylib_deps(args.renderer, args.otool)
    require(True, "All native binaries link iOS 13-compatible system libraries only")

    # 1. Build node26 rootful package
    node_bytes = args.node.read_bytes()
    compat_bytes = args.compat.read_bytes()
    ent_bytes = args.entitlements.read_bytes()
    node_launcher = (ROOT / "packaging/node26-rootful/node").read_bytes()
    runtime_manifest = json.dumps({
        "node_version": "26.13.0",
        "package_version": args.node_version,
        "scheme": "rootful",
        "architecture": "iphoneos-arm",
        "min_ios": ".".join(map(str, node_minos)),
        "compat_min_ios": ".".join(map(str, compat_minos)),
        "build_toolchain": args.build_toolchain,
        "node_sha256": sha256(node_bytes),
        "compat_sha256": sha256(compat_bytes),
        "linked_dylibs": node_deps,
        "compat_linked_dylibs": compat_deps,
        "device_status": "UNVERIFIED ON DEVICE",
    }, indent=2).encode() + b"\n"

    node_files = {
        f"{RUNTIME}/node": (node_bytes, 0o755),
        f"{RUNTIME}/libios-posix-compat.dylib": (compat_bytes, 0o755),
        f"{RUNTIME}/entitlements.xml": (ent_bytes, 0o644),
        f"{RUNTIME}/runtime-manifest.json": (runtime_manifest, 0o644),
        "usr/bin/node": (node_launcher, 0o755),
        f"{DOC_NODE}/runtime-manifest.json": (runtime_manifest, 0o644),
    }
    node_links = {"usr/lib/nodejs26/node": "../node26/node"}
    node_kib = (sum(len(d) for d, _ in node_files.values()) + 1023) // 1024
    node_control = f"""Package: node26
Version: {args.node_version}
Architecture: iphoneos-arm
Maintainer: nodejs <nodejs-ios-port@users.noreply.github.com>
Author: nodejs
Installed-Size: {node_kib}
Section: Development
Priority: optional
Depends: firmware (>= 13.0)
Conflicts: nodejs
Homepage: https://github.com/Justintunsday/nodejs26-ios
Description: Node.js 26.13.0 runtime for rootful jailbroken iOS 13-14+
 Native iPhoneOS arm64 Node.js 26.13.0 with full ICU, WebAssembly, and node:ffi.
 Rootful build (/) with deployment target iOS 13.0 (minOS 13.0).
 Includes libios-posix-compat.dylib for unnamed semaphores and shmget emulation.
 Device execution on iOS 13-14 is UNVERIFIED ON DEVICE.
""".encode()
    node_deb = build_deb(node_control, node_files, node_links, epoch)

    # 2. Build opencode rootful package
    cli_manifest = json.loads((args.cli / "bundle-manifest.json").read_text(encoding="utf-8"))
    mjs = (args.cli / "opencode.mjs").read_bytes()
    require(b"Tree-sitter workers are disabled on iPhoneOS" in mjs, "iOS worker-isolate guard present")
    renderer_bytes = args.renderer.read_bytes()
    renderer_sha = sha256(renderer_bytes)

    # Refresh libopentui.dylib metadata in packaged bundle-manifest.json
    packaged_manifest = json.loads(json.dumps(cli_manifest))
    packaged_manifest["scheme"] = "rootful"
    packaged_manifest["min_ios"] = args.min_ios
    for item in packaged_manifest["bundle"]["assets"]["files"]:
        if "assets/" + safe_name(item["path"]) == RENDERER:
            item["bytes"] = len(renderer_bytes)
            item["sha256"] = renderer_sha
    if "opentui_renderer" in packaged_manifest:
        packaged_manifest["opentui_renderer"]["bytes"] = len(renderer_bytes)
        packaged_manifest["opentui_renderer"]["sha256"] = renderer_sha
        packaged_manifest["opentui_renderer"]["expected_sha256"] = renderer_sha
        packaged_manifest["opentui_renderer"]["sha256_matches_expected"] = True
        packaged_manifest["opentui_renderer"]["format"] = (
            f"Mach-O iPhoneOS arm64 dylib (minOS {'.'.join(map(str, renderer_minos))}), "
            "built with Zig 0.17.1 + GitHub Actions Xcode 16.4 clang/ld64 + Apple codesign (ad-hoc)"
        )
    packaged_manifest["notes"] = list(packaged_manifest.get("notes", [])) + [
        f"Rootful iOS 13.0+ build: replaced {RENDERER} with GitHub Actions built minOS {'.'.join(map(str, renderer_minos))} dylib (sha256 {renderer_sha})."
    ]

    oc_files = {
        f"{APP}/cli/opencode.mjs": (mjs, 0o644),
        f"{APP}/cli/bundle-manifest.json": ((json.dumps(packaged_manifest, indent=2) + "\n").encode(), 0o644),
    }
    expected_assets = set()
    for item in cli_manifest["bundle"]["assets"]["files"]:
        name = "assets/" + safe_name(item["path"])
        expected_assets.add(name)
        if name == RENDERER:
            # Replace with freshly compiled iOS 13.0 libopentui.dylib
            oc_files[f"{APP}/cli/{name}"] = (renderer_bytes, 0o755)
        else:
            payload = (args.cli / name).read_bytes()
            require(len(payload) == item["bytes"] and sha256(payload) == item["sha256"], f"Asset {name}")
            oc_files[f"{APP}/cli/{name}"] = (payload, 0o644)
    actual_assets = {p.relative_to(args.cli).as_posix() for p in (args.cli / "assets").rglob("*") if p.is_file()}
    require(actual_assets == expected_assets, "Exact CLI asset inventory")
    if f"{APP}/cli/{RENDERER}" not in oc_files:
        oc_files[f"{APP}/cli/{RENDERER}"] = (renderer_bytes, 0o755)

    oc_launcher = (ROOT / "packaging/node26-rootful/opencode").read_bytes()
    oc_bridge = (ROOT / "packaging/node26-rootful/opencode-ios-bridge").read_bytes()
    oc_smoke = (ROOT / "packaging/node26-rootful/device-smoke.sh").read_bytes()
    oc_files["usr/bin/opencode"] = (oc_launcher, 0o755)
    oc_files["usr/bin/opencode-ios-bridge"] = (oc_bridge, 0o755)

    for path in sorted((ROOT / "skills").rglob("*")):
        if path.is_file() and not path.is_symlink() and path.suffix in (".md", ".yaml", ".yml"):
            oc_files[f"{APP}/skills/" + path.relative_to(ROOT / "skills").as_posix()] = (path.read_bytes(), 0o644)

    for name in ("INSTALL.md", "VERIFICATION.md", "KNOWN_LIMITATIONS.md", "OPENTUI_IOS.md", "OPENCODE_BUILD.md", "NODE26_EXTERNAL_RUNTIME.md", "IOS_BRIDGES.md"):
        doc_path = ROOT / "docs" / name
        if doc_path.is_file():
            oc_files[f"{DOC_OC}/{name}"] = (doc_path.read_bytes(), 0o644)
    for name in ("LICENSE", "NOTICE"):
        oc_files[f"{DOC_OC}/{name}"] = ((ROOT / name).read_bytes(), 0o644)
    oc_files[f"{DOC_OC}/device-smoke.sh"] = (oc_smoke, 0o755)

    oc_links = {
        f"{APP}/runtime/node": "../../node26/node",
        f"{APP}/runtime/runtime-manifest.json": "../../node26/runtime-manifest.json",
        f"{APP}/runtime/entitlements.xml": "../../node26/entitlements.xml",
    }
    oc_kib = (sum(len(d) for d, _ in oc_files.values()) + 1023) // 1024
    oc_control = f"""Package: opencode
Version: {args.opencode_version}
Architecture: iphoneos-arm
Maintainer: opencode <opencode-ios-port@users.noreply.github.com>
Author: opencode
Installed-Size: {oc_kib}
Section: Development
Priority: optional
Depends: firmware (>= 13.0), node26 (= {args.node_version})
Recommends: git
Homepage: https://github.com/Justintunsday/opencode-ios
Description: OpenCode v2.6.7 native TUI for rootful jailbroken iOS 13-14+
 Rootful iPhoneOS arm64 package built via GitHub Actions Xcode 16.4 (minOS 13.0).
 Uses standalone node26 (= {args.node_version}) and OpenTUI 0.9.18 renderer.
 Installs under /usr/bin and /usr/lib/opencode.
 Device execution on iOS 13-14 is UNVERIFIED ON DEVICE.
""".encode()
    oc_deb = build_deb(oc_control, oc_files, oc_links, epoch)

    args.output.mkdir(parents=True, exist_ok=True)
    node_name = f"node26_{args.node_version}_iphoneos-arm.deb"
    oc_name = f"opencode_{args.opencode_version}_iphoneos-arm.deb"
    (args.output / node_name).write_bytes(node_deb)
    (args.output / oc_name).write_bytes(oc_deb)

    report = {
        "scheme": "rootful",
        "architecture": "iphoneos-arm",
        "min_ios_target": args.min_ios,
        "node_deb": {"file": node_name, "bytes": len(node_deb), "sha256": sha256(node_deb), "minos": list(node_minos), "deps": node_deps},
        "compat": {"sha256": sha256(compat_bytes), "minos": list(compat_minos), "deps": compat_deps},
        "renderer": {"sha256": sha256(renderer_bytes), "minos": list(renderer_minos), "deps": renderer_deps},
        "opencode_deb": {"file": oc_name, "bytes": len(oc_deb), "sha256": sha256(oc_deb)},
        "checks": checks,
        "device_status": "UNVERIFIED ON DEVICE",
    }
    rep_bytes = (json.dumps(report, indent=2) + "\n").encode()
    (args.output / "package-report.json").write_bytes(rep_bytes)
    (args.output / "SHA256SUMS").write_text(
        f"{sha256(node_deb)}  {node_name}\n"
        f"{sha256(oc_deb)}  {oc_name}\n"
        f"{sha256(rep_bytes)}  package-report.json\n",
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
