# Vue PingPimp WebUI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the legacy DOM interface with a locally bundled Vue interface using the approved PingPimp direction and real app icons.

**Architecture:** Vue SFC screens share reactive cleaner state and an isolated KernelSU bridge. Vite outputs `dist/webroot/`; browser tests and packaging consume that bundle. Previous uncommitted Protected-only native/installer changes are preserved and verified with this work.

**Tech Stack:** Vue 3, Vite, Node built-in tests, Python unittest/pytest, Playwright, existing C and POSIX shell cleaner.

**Spec:** `docs/superpowers/specs/2026-12-23-vue-pingpimp-webui-design.md`

## Global Constraints

- Preserve native CLI, file-cleaner safeguards, core/foreground protections and Protected-only stopping.
- No runtime CDN or copied PingPimp assets/network behavior; retain Ultimate Cleaner branding and Telegram-only delivery.
- Only `exclude_list.txt` persists app selection, atomically; no Stop list migration or packaging.
- ENERGY 1 / RHYTHM 1 / MOTION 1; both themes, mobile, keyboard and visible UI states required.
- Track progress here manually; previous plan automation is not compatible with this Windows shell.

## Review Focus

- Bridge absent or throwing: readable failure and retry, never a false success.
- Package/config reads failing: no empty Protected overwrite; saving disabled until successful reload.
- Bad icon responses or unsupported icon scheme: bounded fallback, no infinite retry or remote requests.
- Navigation during pending loading/saving: no stale state overwrites or duplicate loads.
- Long app labels/output and narrow/zoomed screens: readable content and reachable navigation/actions.

---

### Task 1: Bridge and build foundation

**Files:** `package.json`, `package-lock.json`, `vite.config.js`, `ui/index.html`, `ui/src/bridge.js`, `ui/tests/bridge.test.js`, `.gitignore`.

**Interfaces:** exports `exec(command): Promise<string>`, `runCommand(args, onOutput): Promise<void>`, `loadApps(): Promise<{apps, protectedPackages}>`, `saveProtected(packages): Promise<void>`, `resolveIcon(package): Promise<string|null>`, constants `CLEANER_PATH` and `isPackageName`.

- [x] Write failing Node tests for missing bridge, CLI failures, strict package filtering, atomic Protected writes and valid/malformed icon fallback.
- [x] Run `node --test ui/tests/*.test.js`, expect missing-module failure before implementing.
- [x] Implement bridge and Vite configuration with relative bundled assets.
- [x] Run Node tests, expect exit 0. Install locked dependencies and build when Task 2 supplies the component.

### Task 2: Reactive screens and real icons

**Files:** `ui/src/main.js`, `ui/src/App.vue`, `ui/src/components/AppIcon.vue`, `ui/src/style.css`, `tests/test_webui_browser.py`, `tests/test_webui_contract.py`.

**Interfaces:** consumes Task 1 bridge; produces static `dist/webroot/` with Cleaner/Protected/Activity hash destinations and existing action IDs where useful for interoperability tests.

- [x] Add browser tests for Vue navigation, actual icon endpoint/fallback, system theme cycle, blocked saves after failed reads, and retain existing action/search/locked-row/error tests.
- [x] Run new tests against legacy UI; expect missing navigation/icons/error guards.
- [x] Implement Vue screens, icons and measured reference tokens. Preserve explicit Extreme warning and no concurrent native operations. Do not use `v-html`.
- [x] Build with `npm run build`; run Node and browser/contract suites, expect exit 0.

### Task 3: Delivery integration and verification

**Files:** `tools/package_module.py`, `.github/workflows/build.yml`, `tests/test_ci_packaging.py`, `docs/superpowers/plans/2026-12-23-vue-pingpimp-webui.md`.

**Interfaces:** packaging gains explicit built WebUI path and defaults to `dist/webroot/`; CI builds before browser tests and packaging.

