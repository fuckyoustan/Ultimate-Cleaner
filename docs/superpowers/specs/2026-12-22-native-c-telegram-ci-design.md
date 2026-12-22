# Native Cleaner Binary and Telegram CI Design

## Intent

Replace the module's shell-based cleaner implementation with one native C executable, including the specialized behavior currently in `force_compact.sh`. GitHub Actions will test and compile the executable, assemble a Magisk module ZIP, and deliver the ZIP and a clear test/release caption only to the configured Telegram chat. Generated binaries and ZIPs must not be committed to the repository.

## Goals

- Preserve the existing four RAM cleanup levels, app protection/stop lists, current foreground-app protection, zram handling, and memory-reclaim behavior.
- Preserve the existing Low/Mid/High file-cleaning levels and add a separate Extreme level after High. High remains the current strict cache/code-cache whitelist; Extreme adds only the explicit allowlist translated from the supplied `UselessFiles.sh` and approved by the user.
- Replace `clear.sh`, `clear-lite.sh`, `clean_files.sh`, and `force_compact.sh` with a single executable that dispatches these actions through explicit subcommands.
- Run automated host-side tests and an Android cross-compile in GitHub Actions.
- Build a ZIP from tracked module files plus CI-built executables for four Android ABIs; the installer selects and installs the matching executable. Send the ZIP to Telegram with a caption identifying a test build or release and including version/commit/test status.
- Keep compiler output and packaged ZIPs out of Git commits and do not publish a duplicate GitHub Release asset.

## Non-goals and safety constraints

- Levels 0-2 must not expand deletion beyond the existing recognized app `cache` and `code_cache` locations.
- Extreme may add only the explicit paths below, with every candidate checked against an exact path/type allowlist before deleting contents:
  - Cache paths: `/data/resource-cache`, `/data/system/package_cache`, `/data/system/cache`, `/data/vendor/cache`, `/data/misc/cache`, and `/data/dalvik-cache`.
  - Diagnostic directories: `/data/anr`; `bootstat`, `boottrace`, `dropbox`, `tombstones`, and `trace` under `/data/misc`, `/data/system`, and `/data/vendor`; and `/data/tombstones`.
  - Explicit vendor diagnostics: `/data/vendor/charge_logger`, `/data/vendor/wlan_logs`, and only these thermal dump files: `last_thermal.dump`, `thermal.dump`, `thermal_history.dump`, and `thermal_history_last.dump` under `/data/vendor/thermal` (never `thermal/config`).
  - Shared-storage markers/previews: files named `.nomedia`, files or directories named `*.thumbnails`, and directories named `.thumbnails` under `/storage/emulated/0` only. Deleting `.nomedia` removes media-scanner exclusions and may cause media in those folders to appear in gallery apps; this effect must be stated in the UI before running Extreme.
  - Log/logger directories: `/data/log_other_mode`, `/data/logger`, `/data/mlog`, `/data/vendor/charge_logger`, and `/data/vendor/wlan_logs` only. No root-wide `*.log` search and no wildcard directory search for `_log`, `_logs`, or `_logger` names.
- Extreme must never delete user media or downloads themselves, backups, databases, preferences, app data outside cache, system configuration, or arbitrary files found by a root-wide search. Preserve ordinary files under shared storage except the explicitly named marker/thumbnail entries above.
- Do not alter existing WebUI behavior, theme, or picker design except adding an `Extreme` file-clean level after `High` and presenting its `.nomedia` media-visibility warning before execution.
- Do not rely on GitHub-hosted build artifacts for distribution; Telegram is the delivery channel.
- Do not expose Telegram credentials to forked pull-request workflows.
- Preserve failure exit statuses, including lock contention, unsupported kernel behavior, and invalid levels.
- Keep the Magisk-required installer shell script limited to ABI selection, file placement, and permissions; all cleaner behavior, including `force_compact.sh`, belongs in C.

## Approaches considered

1. **One C executable with all four actions, including memory compaction. Selected.** This satisfies the request for a full C conversion while retaining one installed binary. Each UI action calls the executable with a dedicated subcommand and arguments. It has the largest porting and validation cost because `force_compact.sh` includes kernel/cgroup and zram writeback logic.
2. **C for the three action scripts while retaining `force_compact.sh`.** Lower risk and quicker, but does not satisfy the request to convert `force_compact.sh` too.
3. **C launcher that shells out to the existing scripts.** Rejected because it would only wrap, not convert, the tweak implementation.

