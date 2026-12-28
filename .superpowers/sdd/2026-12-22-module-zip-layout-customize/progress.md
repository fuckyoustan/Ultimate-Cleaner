# SDD ledger — plan: docs/superpowers/plans/2026-12-22-module-zip-layout-customize.md

Ruling: The executing-plans helper scripts cannot run because this Windows environment has no `bash` executable — I will mirror their required workspace, brief, and ledger checkpoints manually in PowerShell/OpenCode — cost if wrong: helper-generated brief metadata and log formatting may differ, but plan tasks and verification evidence remain recorded.

Pre-flight: Task 1 produces `system/bin/ultimate-cleaner-{arm64,arm,x86,x86_64}` package paths; Task 2 consumes those paths in `customize.sh` — interface aligned with the approved spec, which requires the installed executable to remain at the WebUI's expected runtime path.

Task 1: complete (commits be43811..be43811, tests: `python -m unittest tests.test_ci_packaging.PackageModuleTests -v` → exit 0 — Ran 5 tests in 0.103s (log: task-1-tests.log)). RED confirmed the new package-path assertion failed against `native/<abi>/ultimate-cleaner`; GREEN passed after staging the module-root archive with four executable ABI-specific entries. The first GREEN attempt exposed Windows temp-file chmod behavior, so executable mode is now assigned from archive path, not host chmod bits.

Task 2: complete (commits be43811..be43811, tests: `python -m unittest tests.test_installer -v` → exit 0 — Ran 7 tests (log: task-2-tests.log)). RED exposed the old ABI source path and missing installer sections. Updated `customize.sh` to map supported ABI aliases to staged `system/bin/ultimate-cleaner-*` entries, validate before migration, preserve config/list migration and current runtime path, and print reference-inspired module/device/root/install/finalization sections. Updated one stale legacy-directory cleanup assertion after changing payload path.

Task 3: complete (commits be43811..be43811, tests: `python -m unittest discover -s tests -v` → exit 0 — Ran 51 tests (log: full-tests.log)). Workflow package-input contract passed, as did `node --check webroot/script.js` and `git diff --check`. Local POSIX shell/syntax tools are unavailable, and no Android device validation was run; these remain explicit limitations. No workflow change was needed because its four ABI build inputs already match the packager interface.

Ruling: Keep the four source/build ABI identifiers but use compact architecture suffixes in the ZIP (`arm64-v8a` → `ultimate-cleaner-arm64`, `armeabi-v7a` → `ultimate-cleaner-arm`) — this matches the approved archive naming contract and makes the installer mapping explicit — cost if wrong: downstream tooling that expected the old `native/<abi>/ultimate-cleaner` archive paths must adopt the new `system/bin` paths.

Final review: self-review (no subagent tool). Reviewed package staging/symlink checks, executable ZIP attributes, installer validation-before-migration ordering, ABI aliases, existing migration/runtime path, and tests against the plan Review Focus. No additional findings.

