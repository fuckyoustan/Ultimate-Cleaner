# Native Cleaner and Telegram CI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace cleaner shell logic with one tested C binary, add a safe Extreme file-cleaning level, and have GitHub Actions deliver test/release module ZIPs only through Telegram.

**Architecture:** Build a modular C executable with injected platform/filesystem operations for safe host tests and direct Android process execution in production. Package four Android API 26+ ABI executables in a CI-generated Magisk ZIP; the installer selects one binary, while the WebUI uses the binary's level and action commands.

**Tech Stack:** C11, CMake/CTest, Android NDK, Python standard library for ZIP/Telegram workflow helpers and tests, GitHub Actions, existing Python unittest and Playwright tests.

**Spec:** `docs/superpowers/specs/2026-12-22-native-c-telegram-ci-design.md`

## Global Constraints

- Android minimum: API 26; compile `arm64-v8a`, `armeabi-v7a`, `x86`, and `x86_64`.
- Install one executable at `$MODPATH/ultimate-cleaner`; `customize.sh` may remain shell only for ABI selection, file placement, configuration migration, and permissions.
- Keep file levels 0-2 within the existing cache/code-cache behavior; Extreme is level 3 and may delete only the exact approved paths and shared-storage markers/previews in the spec.
- Before Extreme runs, warn that removing `.nomedia` can make media visible in gallery apps.
- Preserve RAM levels 0-3, app protections, selected app handling, zram, compaction, failure statuses, and saved levels.
- Initial metadata/tag is `version=v1`, `versionCode=1`, tag `v1`; later tags must match `module.prop`.
- Main-branch successful builds deliver a TEST ZIP to Telegram; matching version tags deliver a RELEASE ZIP; fork PRs never receive Telegram secrets.
- Generated binaries and ZIPs must remain in temporary/ignored build paths and must not be committed or uploaded as GitHub artifacts/releases.

## Review Focus

- **Path escape and symlink handling during Extreme cleanup:** test that symlinked directories/files cannot cause traversal outside exact allowed roots in `tests/native/test_file_cleaner.c`.
- **Overbroad process matching or malformed package/config entries:** test exact package-token validation and protected/current-app handling in `tests/native/test_apps.c`.
- **Kernel files missing, read-only, or failing during compaction:** test return status and restoration of changed tunables in `tests/native/test_memory.c`.
- **Invalid levels and corrupt persisted settings:** test rejection without running any cleanup or constructing shell input in `tests/native/test_cli.c`.
- **Incorrect CI event/version routing or secret exposure:** test packaging selection and tag validation in `tests/test_ci_packaging.py`; statically verify fork PR jobs do not reference Telegram secrets.

---

## File Map

- `native/CMakeLists.txt`: host tests and NDK executable build.
- `native/include/ultimate_cleaner.h`: shared C context, operation callbacks, enums, and public function declarations.
- `native/src/main.c`, `cli.c`, `config.c`, `platform.c`, `apps.c`, `memory.c`, `file_cleaner.c`: single executable split into command, persistence, Android process, app-stop, RAM/compaction, and file-cleaning responsibilities.
- `native/tests/test_cli.c`, `test_apps.c`, `test_memory.c`, `test_file_cleaner.c`: host-side C tests with temporary roots and injected callbacks.
- `webroot/index.html`, `webroot/script.js`, `tests/test_webui_contract.py`, `tests/test_webui_browser.py`: Extreme control/warning and native binary command integration.
- `customize.sh`, `tests/test_installer.py`: ABI selection, executable placement/permissions, and legacy level/config migration.
- `.github/workflows/cleaner.yml`, `tools/package_module.py`, `tools/send_telegram.py`, `tests/test_ci_packaging.py`: test/build/package/tag gates and Telegram-only ZIP delivery.
- `.gitignore`: ignore native build directories, binaries, and generated module ZIPs.

### Task 1: Create the C CLI and Host-Test Boundary

**Files:**
- Create: `native/CMakeLists.txt`
- Create: `native/include/ultimate_cleaner.h`
- Create: `native/src/main.c`, `native/src/cli.c`, `native/src/config.c`, `native/src/platform.c`
- Create: `native/tests/test_cli.c`

**Interfaces:**
- `int cleaner_main(int argc, char **argv, struct cleaner_context *ctx)` dispatches validated CLI arguments.
- `int cleaner_get_level(struct cleaner_context *ctx, enum cleaner_target target, int *level_out)` and `int cleaner_set_level(struct cleaner_context *ctx, enum cleaner_target target, int level)` read/write RAM and file levels.
- `struct cleaner_context` carries module/config paths and injected filesystem/process/sleep callbacks; production initializes Android callbacks, host tests inject temporary-path callbacks.
- CLI commands: `ram --level 0..3`, `stop-apps`, `clean-files --level 0..3`, `compact --level 0..3`, `get-level ram|files`, and `set-level ram|files --level N`.

