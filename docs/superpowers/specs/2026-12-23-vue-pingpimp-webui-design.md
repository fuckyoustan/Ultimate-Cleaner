# Vue WebUI with PingPimp visual language

## Approved direction

The user approved Vue 3 with Vite and a PingPimp-inspired interface, then requested real application icons in the app list. This supersedes the previous MIUIX-only visual constraint. The Protected-only stop policy remains binding.

## Intent and boundaries

Keep Ultimate Cleaner recognizable as an Android utility while making its interface consistent with the supplied PingPimp v11.1 reference. Preserve native commands, independent RAM/file levels, Extreme confirmation, Protected persistence, launcher/core safeguards, activity output, and Telegram-only delivery. Do not copy PingPimp network logic, branding, fonts, or personal artwork. Do not change cleaner/file-deletion policies as part of the Vue migration.

## Approaches

Vue without a build step would reduce tooling but leave runtime templates and dependency management in shipped files. The recommended and approved approach is Vue 3 SFCs with Vite: maintain source separately, bundle Vue locally, and ship static assets with no runtime CDN requirement.

## Screen structure

- Cleaner: RAM levels and cleanup, file levels and cleanup, third-party stopping, and a link to Protected apps.
- Protected: searchable application rows, real icons, system-app filter, locked core/launcher rows, save and cancel. Only `exclude_list.txt` is read or written. Failed loading must disable saving, and failed saving must preserve edits for retry.
- Activity: streamed command output, current operation, clear output, and readable output sizing.
- Persistent bottom navigation and header theme control: System, Light, Dark. Hash navigation and browser back work. Unsaved Protected changes are discarded on leaving and reloaded on returning.

## Visual decisions

Reading this as an Android cleaner for root-manager users, in PingPimp's Material tonal visual language, ENERGY 1 / RHYTHM 1 / MOTION 1.

- Dark palette: page `#141218`, surfaces `#211f26` / `#2b2930` / `#36343b`, text `#e6e0e9`, muted `#cac4d0`, accent `#d0bcff`. Light: page `#f7f2fa`, surfaces `#f3edf7` / `#ece6f0` / `#e6e0e9`, text `#1d1b20`, muted `#49454f`, accent `#6750a4`. These match the supplied reference rather than a generic gradient.
- System sans type fits Android and requires no downloaded font. Titles 26px, row labels 16px, descriptions 13px.
- Content width 500px, 14px horizontal spacing, grouped rows with 16px outer corners and 5px inner corners make settings scan predictably. Controls are at least 44px; primary actions 48px.
- Tonal selected navigation pill and primary save/clean buttons provide one deliberate accent. No artwork, glass, decorative statistics, or endless animation.
- Application icons are 46px squares with 12px corners. Use `ksu://icon/<validated package>`, then the optional `ksu.getPackagesIcons(JSON.stringify([package]), 100)` bridge. A failed/malformed/unsupported icon becomes an initial-based placeholder. Never load arbitrary remote icon URLs. Icons are decorative beside visible app labels and reserve dimensions.

## Engineering constraints and verification

Source lives in `ui/`; Vite writes to ignored `dist/webroot/`. Packaging accepts an explicit built WebUI directory and never packages Vue source or development dependencies. CI runs `npm ci`, JS unit tests, and build before Python/browser tests and ZIP creation. Tests serve the production bundle. Bridge calls stay isolated in a small module, validate package identifiers, keep atomic Protected saves, and escape all output through Vue text interpolation.

Verify bridge commands, missing/failed icons, package/config errors, save retry, stale Stop list ignored, streaming failures, concurrent-action prevention, keyboard operation, 320px layout, 200% zoom, both themes, and offline bundle loading. Native host/Android validation remains a CI/device check if this Windows environment lacks a compiler/NDK.
