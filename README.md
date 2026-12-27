# OpenCode for iOS

**Target support: iOS 15.0–27** on jailbroken devices with a compatible Rootless or RootHide environment.

iOS 15.0 is the minimum deployment target for all three native components. We tested this release on iOS 26.6.2 (23G90) in vPhone. Compatibility with other versions, including iOS 27, remains unverified.

Run [OpenCode](https://github.com/anomalyco/opencode) in a terminal on a jailbroken iPhone. This release packages OpenCode **2.6.7** with a full-screen interface that fits above the on-screen keyboard. The CLI and its local server run on the phone. Model requests use the provider you select.

**iOS package 2.6.7-2** · Node.js 26.13.0 · OpenTUI 0.9.18

<p>
  <img src="docs/images/ios26-home.png" width="300" alt="OpenCode ready for input in iGhostVT with the iOS keyboard open">
  <img src="docs/images/ios26-models.png" width="300" alt="OpenCode model picker with a search field and a list of available models">
</p>

Captured in iGhostVT on a RootHide vPhone running iOS 26.6.2 (23G90).

## Download

Choose the archive for your **jailbreak environment**. Both archives contain two Debian packages and a checksum file. Keep the packages from the same archive together.

| Environment | Debian architecture | Release archive |
| --- | --- | --- |
| RootHide | `iphoneos-arm64e` | [Download RootHide](https://github.com/Justintunsday/opencode-ios/releases/download/v2.6.7-ios.2-node26/OpenCode-2.6.7-2-RootHide.zip) |
| Rootless | `iphoneos-arm64` | [Download Rootless](https://github.com/Justintunsday/opencode-ios/releases/download/v2.6.7-ios.2-node26/OpenCode-2.6.7-2-Rootless.zip) |

Check the downloaded ZIP against the [SHA-256 checksums](https://github.com/Justintunsday/opencode-ios/releases/download/v2.6.7-ios.2-node26/SHA256SUMS-2.6.7-2.txt) before installing.

If you are unsure which archive to use, run `dpkg --print-architecture` in your iPhone terminal and match the result to the table.

## Install and run

1. Extract the ZIP. If you already have Node.js installed, check which package owns the `node` command before replacing it. Avoid forcing a file overwrite.
2. In Sileo, install **node26 26.13.0-2** first, then **opencode 2.6.7-2**. You can also queue both packages in one transaction.
3. Open a UTF-8 terminal as the regular `mobile` user. Change to your project directory and run the following commands.

```sh
node --version
opencode --version
opencode
```

The version commands should print `v26.13.0` and `opencode2-node v2.6.7`. Wait for **Ready** in the upper-right corner. A cold start on vPhone can take over a minute.

Enter `/models` to choose a model. Use `/connect` if your provider requires credentials. Type a prompt and press Enter to send it.

| Action | Command or key |
| --- | --- |
| Show available commands | `/` |
| Browse sessions or start a new one | `/sessions` or `/new` |
| Insert a line break | Ctrl+J |
| Close a menu | Esc |
| Quit | `/exit` |

For a readable layout, leave at least 40 columns and 12 rows visible above the keyboard. Below 24 columns or 8 rows, OpenCode asks you to resize the terminal.

## What we tested

| Environment | Result |
| --- | --- |
| RootHide on iOS 26.6.2 | Installed both packages with `dpkg`, verified the installed files, and launched OpenCode as `mobile`. The interface reached Ready, opened the model picker, and returned to the prompt. |
| Rootless packages on the same VM | Extracted both packages into a temporary directory and ran the launcher through `sh` with `OPENCODE_IOS_PREFIX`. Version, help, the model picker, and `/exit` worked in an SSH terminal. Installation on a native Rootless device remains unverified. |
| Build hosts | The mobile test suite passed all 37 tests. CI checked the renderer, ran CLI smoke tests, and validated both Debian package layouts. |

The release archives contain the [locally built CLI](packaging/node26-dependent/pins-windows-267.json) used for the device tests above. The [macOS CI build](packaging/node26-dependent/pins.json) has a different CLI hash and uses the same Node.js runtime and signed iPhoneOS renderer.

The VM timed out while refreshing the online model catalog. The model picker still opened. We did not test provider sign-in, live model responses, or a physical iPhone.

## Troubleshooting

- **The terminal stays blank during startup.** Each local session starts a private server. The CLI allows up to 180 seconds for it to become ready. If startup fails, check both version commands and confirm that the packages match your bootstrap.
- **The interface asks you to resize.** Reduce the terminal font size, hide the keyboard, or rotate the phone.
- **A project command is missing.** Install `git` or `ripgrep` separately if your workflow needs them. The runtime does not include `npm` or `npx`.
- **Changes to a bundled skill do not appear.** Restart OpenCode. The VM reported an unsupported file watcher for the bundled `mobile-use` directory.

The iOS build omits the desktop web app. Embedded terminal panes use pipes, and Tree-sitter workers are disabled. See [known limitations](docs/KNOWN_LIMITATIONS.md) for more background.

## Building from source

The port pins [upstream source revisions](UPSTREAM.lock) and applies [iOS patches](patches/opencode) before bundling the CLI with Bun. On the phone, [Node.js 26](https://github.com/Justintunsday/nodejs26-ios) loads the [native OpenTUI renderer](docs/OPENTUI_IOS.md) through `node:ffi`.

1. Run the [CLI workflow](.github/workflows/build-opencode.yml) on this branch. Select `node26` to compile the renderer from source. The `node26-pinned` option reuses the verified renderer from [run 52100030328](https://github.com/Justintunsday/opencode-ios/actions/runs/52100030328) while that artifact is available.
2. Review the CLI manifest and checksums. Update the run IDs and hashes in [pins.json](packaging/node26-dependent/pins.json) and commit them to your build branch.
3. Run the [packaging workflow](.github/workflows/package-rootless-node26.yml) on that branch. It assembles and validates both Rootless and RootHide archives.

For local assembly, set `NODE_DEB` to the pinned Rootless runtime package and `CLI_DIR` to the extracted CLI artifact directory. Run these commands from the repository root.

```sh
python3 scripts/package-dependent-node26.py \
  --node-package "$NODE_DEB" --cli "$CLI_DIR" --output dist/rootless

for deb in dist/rootless/*.deb; do
  python3 scripts/package-roothide.py "$deb" dist/roothide
done
```

Rootless installs under `/var/jb`. RootHide installs under the active bootstrap and resolves its randomized path at launch. To use an existing remote server, pass `--server` with its URL. Set `OPENCODE_IOS_MANAGED=1` to opt into upstream background service handling.

## Related documentation

- [Optional iOS bridges](docs/IOS_BRIDGES.md) and [root service](docs/ROOT_SERVICE.md)
- [Runtime design](docs/NODE26_EXTERNAL_RUNTIME.md) and [architecture](docs/ARCHITECTURE.md)

## Credits and licensing

This independent community port builds on OpenCode, Node.js, and OpenTUI. The mobile layout draws on [pageton/tui-design-skill](https://github.com/pageton/tui-design-skill). See [LICENSE](LICENSE) and [NOTICE](NOTICE) for licensing and attribution.
