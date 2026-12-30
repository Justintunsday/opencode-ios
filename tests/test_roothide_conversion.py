"""Run the converter against synthetic archives without executing their payloads."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging/verify"))
try:
    from deb_archive import build_deb, read_deb, sha256
finally:
    sys.path.pop(0)


class ConversionTests(unittest.TestCase):
    def test_pinned_metadata_and_relocation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, output, pin = root / "in.deb", root / "out", root / "pins.json"
            pins = dict(node_package_version="26.13.0-2", opencode_version="2.6.7-2",
                        cli_sha256=sha256(b"cli"), renderer_sha256=sha256(b"renderer"),
                        source_date_epoch=1700000000)
            pin.write_text(json.dumps(pins))
            prefix = "var/jb/usr/lib/opencode/cli/"
            files = {prefix + "opencode.mjs": (b"cli", 0o644),
                     prefix + "assets/@opentui/core-ios-arm64/libopentui.dylib": (b"renderer", 0o755)}
            fields = dict(Package="opencode", Version=pins["opencode_version"],
                          Architecture="iphoneos-arm64", Description="rootless fixture",
                          Depends="firmware (>= 15.0), node26 (= 26.13.0-2)")

            def convert(**changes):
                control = "".join(f"{k}: {v}\n" for k, v in {**fields, **changes}.items())
                source.write_bytes(build_deb(control.encode(), files, {}, pins["source_date_epoch"]))
                return subprocess.run([sys.executable, ROOT / "scripts/package-roothide.py",
                                       source, output, "--pin", pin],
                                      text=True, capture_output=True, timeout=30)

            for changes, reason in [({"Version": "2.6.7-1"}, "Unexpected opencode version"),
                                    ({"Depends": "node26"}, "Unexpected OpenCode runtime dependency"),
                                    ({"Architecture": "iphoneos-arm64e"}, "Expected a rootless")]:
                result = convert(**changes)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(reason, result.stderr)
                self.assertFalse(output.exists())
            result = convert()
            self.assertEqual(result.returncode, 0, result.stderr)
            meta, payload, _ = read_deb(output / "opencode_2.6.7-2_iphoneos-arm64e.deb")
            self.assertEqual(meta["Architecture"], "iphoneos-arm64e")
            self.assertEqual(meta["Depends"], fields["Depends"])
            self.assertEqual(payload, {k.removeprefix("var/jb/"): v for k, v in files.items()})
