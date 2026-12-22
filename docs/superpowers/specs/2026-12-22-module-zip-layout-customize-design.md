# Module ZIP Layout and Installer Design

## Intent

Align the installable ZIP with the useful module-root conventions in `fuckyoustan/Licking-Thermal/src` and give `customize.sh` a similarly structured, informative presentation, while leaving this repository's source layout unchanged.

## Goals

- Keep source module files at their current repository paths.
- Stage ZIP contents in a clear module-root layout, with module metadata and installer at ZIP root, the WebUI under `webroot/`, and ABI binaries under `system/bin/`.
- Update `customize.sh` presentation with concise sections for device/root environment, ABI selection, installation, and completion.
- Preserve existing cleaner configuration migration, allowlists, supported API/ABI coverage, permissions, and hot-install behavior.
- Keep generated binaries and ZIP files out of the repository.

## Non-goals

- Do not move the repository's module sources under `src/`.
- Do not copy thermal/game-specific scripts, packages, boot services, or Rust sources from the reference.
- Do not change cleaner behavior, Telegram delivery, or publish GitHub artifacts/releases.

## Approaches

1. Move repository module files into `src/` and package that tree. This most closely mirrors the source checkout but conflicts with the chosen scope and would touch installer/test paths broadly.
2. Keep repository paths stable and have the packager assemble a staged module root using the reference's relevant archive conventions. This is the selected approach: it limits source churn while producing a predictable install ZIP.

## Design

`tools/package_module.py:create_package` will stage the current root metadata/scripts and `webroot/`, while placing each supported ABI executable in `system/bin/` as `ultimate-cleaner-arm64`, `ultimate-cleaner-arm`, `ultimate-cleaner-x86`, or `ultimate-cleaner-x86_64`. The final ZIP will contain the staged tree at its root. `customize.sh` will select the matching binary for the device, install it to the executable path expected by the WebUI, and retain existing migration and install-manager behavior. Tests will verify exact archive paths and installer selection/migration behavior.

## Constraints and builder calls

- Keep Android API 26+ and ABIs `arm64-v8a`, `armeabi-v7a`, `x86`, and `x86_64`.
- Keep Telegram-only delivery and keep credentials scoped to delivery steps.
- Treat reference workflow/UI style as inspiration only; no reference-specific content or binaries.
- Preserve existing installer compatibility and configuration rather than replacing them with reference-repository behavior.
- The existing root `uninstall.sh` content is unrelated to the requested layout/style and must not be copied from the reference or silently changed as part of this work.

## Acceptance

- Package tests assert module-root metadata/installer/WebUI locations and all four `system/bin/` binaries.
- Installer tests cover ABI choice, missing/unsupported binary failure, migration, permissions, and existing hot-install paths.
- Full Python suite passes; `node --check webroot/script.js` passes; Git diff check passes.
- CI confirms all Android builds/package successfully. No Android device validation is claimed unless separately run.
