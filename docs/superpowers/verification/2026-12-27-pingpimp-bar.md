# PingPimp default bar: WebUI verification

Scope: [approved design](../specs/2026-12-27-pingpimp-bar-design.md), three Vue views, local SVGs and shared CSS. Chromium loaded the production bundle with the test KernelSU bridge. Native cleanup, root-manager icons, display cutouts and the Android soft keyboard still need device checks.

## Reproduction and results

- `npm run build`: PASS, Vite 7.3.8 built 14 modules with relative JS and CSS paths in `dist/webroot`.
- `npm test`: PASS, 9 bridge and configuration tests.
- `python -m pytest tests/test_webui_browser.py -k pingpimp -q`: PASS, 3 regressions. The old bar stopped at 500px on a 768px viewport and had no protection switch. At 195×422 with 200% text the focused Protected link originally extended above the viewport. Moving its label below the icons reduced its height from 548px to 328px.
- `python -m pytest tests/ -q --tb=short -o asyncio_default_fixture_loop_scope=function`: PASS, 66 tests and 29 subtests, including 29 browser tests.
- `git diff --check`: PASS, Windows line-ending warnings only.

## Browser checks

The local sweep used `WebUiBrowserTests` with reduced motion and icon fallback. For each route and both explicit themes, set the viewport and root font size below. Starting at Theme, tab through the visible controls and three destinations, then reverse with Shift+Tab. Compare each focused rectangle against the viewport and both bars, check the outline, measure controls and compare document width with viewport width.

| Root font size | Viewports in CSS pixels |
| --- | --- |
| 100% | 320×640, 375×667, 390×844, 844×390, 768×1024, 1440×900 |
| 125% | 390×844 |
| 150% | 375×667, 500×600 |
| 200% | 195×422, 320×640, 390×844, 768×700 |

PASS: 78 combinations, 1,560 keyboard steps, zero page errors, hidden focus targets, missing outlines, undersized controls or horizontal page overflows. Local captures at 390×844: `.antislop-pixel/{cleaner,picker,activity}-{light,dark}.png` (ignored). The automated geometry assertions live in `tests/test_webui_browser.py`.

### Interaction record

- Shell: followed the system theme, selected Light and Dark, reloaded to check persistence and opened each bottom link. The active marker and focused heading followed the route.
- Cleaner: selected each RAM and file level independently, reloaded saved levels, exercised Clean RAM, Clean temporary files and Stop apps, cancelled and accepted Extreme, retried a failed command and opened Protected and Activity. The fixture recorded calls and returned output.
- Protected: searched by name/package, cleared empty results, toggled System apps, changed a row with Space and touch, checked disabled core apps and launcher, then exercised save, cancel, back and retry. A 96-character name preserved the 46px icon and 47×28px switch at 320px width.
- Activity: read session output, changed text size and cleared output to restore the empty state.
- Touch: at 360×740 with reduced motion, tapped levels, search, clear, filter, protection, save, cancel, navigation and Activity controls without page errors. A reduced viewport simulated the keyboard while checking search visibility.

### Independent review follow-up

All three additional browser tests failed on `15db4d7` and passed after the fixes. The 78-case sweep also passed again.

- Long names: at 195×422 and 200% text, a 96-character app name produced a 716px row. Shift+Tab left its switch at y = -279px. Keyboard focus now brings the switch into view with minimal scrolling. With both 64 and 96 characters, Tab and Shift+Tab placed it at y = 31px and 8px respectively, including after Space toggled protection.
- Forced colors: the track and knob originally shared a background. The knob now uses the system button text color. Chromium showed distinct colors for both states in both simulated color schemes.
- Heading focus: the Protected title ended at y = 516px on the same 422px screen. Allowing native focus scrolling brought the entire title into view, ending at y = 414px. The regression checks all three routes after Enter.

## Delivery checks

### Function, content and accessibility