- [ ] **Step 1: Write failing CLI/config tests** for valid command dispatch, missing/unknown arguments, RAM level bounds 0-3, file level bounds 0-3, invalid target names, default level behavior, and persisted get/set round trips.
- [ ] **Step 2: Run host C tests to verify expected failures** with `cmake -S native -B build/native -DBUILD_TESTING=ON`, `cmake --build build/native`, and `ctest --test-dir build/native --output-on-failure`.
- [ ] **Step 3: Implement the shared context, CLI parser, config reads/writes, and host/Android callback setup** without invoking a shell to interpret action arguments.
- [ ] **Step 4: Re-run CTest** and verify all CLI/config cases pass and invalid input performs no filesystem/process action.

### Task 2: Port App Stop and Protection Logic

**Files:**
- Create: `native/src/apps.c`
- Create: `native/tests/test_apps.c`
- Modify: `native/include/ultimate_cleaner.h`, `native/CMakeLists.txt`

**Interfaces:**
- `int cleaner_run_stop_apps(struct cleaner_context *ctx)` implements the `stop-apps` command.
- `int cleaner_stop_selected_apps(struct cleaner_context *ctx, bool reclaim_memory)` is shared by `stop-apps` and full RAM cleanup.
- Android commands are spawned with argument vectors, never shell-concatenated package names.

- [ ] **Step 1: Write failing tests** for package validation, protected built-in packages, foreground-app protection, excluded/include list precedence, only-stopping-running packages, command arguments, and process/lock failures.
- [ ] **Step 2: Run `ctest --test-dir build/native --output-on-failure`** and confirm the app-stop behavior tests fail before implementation.
- [ ] **Step 3: Port package listing, current-app detection, protection rules, and stop/kill calls** into C, preserving the existing bounded command timeouts and nonzero failure behavior.
- [ ] **Step 4: Run CTest** and assert protected packages never appear in any stop/kill argument list.

### Task 3: Port RAM Cleanup and `force_compact.sh`

**Files:**
- Create: `native/src/memory.c`
- Create: `native/tests/test_memory.c`
- Modify: `native/include/ultimate_cleaner.h`, `native/CMakeLists.txt`

**Interfaces:**
- `int cleaner_run_ram(struct cleaner_context *ctx, int level)` implements `ram --level N`.
- `int cleaner_run_compact(struct cleaner_context *ctx, int level)` implements `compact --level N` and is called internally by RAM/stop-app flows.
- Memory information, sysfs/procfs reads and writes, process execution, sleeps, and directory checks go through `cleaner_context` callbacks.

- [ ] **Step 1: Write failing tests** for all four target-reclaim percentages, low-swap level-0 refusal, other-level limited swap reclaim, zram writeback outcomes, extra-free/min-free/memcg kernel branches, absent/unsupported kernel controls, timeout behavior, and restoration of original tunables after success/failure.
- [ ] **Step 2: Run CTest** and verify the tests expose missing `ram`/`compact` behavior using injected fake proc/sysfs and command results only.
- [ ] **Step 3: Port all decisions and calculations from `clear.sh`, `clear-lite.sh`, and `force_compact.sh`** into the C memory module; do not call or generate shell scripts for compaction or reclaim.
- [ ] **Step 4: Run CTest** and confirm error paths restore prior settings and preserve nonzero statuses, including lock contention and unsupported-kernel cases.

### Task 4: Add Safe Extreme File Cleaning in C

**Files:**
- Create: `native/src/file_cleaner.c`
- Create: `native/tests/test_file_cleaner.c`
- Modify: `native/include/ultimate_cleaner.h`, `native/CMakeLists.txt`
- Source reference only: `C:\Users\muhammad navis\Downloads\UselessFiles.sh` (do not copy this script into the module package)

**Interfaces:**
- `int cleaner_run_file_clean(struct cleaner_context *ctx, int level)` implements file levels 0-3.
- Levels 0-2 preserve the existing cache/code-cache path expansion. Level 3 adds only exact approved paths listed in the spec.
- File deletion uses a no-follow, root-bounded traversal; each candidate must match the approved absolute path/type before its contents are removed.

