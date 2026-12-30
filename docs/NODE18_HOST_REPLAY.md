# Node 18 fallback host verification

[Run 52105734284](https://github.com/Justintunsday/opencode-ios/actions/runs/52105734284)
failed on Node 18.20.4 before argument parsing. The CLI resolves web and fixture
paths from `import.meta.dirname` at module load. Defining only the CommonJS
variables left that ESM property undefined. After restoring the module paths,
the standalone server returned HTTP 500 because Node 18 lacks `URL.parse`.
The fallback prelude now supplies missing properties while preserving native
implementations.

## Linux host evidence

- Applied the three port patches to upstream e78283a2. Checked the emitted
  fallback prelude on stock Node 18.20.4 and 22.9.0 for module paths, invalid
  URL handling and resolution against a base URL.
- Reproduced the startup error with the original Node 18 metadata artifact.
  Replayed its CLI with the new prelude lines, its sql.js payload and shared
  assets from the same run's standard CLI artifact. All eight Node 18 probes
  passed, including both non-TTY checks and standalone models, auth list and
  session list.
- Python 3.12 discovery passed with and without site packages (69 tests,
  one skip in each run). The verifier tests load the same local files as the
  CLI even when PyPA packaging is installed.

For a fresh staged fallback bundle, run
`OPENCODE_IOS_NODE18=1 bash scripts/build-opencode-bundle.sh smoke` and inspect
`dist/opencode-build/smoke-report.json`, including informational commands.
The replay does not establish a fresh bundle build. The packaging self-test
requires macOS and xcrun. Device status remains UNVERIFIED ON DEVICE.