- [x] Add packaging/CI tests proving bundled assets are shipped, missing build fails, and Stop list/source dependencies stay out of ZIP. Run to observe failure.
- [x] Implement packaging and CI. Retire legacy WebUI entry files, retaining unrelated user assets/history.
- [x] Run `npm test`, `npm run build`, full Python suite, shell syntax checks and `git diff --check`; record native/device limitations honestly.
- [x] Capture production-bundle screens at 390px/320px/desktop in both themes, check contrast and keyboard/zoom, and record full Delivery Gate evidence.
- [x] Request one fresh whole-change review; fix important findings with regression tests. Commit only explicit task paths, do not push/merge/publish without permission.

## Execution record

- Existing isolated linked worktree: branch `cleaner-test`, baseline `b66043b`.
- Previous Protected-only implementation is uncommitted, tested at 54 Python tests and 43 subtests. It must not be discarded during migration.
- Approved execution continues inline, with one final independent review. Icon implementation follows PingPimp's observed `ksu://icon/` then `getPackagesIcons` behavior, not a new shell extraction mechanism.

## Final verification and decisions

- Task 1 verified: initial missing-module RED, then 9 Node tests PASS, including malformed exit codes and atomic writes.
- Task 2 verified: three new browser tests failed on the old UI before implementation. Production bundle now passes all browser/contract tests as part of the 60-test Python suite (29 additional passing subtests).
- Task 3 verified: packaging/CI tests initially failed in four places; current suite confirms built assets only, explicit build path, missing-build rejection, and Telegram-only workflow policy. `npm ci`, `npm test`, `npm run build`, Python suite and four separate shell syntax checks exited 0.
- Independent review: one read-only general reviewer inspected the entire change. Three Important findings were addressed with RED-to-GREEN regression evidence: explicit exit-code success, no early swappiness mutation, and narrow/zoomed label reflow. No Critical findings remained.
- Final: fixed invalid bridge success codes, two Node regression tests RED-to-GREEN; fixed safety-abort swappiness mutation, two shell subtests RED-to-GREEN; fixed zoom/narrow overflow, browser regression RED-to-GREEN. Full Python suite: 60 passed plus 29 subtests; Node suite: 9 passed.
- Additional accessibility regression: browser-default search placeholder contrast was 3.76:1 in light mode. Explicit muted placeholder color fixes it; both themes pass the new browser assertion.
- Full visual Delivery Gate: `docs/superpowers/verification/2026-12-23-vue-webui.md`. Local capture evidence is retained in ignored `.antislop-pixel/vue-validation/`, including 26 contrast pairs, 42 layout checks, 200% text screenshots, no page errors and no external HTTP requests.
- Ruling: use the already isolated `cleaner-test` worktree and manual plan tracking instead of incompatible shell automation. Cost if wrong: weaker automated bookkeeping, mitigated by this versioned record.
- Ruling: the approved Vue/PingPimp request replaces the previous no-redesign constraint; original cleaner safeguards remain binding. Cost if wrong: visual divergence from the old MIUIX screen, explicitly requested by the user.
- Ruling: native C/NDK execution and actual root-manager icon interoperability remain unverified locally because no compiler/NDK or Android device is available. Do not publish an installable release based only on these host checks. Cost if wrong: a device-specific defect may remain until CI/device validation.
- Ruling: GitHub/Telegram delivery is changed only in configuration and covered by tests; no workflow, push, merge or message delivery was triggered. Cost if wrong: live credentials/service failures remain untested.
- Ruling: reference-derived styling is not a pixel-equivalence claim. The archive was inspected read-only; no personal artwork, fonts or network logic were copied. Cost if wrong: visual differences remain from PingPimp, while utility-specific structure is intentional.
- Final: minor (deferred): navigating away during app loading prevents stale state commits, but does not cancel already-started bridge queries.
- Final: minor (deferred): long Activity output does not automatically follow the document scroll; users can scroll manually and change output text size.
- Branch integration remains the user's choice; preserve the worktree and do not push, merge or publish without authorization.