- R-02 PASS: source scan found no em dashes in `ui/src`.
- R-03 PASS: every visible button, link, input and select measured at least 44×44px in the sweep. Gaps separate level choices and navigation targets.
- R-17 PASS: the protected count comes from the selection set.
- R-18 PASS: the views contain settings, application data and command output only.
- R-23 PASS: the approved navigation and local function icons use the existing component; app icons come from the bridge or initials.
- R-24 PASS: Cleaner, Protected and Activity each open their own view.
- R-25 PASS: WCAG luminance calculations with `contrast-check.py` gave minimum text ratios of 4.97:1 light and 5.49:1 dark. Tested outlines reached 3.51:1 light and 3.89:1 dark. Search placeholder contrast also has a browser regression.
- R-26 PASS: the interaction record covers action results, filtering, saved state, navigation and confirmation outcomes.
- R-27 PASS: loading text, empty search and Activity messages, alerts and retry actions describe each state in words.
- R-28 PASS: the app contains no FAQ.
- R-32 PASS: forward and reverse focus remained visible. Native buttons handle keyboard activation, Space moves the switch and native confirmation provides cancellation.
- R-33 PASS: styling lives in Vue templates and `style.css`. Vite builds those files directly.
- R-34 PASS: each theme passed the same 39 route and viewport combinations.
- R-35 PASS: production build, browser suite, keyboard sweep and touch checks recorded above.
- R-36 PASS: results cover the browser fixture only. Lighthouse and field performance were not measured.
- R-37 PASS: the approved design specifies the default PingPimp bar and visual settings before implementation.
- R-38 PASS: test packages and simulated output stay in the fixture. The shipped views use runtime data.
- R-39 PASS: native links, buttons and labelled fields expose names and states. Decorative SVGs and switches are hidden from assistive technology; app images have empty alt text beside labels. Pointer, hover, pressed and disabled styles distinguish availability. The document retains language, title, landmarks, heading order and zoom.
- R-40 PASS: icons reserve 46×46px. The head loads local bundle assets; there is no hero media or third-party script.

### Visual decisions

- R-01 PASS: flat tonal surfaces retain the reference palette and distinguish groups from the page.
- R-04 PASS: chip, folder, shield and search glyphs identify RAM, storage, protection and app lookup.
- R-06 PASS: system sans keeps Android labels legible offline; monospace distinguishes command output.
- R-07 PASS: solid backgrounds keep long package identifiers easy to scan.
- R-08 PASS: directional icons indicate entering or leaving Protected.
- R-09 PASS: checkmarks and switch position show saved or selected states without promotional badges.
- R-10 PASS: opaque bars keep labels readable over scrolling content.
- R-12 PASS: corner shapes and spacing separate rows without large shadows.
- R-13 PASS: solid outlines indicate focus without glow.
- R-14 PASS: each settings group joins its description, level and action. Protected uses one button per app.
- R-19 PASS: press feedback responds to input. Scaling requires `prefers-reduced-motion: no-preference`.
- R-22 PASS: the app list uses package icons or initials and needs no illustration.

### Visual hierarchy

- Direction PASS: the design identifies an Android cleanup tool for root-manager users.
- Dials PASS: ENERGY 1 / RHYTHM 1 / MOTION 1.
- Consistency PASS: repeated settings rows and restrained press feedback keep attention on the current task.
- Focus PASS: cleanup actions, the protection list and session output lead their respective screens.
- Spacing PASS: 14px gutters frame the column and 2px gaps join related rows.
- Accent PASS: violet identifies settings and highlights the selected destination and primary actions.
- Motif PASS: a 48px asymmetric tile introduces each view.

### Quality and resilience

- C-1 PASS: the approved measurements produce a 76px header, 80px bottom bar and 64×36px active marker at normal size.
- C-2 PASS: each visible action has a recorded interaction or native disabled state.
- C-3 PASS: groups correspond to RAM, storage, protection and session output.
- C-4 PASS: long names, fallback icons, failures, pending operations, empty results and enlarged text have browser coverage.
- C-5 PASS: bundle and test counts come from local runs; device limits are explicit.
- R-05 PASS: the 500px content cap keeps labels near their controls on wide screens while the bar spans the viewport.
- R-11 PASS: groups use 16px outside and 5px inside corners; controls and heading tiles have distinct shapes.
- R-15 PASS: labels such as Clean RAM and Clear output name the operation.
- R-16 PASS: Ultimate Cleaner retains its product name. Descriptions explain cleanup effects.
- R-20 PASS: level checks, protected package rows and the activity log identify the utility across themes.
- R-21 PASS: System, Light and Dark remain selectable and persistent.
- R-29 PASS: neutral surfaces use one violet accent with separate error colors.
- R-30 PASS: the requested PingPimp reference guides styling. The app retains its routes, controls and local assets.
- R-31 PASS: the approved design and visual decisions above record the reasons for typography, icons, grouping, spacing and color.

### Narrow screens and input

- Reflow PASS: compact headings and two-column levels fit smaller containers. At up to 17rem, levels stack and app and Protected link text move below the icons.
- Reachability PASS: the bars respect safe-area padding and scroll with the page on short or sufficiently narrow layouts. This keeps enlarged controls visible but can require scrolling to reach navigation.
- Feedback PASS: checks, knob position, lock text, outlines and pressed states remain available without hover or motion.
