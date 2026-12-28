# Module ZIP Layout and Installer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce a module ZIP with a clear module-root structure and a reference-inspired `customize.sh`, without moving the repository's module sources.

**Architecture:** `create_package` stages root module files and `webroot/` into a temporary module root, placing ABI binaries under `system/bin/`. The installer selects the matching staged binary, retains migration and supported install flows, and installs it where the existing WebUI expects it.

**Tech Stack:** Python `zipfile` packaging, POSIX shell installer, Python `unittest` tests, GitHub Actions Android NDK builds.

**Spec:** `docs/superpowers/specs/2026-12-22-module-zip-layout-customize-design.md`

## Global Constraints

- Preserve Android API 26+ support for `arm64-v8a`, `armeabi-v7a`, `x86`, and `x86_64`.
- Preserve cleaner behavior, configuration migration, allowlists, permission handling, and hot-install compatibility.
- Keep repository source layout unchanged; generated binaries and ZIPs are not committed.
- Keep Telegram as the only delivery channel; do not create GitHub artifacts/releases.
- Do not import reference-specific thermal/game content or silently alter unrelated uninstall behavior.

## Review Focus

- Missing or unsupported device ABI must fail safely before altering the installed executable; test installer failure and preservation behavior.
- Each supported ABI must map to exactly its intended staged binary; assert all four archive paths and CLI behavior.
- Existing user configuration and app lists must survive upgrade; retain and run migration tests.
- File modes and hot-install behavior must remain valid after changing packaged paths; retain permission and install-manager assertions.
- ZIP entries must be rooted correctly with no temporary staging prefix or generated files; assert the complete package path set.

---

### Task 1: Stage a reference-style module ZIP

**Files:**
- Modify: `tools/package_module.py`
- Test: `tests/test_ci_packaging.py`

**Interfaces:**
- Consumes: existing `create_package(source_root, output_path, binaries)` and `SUPPORTED_ABIS`.
- Produces: a ZIP rooted at module paths with metadata/installer files, `webroot/`, and binaries `system/bin/ultimate-cleaner-arm64`, `system/bin/ultimate-cleaner-arm`, `system/bin/ultimate-cleaner-x86`, and `system/bin/ultimate-cleaner-x86_64`.

- [x] **Step 1: Write a failing package layout test**

Assert package root files remain at root, a WebUI asset remains under `webroot/`, and the four ABI binaries appear under `system/bin/` with no legacy `native/<abi>/ultimate-cleaner` paths.

- [x] **Step 2: Run the focused test and confirm the expected path assertion fails**

Run: `python -m unittest tests.test_ci_packaging.PackageModuleTests.test_package_contains_module_files_and_all_abi_binaries_only -v`

- [x] **Step 3: Implement staged ZIP layout in `create_package`**

Use a temporary directory outside the source tree; preserve the current root-file allowlist, symlink protections, WebUI copy, and generated-output protections. Map `arm64-v8a` to `ultimate-cleaner-arm64`, `armeabi-v7a` to `ultimate-cleaner-arm`, and the x86 ABIs to their matching suffixes.

- [x] **Step 4: Run packaging tests**

Run: `python -m unittest tests.test_ci_packaging.PackageModuleTests -v`

Expected: all package layout and path-safety tests pass.

### Task 2: Adapt installer selection and presentation

**Files:**
- Modify: `customize.sh`
- Test: `tests/test_installer.py`

**Interfaces:**
- Consumes: Task 1 staged binary names `system/bin/ultimate-cleaner-arm64`, `ultimate-cleaner-arm`, `ultimate-cleaner-x86`, and `ultimate-cleaner-x86_64`.
- Produces: an installer that selects the matching ABI binary, installs it to the current runtime path, and preserves current migration/permissions/hot-install behavior.

- [x] **Step 1: Add failing installer assertions**

Assert each supported ABI selects its matching `system/bin/` source, missing/unsupported binaries fail before replacing the executable, migration and permission operations remain, and sectioned installer progress labels exist.

- [x] **Step 2: Run focused installer tests and confirm expected failures**

Run: `python -m unittest tests.test_installer -v`

- [x] **Step 3: Update `customize.sh` source paths and user-facing sections**

Keep existing environment/install-manager handling and config migration. Use concise sections for environment, ABI, install, and result; avoid reference-specific game/thermal checks.

- [x] **Step 4: Run installer tests**

Run: `python -m unittest tests.test_installer -v`

Expected: ABI selection, migration, permission, failure-safety, and hot-install tests pass.

### Task 3: Align CI packaging checks and verify end-to-end

**Files:**
- Modify: `tests/test_ci_packaging.py` if needed
- Modify: `.github/workflows/build.yml` only if its binary packaging inputs require an update
- Modify: `docs/superpowers/plans/native-cleaner-progress.md`

**Interfaces:**
- Consumes: Task 1 ZIP layout and Task 2 installer source contract.
- Produces: regression coverage that CI supplies binaries at the packager interface and a verification ledger.

- [x] **Step 1: Add/update workflow contract test for the new archive binary paths**

Assert the workflow still supplies one binary per supported ABI to the packager and does not publish a GitHub artifact/release.

- [x] **Step 2: Run full local verification**

Run: `python -m unittest discover -s tests -v`; `node --check webroot/script.js`; `git diff --check`.

Expected: all Python tests pass, Node exits 0, and diff check is clean.

- [x] **Step 3: Update the execution ledger**

Record verified package paths and note Android/device validation status separately.

- [x] **Step 4: Commit the implementation**

Commit only the tested implementation, tests, and ledger changes; do not add generated ZIPs or binaries.
