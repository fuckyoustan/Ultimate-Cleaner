# PingPimp Default Bar Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Apply PingPimp v11.1 default styling to the three existing views.

**Architecture:** Restyle the Vue shell, page headings, controls and app rows using the shared CSS and local SVG component. Keep the existing state, events and native bridge.

**Tech Stack:** Vue 3, Vite, CSS, Python Playwright.

**Spec:** [Approved design](../specs/2026-12-27-pingpimp-bar-design.md)

## Global Constraints

Offline bundle, no imported PingPimp assets. ENERGY 1 / RHYTHM 1 / MOTION 1. Preserve light/dark/system themes, routes, app locks, levels, warnings, persistence and commands.

## Review Focus

1. Wide screens: bar spans viewport while content stays within 500px.
2. Scrolling: header stays visible and last action clears navigation.
3. Narrow or enlarged text: level labels and checks fit.
4. Keyboard: Space moves the protection switch, locked rows stay protected.
5. Long app labels: switch and icon retain dimensions.

### Task 1: Shell and controls

**Files:** `ui/src/App.vue`, `ui/src/components/ProtectedApps.vue`, `ui/src/components/UiIcon.vue`, `ui/src/style.css`, `tests/test_webui_browser.py`.

**Interfaces:** Keep `setLevel(target, level)`, `toggle(app)`, `aria-pressed` and all route IDs. Extend `UiIcon(name: string)` with local paths.

- [x] Add `test_pingpimp_bar_and_controls` and `test_pingpimp_protection_switch` with these Playwright checks alongside the existing zoom tests:

```python
self.assertEqual(nav.bounding_box()['width'], 768)
self.assertEqual(header.bounding_box()['y'], 0)
self.assertLessEqual(last.bounding_box()['y'] + last.bounding_box()['height'], nav.bounding_box()['y'])
self.assertEqual(self.page.locator('.level-button svg').count(), 2)
self.assertEqual(switch.bounding_box()['width'], 47)
self.assertEqual(row.get_attribute('aria-pressed'), 'true')
```

- [x] Run `npm run build` then `python -m pytest tests/test_webui_browser.py -k pingpimp -q`. Expect both new tests to fail on the old bar and absent switches.
- [x] Implement the 76px header, 48px page tiles, 80px bar, grouped icon rows, outlined segments with selected check, search icon and 47x28px visual switches. Use the existing app button as the sole interactive target.
- [x] Rebuild and repeat targeted tests. Expect both to pass.
- [x] Run `npm test` and `python -m pytest tests/ -q`. Check both themes, small and landscape screens, long labels, zoom, contrast, keyboard and reduced motion. Record visual evidence and delivery checks in `docs/superpowers/verification/2026-12-27-pingpimp-bar.md`.
- [x] Review changes, address findings, verify, and commit scoped paths with `git commit -m "style: match PingPimp default WebUI controls and navigation"`.
