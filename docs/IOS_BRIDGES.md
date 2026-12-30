# Optional iOS bridge integration

[Control API](https://github.com/Justintunsday/ios-control-bridge) supplies
fixed system-service operations. [iOSRemoteBridge](https://github.com/Justintunsday/iOSRemoteBridge)
supplies paired screenshots and UI input. OpenCode can use both from the same
session. Its provider and runtime configuration remain independent.

New packages include the optional `opencode-ios-bridge` command. Install Python
3.9+ and updated bridge sources/packages separately, and retain the private
pairing JSON from an existing iOSRemoteBridge installation. New upstream
iOSRemoteBridge packages include the Python backend under
`/var/jb/usr/lib/iosremotebridge-opencode`; an absolute checkout path is also supported.

Use `opencode debug paths` / `opencode debug config` to locate the actual server
configuration. A root-owned server can use a different home from its terminal
client. Preview setup first:

```sh
opencode-ios-bridge setup \
  --bridge-root /absolute/iOSRemoteBridge \
  --config /private/path/client-config.json \
  --opencode-config /actual/config/opencode.jsonc \
  --control
```

Append `--apply` to save. Omit `--control` for viewing only. Existing providers,
other MCP servers, instruction paths and unrelated JSONC comments are retained.
Changes have backups; repeated identical setup is a no-op. A conflicting server
name requires another `--server-name`.

The Control API package defaults to `/var/jb/usr/lib/ios-control-bridge`.
For a checkout, use `opencode-ios-bridge --icb-root /absolute/ios-control-bridge
setup ...`. `IOS_CONTROL_BRIDGE_ROOT` and `IOS_BRIDGE_PYTHON` override that root
and `/var/jb/usr/bin/python3` respectively. If this command is not yet installed,
run `python3 -B /absolute/ios-control-bridge/bin/iosctl opencode setup ...`.

Reload the OpenCode server and reopen its client after setup. For the optional
root server, restart the service after changing its configuration. Run
`opencode mcp list`, then check the integration with the same paths:

```sh
opencode-ios-bridge doctor \
  --bridge-root /absolute/iOSRemoteBridge \
  --config /private/path/client-config.json \
  --opencode-config /actual/config/opencode.jsonc
```

Doctor checks configuration, a real lazy MCP handshake, the 14-tool catalog and
local `iosctl` capabilities. It does not connect to or modify the phone.
Observe actual device info and an image through the model before claiming the
remote UI works. System-service readiness describes the machine running the
server; a desktop's `not_ios` is not the paired phone's state.

The generated instructions select fixed iosctl operations for supported services
and visual tools for visible UI tasks. Keep the screenshot → action → fresh
observation sequence, verify service writes by readback and release the single
remote session when finished. Setup does not enable root execution or Siri.

See the [full setup and validation contract](https://github.com/Justintunsday/ios-control-bridge/blob/main/docs/opencode-integration.md).

## Bundled skills

The Node 26 package includes **Mobile-use** under
`/var/jb/usr/lib/opencode/skills/mobile-use`. The CLI discovers `mobile-use`
by default and can select it for paired iPhone screen and input tasks.
To use it, start OpenCode from the upgraded package and ask for the current
screen or another iPhone UI task. Device operations use the configured
`iosremote` MCP server and existing pairing.

This package also contains `opencode-ios` under
`/var/jb/usr/lib/opencode/skills/opencode-ios`. For additional skills, add
their directories to the existing `skills` array. iOSRemoteBridge ships a
compatible visual skill at
`/var/jb/usr/lib/iosremotebridge-opencode/skills/mobile-use`.
Use one copy for visual tasks. The files, including references and metadata,
are owned by the packages.

## Offline package checks

On Linux, extract one matching set of Personal Agent, Control API,
iOSRemoteBridge mobile-use, OpenCode and node26 packages into a fresh
temporary directory with `dpkg-deb -x`. Use a separate directory for each
architecture. Extraction runs no installer scripts. Set `IOS_BRIDGE_TEST_LAUNCHER`
to the absolute path of the extracted launcher and run
`python3 tests/test_ios_bridge.py LauncherTests.test_extracted_packages`.

| Architecture | Launcher relative to extraction root | Remote Python backend |
| --- | --- | --- |
| iphoneos-arm64 | var/jb/usr/bin/opencode-ios-bridge | var/jb/usr/lib/iosremotebridge-opencode |
| iphoneos-arm64e | usr/bin/opencode-ios-bridge | usr/lib/iosremotebridge-opencode |

The test checks daemon paths, invokes the packaged shell launcher with host
Python, and runs setup and doctor against a disposable JSONC file and an
unusable pairing placeholder. It checks the MCP catalog and verifies that
the session stays disconnected. It does not run the Mach-O files, test
private APIs or establish device compatibility.
