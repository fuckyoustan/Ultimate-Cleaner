# Protected-only Stop Apps Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stop all enabled third-party apps except Protected/core/foreground apps, and remove Stop list support.

**Architecture:** Keep the existing native stop-apps interface and shared RAM-cleanup path. Use the package-manager list as the stop target source, one Protected config, and a single-list WebUI editor.

**Tech Stack:** C11, Android shell, JavaScript/HTML/CSS, Python unittest/pytest, Playwright, CMake/CTest.

**Spec:** `docs/superpowers/specs/2026-12-23-protected-only-stop-apps-design.md`

## Global Constraints

- Preserve core-system and current-foreground protections; abort if foreground detection or Protected config reading fails.
- Preserve `exclude_list.txt`, empty-list migration, memory reclaim, levels, locking, file-cleaner protections, and Telegram-only delivery.
- Keep the native command interface; add no dependencies and do not redesign the UI.
- Ignore leftover legacy Stop list files rather than converting them into Protected entries.

## Review Focus

- Idle third-party apps still receive force-stop; absent worker processes must not create a failure.
- A stale Stop list must not target system apps or prevent cleanup if unreadable.
- Missing foreground/config data must not silently expose protected apps.
- Failed Protected saves keep the editor open and existing config unchanged.
- Existing empty Protected lists migrate correctly and no Stop list is shipped or restored.

### Task 1: Native stop policy and legacy shell consistency

**Files:** `native/src/apps.c`, `native/tests/test_apps.c`, `clear.sh`, `clear-lite.sh`.
**Interfaces:** Preserve `cleaner_stop_selected_apps_unlocked(ctx)`, `cleaner_stop_selected_apps(ctx, reclaim_memory)`, and `cleaner_run_stop_apps(ctx)` return statuses. RAM cleanup continues using the shared policy.

- [ ] Add native tests asserting force-stop of installed idle apps, no legacy-list reads/targets, exact Protected and foreground/core exclusion, package/process query failures, unreadable Protected config, worker handling, command failures, and locking.
- [ ] Run tests before implementation and confirm the idle-app and legacy-list assertions fail. Check available C/Android toolchains first; record limitations if necessary.
- [ ] Remove include-list loading/iteration. Always force-stop eligible enabled third-party packages; run existing worker cleanup only when a corresponding process exists. Preserve failure handling and lock release.
- [ ] Remove include-list logic from legacy scripts and align their target/protection policy without changing memory-reclaim blocks.
- [ ] Run native tests plus existing cleaner safety tests; review the diff.

### Task 2: Protected-only configuration lifecycle and editor

**Files:** `webroot/script.js`, `webroot/index.html`, `webroot/style.css` (only obsolete Stop list styles), `customize.sh`, `tools/package_module.py`, `include_list.txt` (delete), `tests/test_webui_browser.py`, `tests/test_webui_contract.py`, `tests/test_installer.py`, `tests/test_ci_packaging.py`.
**Interfaces:** `readConfig(file)`/`saveConfig(file, set)` accept only `exclude_list.txt`. Existing stop-apps invocation and Protected package validation stay intact.

- [ ] Update tests: Protected selection saves/reopens, cancel discards edits, core/launcher entries stay locked, only Protected config is accessed, failed writes preserve old data, copy explains third-party stopping; no Stop list in ZIP/installer.
- [ ] Run changed Python tests and confirm failures against the old two-list implementation.
- [ ] Simplify picker state/rendering/click/save handlers to one Protected set and one atomic save; retain search/system filter/navigation/error accessibility.
- [ ] Remove list tabs and update labels/descriptions; remove only dead Stop list styling. Remove installer include-list migration, package manifest entry, and obsolete source file.
- [ ] Run Python/browser tests and `node --check webroot/script.js`.

### Task 3: Final verification

- [ ] Run the complete Python suite, native CTest where supported, shell syntax checks where available, and `git diff --check`.
- [ ] Review target enumeration, all exclusions, single-file saves, and package contents against the spec; record test evidence and any unavailable device/toolchain checks here.
- [ ] Summarize changed behavior and verification. Commit only task-specific files if committing; do not push or trigger delivery without authorization.

## Execution

Continue inline in the current existing `cleaner-test` workspace, following the user's repeated instruction to proceed. Track progress here.

### Checkpoint before the PingPimp/Vue request

- Native and legacy shell policy implemented. Shell simulations went from 6 failing subtests to 6 passing subtests. Native assertions expanded, but not executed: no C compiler/CMake/Android NDK is available locally.
- Protected-only editor, installer migration, package manifest, and source-list removal implemented. Six Python/browser tests failed against the old two-list behavior before implementation.
- Latest verification: `python -m pytest tests/ -q -o asyncio_default_fixture_loop_scope=function --tb=short` exited 0 with 54 tests and 43 subtests passing; `node --check webroot/script.js` exited 0.
- Remaining: obsolete Stop list CSS removal, behavioral migration coverage, final review, shell syntax checks, and final verification. No changes for this plan have been committed yet.
- User steering: replace the MIUIX WebUI with a PingPimp-inspired Vue.js implementation using `C:\Users\muhammad navis\Downloads\PingPimp v11.1.zip` as the reference. Preserve the implemented Protected-only stopping policy. The earlier no-redesign constraint is superseded for this new UI request, not for backend behavior.

### Final checkpoint after Vue migration

- Implementation, shell simulations, migration tests and packaging verification are complete. Legacy WebUI entry files and their obsolete Stop list CSS were retired by the approved Vue migration.
- Native tests were expanded but cannot be marked executed: this environment has no C compiler, CMake or Android NDK. The native execution steps above intentionally remain unchecked; host shell tests are not a substitute for CTest/device validation.
- Final combined verification: 60 Python tests and 29 subtests passed; 9 Node tests passed; Vue production build and individual syntax checks of four shell files passed.
- Independent review found an early swappiness mutation before safety checks in `clear.sh`; a failing regression proved it, and the mutation now starts only after those checks pass. Existing reclaim/restore operations remain intact.
- Current evidence, decisions, deferred minors and delivery checks are recorded in `2026-12-23-vue-pingpimp-webui.md` and `../verification/2026-12-23-vue-webui.md`.