- [ ] **Step 1: Write failing tests** that pin the exact level 0/1/2 behavior and Extreme allowlist, including `.nomedia`, `*.thumbnails`, `.thumbnails`, exact diagnostic/log paths, and explicit exclusions for WhatsApp, media/download contents, backups, databases, preferences, thermal config, `/sys`, `/dev`, global `*.log`, and broad logger globs.
- [ ] **Step 2: Run CTest** and verify tests fail because level 3 and its approved-path planner are absent.
- [ ] **Step 3: Implement the exact allowlist, no-follow traversal, dry-run/path-planning seam, and deletion handling** in C. Keep ordinary shared-storage files untouched and delete only named markers/previews there.
- [ ] **Step 4: Run CTest** including symlink/path-escape tests and verify levels 0-2 have no newly added candidates.

### Task 5: Select and Install the ABI Binary

**Files:**
- Modify: `customize.sh`
- Create: `tests/test_installer.py`
- Modify: `.gitignore`

- [ ] **Step 1: Write failing installer tests** for `arm64-v8a`, `armeabi-v7a`, `x86`, and `x86_64` selection; unsupported ABI failure; executable mode; legacy RAM level extraction from the prior `clear.sh`; and preservation of `file_cleaner.conf`, include/exclude lists.
- [ ] **Step 2: Run `python -m unittest tests.test_installer -v`** and confirm ABI selection/migration contracts fail against current installer behavior.
- [ ] **Step 3: Implement install-time ABI selection** from Android's reported ABI, install the matching packaged executable at `$MODPATH/ultimate-cleaner`, set executable permissions, and migrate existing settings without embedding cleaner logic in shell.
- [ ] **Step 4: Run installer tests** and verify build directories, ELF binaries, and generated ZIPs are ignored and never staged by package tooling.

### Task 6: Integrate Persisted Levels and Extreme Warning in the WebUI

**Files:**
- Modify: `webroot/index.html`, `webroot/script.js`
- Modify: `tests/test_webui_contract.py`, `tests/test_webui_browser.py`

- [ ] **Step 1: Write failing WebUI tests** for the new `Extreme` file button with `aria-pressed`, restored persisted file/RAM levels, direct invocation of `$MOD_PATH/ultimate-cleaner` subcommands, and dismissal/acceptance of a warning before Extreme runs.
- [ ] **Step 2: Run `python -m unittest tests.test_webui_contract tests.test_webui_browser -v`** and verify the new contracts fail against current script calls and level controls.
- [ ] **Step 3: Update WebUI level controls** to add Extreme after High, load/save levels through `get-level`/`set-level`, call the C executable for all cleaner actions, and show a confirmation warning that `.nomedia` removal may expose media to gallery apps before level-3 cleanup.
- [ ] **Step 4: Run the WebUI tests** at all existing viewport/theme checks and verify canceling the warning starts no cleanup while accepting invokes `clean-files --level 3`.

### Task 7: Build, Package, Version, and Deliver Through Telegram

**Files:**
- Create: `.github/workflows/cleaner.yml`
- Create: `tools/package_module.py`, `tools/send_telegram.py`
- Create: `tests/test_ci_packaging.py`
- Modify: `module.prop`, `.gitignore`

- [ ] **Step 1: Write failing packaging/workflow tests** for ZIP contents, executable placement for all ABIs, exclusion of source tests/build scratch, `v1`/versionCode `1`, tag-to-metadata validation, test vs release caption contents, no GitHub artifact/release upload, and no Telegram secret references in fork PR execution.
- [ ] **Step 2: Run `python -m unittest tests.test_ci_packaging -v`** and confirm the package/version/event contracts fail before adding the workflow tools.
- [ ] **Step 3: Implement a tested temporary ZIP packager and Telegram document sender**; configure CI to run host C tests, cross-compile API-26+ for all four ABIs, validate ELF architectures, package, and send on main as TEST or matching `vN` tag as RELEASE. Deliver a Telegram status message without a ZIP when tests fail, and deliver the ZIP only after a successful build. Do not send from fork PRs.
- [ ] **Step 4: Run Python packaging tests and a local host build/package dry run**; verify no output remains tracked and only Telegram receives the ZIP in delivery workflows.
- [ ] **Step 5: Run full verification** with `python -m unittest discover -s tests -v`, `cmake -S native -B build/native -DBUILD_TESTING=ON`, `cmake --build build/native`, `ctest --test-dir build/native --output-on-failure`, and `node --check webroot/script.js`.
- [ ] **Step 6: Inspect the workflow event conditions and package contents**; do not claim Android device validation until install and action flows are tested on devices for the supported ABIs.
