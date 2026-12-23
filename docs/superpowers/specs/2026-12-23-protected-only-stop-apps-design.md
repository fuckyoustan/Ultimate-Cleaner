# Protected-only app stopping

## Intent and approved scope

Stop every enabled third-party application except Protected entries. Remove the redundant Stop list throughout the module. The user approved continuing with this design after the proposed behavior and force-stop notification consequences were explained.

## Rules

- Enumerate enabled third-party packages with `pm list packages -e -3`; force-stop each eligible package even without a process-list match.
- Preserve core-system and current-foreground protections. Abort app stopping if foreground detection or Protected configuration reading fails.
- Keep `exclude_list.txt` and its existing migration, including deliberately empty lists. Never convert old Stop list entries into Protected entries.
- Stop reading, writing, migrating, or packaging `include_list.txt`; remove its source file and UI tab. Ignore any leftover legacy copy.
- RAM cleanup uses the same app-stopping policy; memory reclaim, cleanup levels, locking, file-cleaner protections, and Telegram-only delivery remain unchanged.
- Keep the existing protected-app picker styling, search, keyboard support, locked entries, and atomic single-file saving. Update its copy to describe protection only.

## Approaches

1. Keep process-snapshot filtering and only remove Stop list: smaller change, but misses packages without a detected process and does not meet the requested all-third-party policy.
2. Force-stop all enabled third-party packages except protected/core/foreground entries: selected approach; predictable policy independent of process detection. Existing exact-name worker cleanup can remain conditional on detected running processes.

## Constraints and non-goals

No system-app stop override, app-data deletion, new dependencies, broader visual redesign, or CI delivery changes. Preserve the existing native command interface. Legacy shell sources retained in the repository should not retain the obsolete Stop list behavior.

## Verification

Native fake-platform tests cover idle apps, third-party boundaries, stale Stop lists, exact protection, core/foreground safety, query/config errors, command failures, and locking. Browser tests cover Protected-only editing, save/reopen/cancel, locked apps, errors, and no legacy config access. Packaging/installer tests verify removal while retaining Protected settings. Run all Python/browser tests, JavaScript syntax checking, and native CTest if the host toolchain supports it; explicitly report unavailable Android verification.
