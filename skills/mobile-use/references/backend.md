# iOSRemoteBridge backend

The backend uses IRB1 over TLS with certificate pinning and H.264 video. Connect with the iOSRemoteBridge client. [Upstream source](https://github.com/Justintunsday/iOSRemoteBridge) · [Automation reference](https://github.com/Justintunsday/iOSRemoteBridge/blob/main/docs/AUTOMATION.md)

The 2026-11-05 integration used Python client commit `24e7a212eb3f4cd8602e884bdba02a54fa16a092`. The upstream `automation/requirements-mcp.txt` pins the optional SDK to `mcp==2.3.0`. The phone was already running an installation whose source revision was unknown. The iOS Control Bridge repository records the device tests in `docs/iosremote-computer-use.md`.

## Host setup

Use the existing device plugin and its private `client-config.json`, a compatible Python environment, and the backend checkout. Pass the pairing file by path and keep its token in that file.

Install the optional upstream SDK in an isolated environment. The iOS Control Bridge launcher works from any working directory.

```text
PYTHON_ABSOLUTE_PATH ICB_ROOT/tools/run_iosremote_mcp.py --bridge-root IRB_ROOT --config PRIVATE_CLIENT_CONFIG --control
```

Use absolute paths for the interpreter, launcher, backend checkout, and pairing file. The launcher hands off to the upstream stdio MCP server. Omit `--control` for viewing mode. The first device call, such as `get_device_info` or `get_screen_frame`, establishes the phone connection. Initialization and tool discovery can run while the phone is offline.

## Codex and OpenCode

Merge this server entry into the existing Codex `config.toml`.

```toml
[mcp_servers.iosremote]
command = "PYTHON_ABSOLUTE_PATH"
args = ["ICB_ROOT/tools/run_iosremote_mcp.py", "--bridge-root", "IRB_ROOT", "--config", "PRIVATE_CLIENT_CONFIG", "--control"]
tool_timeout_sec = 80
```

For OpenCode, merge the following entry into `mcp` in the existing `opencode.json` or `opencode.jsonc`.

```json
{
  "mcp": {
    "iosremote": {
      "type": "local",
      "command": ["PYTHON_ABSOLUTE_PATH", "ICB_ROOT/tools/run_iosremote_mcp.py", "--bridge-root", "IRB_ROOT", "--config", "PRIVATE_CLIENT_CONFIG", "--control"],
      "enabled": true,
      "timeout": 80000
    }
  }
}
```

Verify MCP initialization and tool discovery with the configured launch command, then reload the client. OpenCode 2.0.26 accepted this configuration and normalized it to `mcp.servers`, `disabled:false`, and separate catalog and execution timeouts. Use `opencode reload` after changing the configuration of an existing process, then check `iosremote` in `opencode mcp list`. Verify the phone session with a device call.

Install the shared skill at `~/.agents/skills/mobile-use`. Check for duplicates across the client's discovery directories. [Codex MCP](https://learn.chatgpt.com/docs/extend/mcp) · [Codex skills](https://learn.chatgpt.com/docs/build-skills) · [OpenCode MCP](https://opencode.ai/docs/mcp-servers/) · [OpenCode skills](https://opencode.ai/docs/skills/)

## Troubleshoot connections and screenshots

1. **Tool startup.** Start with the server named in the error. If Codex reports a `codex_apps` handshake failure such as `-32603`, use `iosremote`'s `get_device_info` to check the phone separately. If `iosremote` is missing or fails to start, check its effective `command`, `args`, and working directory. When using the launcher, `--bridge-root` identifies the backend checkout it loads. Verify `initialize` and `tools/list` using that configuration. After changing backend code, start a fresh adapter process and retest.
2. **Device session.** Call `get_device_info` or `get_screen_frame` to check the actual phone connection. The phone daemon has a two-second cooldown after a session ends. With the reconnect fix, the Python client retries the TLS handshake once after three seconds if the connection resets or ends prematurely during that handshake. The fixed SDK adapter also replaces a known failed session before the next call. If an older adapter gets a reset immediately after disconnecting, wait about three seconds and try one read-only call. If it still fails, use the error to check device reachability, session ownership, lock state, and the pairing file passed to `--config`. For a certificate pin mismatch, verify the original pairing and keep certificate pinning enabled.
3. **Session ownership and lock state.** Release your own stale session by calling `disconnect()` through the adapter that holds it. If another client holds the session, wait for its owner to release it. With lock-screen viewing negotiated, the phone can continue showing the screen while input is suspended. Older versions may disconnect when the phone locks. To resume control, have the user unlock normally, then take a new screenshot.
4. **Image delivery.** Confirm that the JPEG is visible to the model. When invoking the tool through Codex's `functions.exec`, pass the returned `type: "image"` content block to `image(block)`. If you only see status, dimensions, or Base64 text, troubleshoot image delivery before proceeding.

Historical device tests used an iPhone SE (2nd generation) with iOS 16.1.1. On 2026-12-02, the configured Codex launch command completed four rounds of connecting, receiving JPEG content blocks, and disconnecting. The first call after a cached session failed also recovered. On-device OpenCode 2.2.5 previously displayed images to the model and used them to guide actions. Verify image visibility and actions in the current client and session.

## On-device Python 3.9

The tested jailbroken phone has Python 3.9.9. MCP SDK 2.3.0 requires Python 3.10 or later. Add `--stdlib` to use the standard-library transport. The newer launcher delegates to the upstream `automation/mcp_stdio.py`, which shares the tool catalog and argument validation with the SDK adapter. The packaged entry point is shown below. The original `tools/run_iosremote_mcp.py` remains a compatibility entry point.

```text
python3 -B ICB_ROOT/bin/iosctl iosremote --bridge-root IRB_ROOT --config PRIVATE_CLIENT_CONFIG --stdlib
```

This transport uses the same pinned TLS connection and existing pairing over stdio. With older backends, the launcher can fall back to the ten-tool compatibility adapter in the source tree and prints an upgrade notice to stderr.

The corresponding native stdlib and SDK adapters expose 14 tools, including performance stats, double tap, long press, and experimental app launch. Check the catalog in the current process and verify the actions you use. `insert_text` also requires support in the installed device plugin. Check `input_diagnostics.literal_text_ready`. Viewing mode allows inspection tools. The host and phone both validate coordinates, durations, and text limits. Use the skill's observation and recovery workflow if an action fails.

Use `iosctl opencode setup` to preview the configuration. Add `--apply` to back up and merge the existing configuration. Use `iosctl opencode doctor` to check the handshake and catalog, then verify device and screenshot delivery with read-only calls. OpenCode iOS offers the same entry point through `opencode-ios-bridge`. The iOS Control Bridge repository's `docs/opencode-integration.md` covers paths, root and mobile user contexts, and validation scope.

On-device OpenCode 2.2.5 uses its own user configuration paths. Find them with `opencode debug paths` and `opencode debug config`. The tested plugin listens on the device's Wi-Fi address. Keep the address and pairing file in private local configuration. Run `opencode reload` and check `opencode mcp list` on the phone to verify the mobile host.
