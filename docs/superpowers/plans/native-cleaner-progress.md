# Execution ledger — native cleaner and Telegram CI

Plan: `2026-12-22-native-cleaner-telegram-ci.md`

- Tasks 1–4: source and injected C tests written; **not verified**. No local C compiler/CMake/Android NDK is available. User approved continuing source-only; CI must establish compilation and CTest results.
- Task 5: installer contracts passed (4 tests), including empty app-list migration; install on Android remains pending.
- Task 6: WebUI contracts/browser tests passed; final full suite includes 45 tests. Extreme copy now distinguishes the fixed allowlist and warns about `.nomedia` visibility.
- Task 7: package/Telegram/installer tests passed; final full suite includes 45 tests. `cleaner-test` pushes run build checks without Telegram delivery; main/tag delivery remains gated.
- Verification: `python -m unittest discover -s tests -v` passed 45 tests; `node --check webroot/script.js` passed; `git diff --check` passed with only Git line-ending notices.
- Final review: self-review (no subagent tool permitted by harness policy). Workflow secrets are attached only to push-gated main/tag Telegram steps; cleaner-test runs build/test without Telegram delivery. Remaining native compile/runtime concerns are not closed by source inspection.
- CI follow-up: run `51017846293` passed Python tests and all four host CTests, then failed in Android setup because setup-android@v3 requested the removed `tools` SDK package. Updated to setup-android@v4 with no optional packages; a regression test guards this configuration. Run `51019003956` then exposed a picker test race: opening the picker and its URL hash event each started an app-list load. `showView` now starts loading only on an actual transition into the picker, with browser coverage for one load. Python suite now passes 47 tests; Node syntax check passes. Android setup/build validation is still pending CI.
- CI run `51020782976` passed Python, host CTest, and Android NDK setup, and compiled `arm64-v8a`; its ABI sanity check failed because GNU `strings` defaults to printable sequences of at least four characters, excluding `ram`. Updated the command scan to `strings -n 3` and added a regression test. Python suite passes 48 tests; Node syntax and diff checks pass. Awaiting CI cross-builds for all four ABIs.
- CI run `50988823099` isolated a Playwright failure in the responsive picker test: `.all()` produced index locators while search changed visibility; replaced per-locator bounding boxes with one `evaluate_all` snapshot. Targeted test and fresh full suite passed locally.
- CI follow-up: GitHub run failed in `test_picker_search_tabs_keyboard_save_and_navigation` because the assertion read `aria-pressed` immediately after Space. Added a browser condition wait and renamed the workflow to `.github/workflows/build.yml` (without duplicating delivery triggers); targeted regression and full Python suite passed locally.
- CI run `50995052939` reached host CTest and exposed a fixture collision: the file and directory cases both used `/storage/emulated/0/DCIM/.thumbnails`. Moved the file case to `/storage/emulated/0/DCIM/Camera/.thumbnails` and added candidate-type assertions; CI must verify this correction.
- Native C verification remains pending: no local compiler/CMake/CTest/NDK, and the C tests have not run.
- Ruling: preserve the current UI instead of applying the stale measured `design.md` — the approved spec explicitly forbids a redesign.
- Ruling: package a fixed root-file allowlist plus webroot and four ABI binaries — old cleaner shell scripts remain source references but are excluded from the distributable.
- Ruling: reject packaging output inside the source directory and reject symlinked package inputs — keeps generated output and out-of-tree content out of packages.
- Ruling: restore actual saved kernel tunables instead of the legacy script's hard-coded reset values — avoids changing device policy after cleanup.
- Pending: compile/CTest, Android cross-compiles, package size with real binaries, and device/ABI/kernel validation. Do not report these as passing without evidence.