## Proposed command interface

Install one executable at `$MODPATH/ultimate-cleaner` and have the WebUI call it directly:

- `ultimate-cleaner ram --level 0|1|2|3`: run the complete RAM/zram cleanup currently in `clear.sh`.
- `ultimate-cleaner stop-apps`: run the selected-app stop and memory-reclaim action currently in `clear-lite.sh`.
- `ultimate-cleaner clean-files --level 0|1|2|3`: levels 0-2 preserve the current cache/code-cache behavior; level 3 (`Extreme`) adds only the explicit cache, diagnostic, vendor log, `.nomedia`, and thumbnail paths listed under safety constraints.
- `ultimate-cleaner compact --level 0|1|2|3`: expose the ported `force_compact.sh` behavior for internal composition and targeted testing.
- `ultimate-cleaner set-level ram|files --level N`: validate and persist the selected level in module configuration. RAM levels remain 0-3; file levels become 0-3. Cleanup commands receive the selected level as an argument.
- `ultimate-cleaner get-level ram|files`: print the persisted numeric level so WebUI controls restore the saved selection after reload.

The RAM and stop-apps operations will call the internal compact implementation as needed instead of spawning a script. The browser bridge will execute an argument-safe command form so user-controlled values cannot become shell source. The minimal installer retains prior RAM/file level and app-list configuration when migrating from an older module path.

## CI behavior

- Add a Linux GitHub Actions workflow to run the native test suite and cross-compile Android binaries.
- Cross-compile Android API 26+ binaries for `arm64-v8a`, `armeabi-v7a`, `x86`, and `x86_64` with the Android NDK and Android's bionic runtime. Package all four binaries in the ZIP; the installer selects the one matching the device ABI and installs it at `$MODPATH/ultimate-cleaner`.
- A successful main-branch test/build packages the module as a **test ZIP** and sends that ZIP to Telegram. Its caption includes `TEST`, module/version, commit SHA, test summary, and workflow URL.
- A pushed version tag runs tests, packages the same module as a **release ZIP**, and sends it to Telegram. Its caption includes `RELEASE`, tag/version, commit SHA, test summary, and workflow URL.
- Start with `v1` and `versionCode=1` in `module.prop`. For each release, the maintainer updates metadata and pushes the matching `vN` tag; CI rejects a tag/versionCode mismatch.
- Use captions such as `v1 | TEST | last commit <SHA>` and `v1 | RELEASE | last commit <SHA>`, followed by test status and workflow URL.
- Telegram bot token and chat ID are GitHub Actions secrets. Workflows from untrusted fork PRs run tests/build only and do not access these secrets or send Telegram messages.
- Do not upload the generated ZIP or binary to GitHub artifacts/releases. Use the CI runner's temporary workspace and send the ZIP directly to Telegram.
- ZIP packaging must include the compiled executable and existing module assets/configuration, preserve install script permissions, and exclude tests, source-only build files, and local scratch data.

## Tests and acceptance

- Host-side tests exercise CLI parsing, level validation, package-name filtering, protected-app rules, RAM-level target calculation, failure statuses, and file-clean path selection without modifying host system data.
- File-clean tests pin the Extreme allowlist and assert that approved `.nomedia`/thumbnail paths and exact log/logger directories are included while WhatsApp paths, media/download contents, databases, preferences, thermal configuration, `/sys`, `/dev`, root-wide `*.log`, and broad logger globs are absent.
- A test harness or injectable filesystem/command boundary must make destructive operations testable in temporary directories and stub Android commands/sysfs reads/writes.
- CI verifies the cross-compiled executable's ELF architecture and confirms expected subcommands exist.
- Packaging tests inspect ZIP contents and ensure the executable is present and scripts being replaced are absent.
- Workflow validation checks that test and tag builds produce the correct captions, that Telegram secrets are unavailable to fork PRs, and that no distribution ZIP is committed or uploaded to a GitHub release/artifact.
- Final device validation should cover install, UI invocation of each subcommand, all levels, concurrent-action lock behavior, and supported kernel/cgroup paths. Host CI cannot replace this device check.

## Remaining implementation checks

- Measure the module ZIP size and check Telegram Bot API upload limits during implementation; if one-document delivery cannot work, stop and ask before substituting a link or splitting the payload.
- Device checks remain necessary for each supported ABI and relevant kernel/cgroup paths; host-side mocks cannot establish device compatibility.
