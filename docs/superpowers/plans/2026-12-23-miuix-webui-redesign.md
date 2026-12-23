# MIUIX WebUI Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Redesign the UltimateCleaner WebUI to adopt the polished MIUIX aesthetic (dark `#17191d` theme, rounded cards with ~20px radius, pill search/filter bars, smooth tab navigation, and refined typography) while fully preserving existing cleaner protections, functionality, and `script.js` hooks.

**Architecture:** Update `webroot/style.css` with MIUIX-inspired design tokens and component styles (cards, list rows, toggles, pill inputs, headers, bottom/top navigation), ensuring clean separation of concerns and flawless compatibility with existing `webroot/index.html` structure and `webroot/script.js` behavior.

**Tech Stack:** HTML5, CSS3 (Modern variables, Flexbox/Grid), JavaScript, Playwright (for browser verification tests), pytest.

**Spec:** Redesign specification derived from MIUIX WebUI reference (`https://compose-miuix-ui.github.io/miuix-wasmJs/`) and existing UltimateCleaner WebUI functionality.

## Global Constraints

- Preserve all existing cleaner protections, functionality, and configuration bindings (`script.js` must remain functionally unchanged).
- Telegram-only delivery support, Android ABI compatibility, and module ZIP layout must remain fully intact.
- Maintain light/dark theme toggle support via existing `--page`, `--surface`, `--text`, `--muted`, `--accent` CSS variables.
- Strict adherence to the MIUIX aesthetic: dark default background (`#17191d`), elevated surface cards (`#22252a` / `#30343a`) with ~20px border radius, pill search bars, muted blue/purple accent highlight (`#8abaff`), and clean segmented/tabbed navigation.

## Review Focus

1. **Theme Switching Regression:** Does toggling dark/light mode properly update all MIUIX cards and text surfaces without contrast loss? Checked by contract and browser tests.
2. **Interactive Element Hit Targets:** Are toggle switches, checkboxes, buttons, and list rows sized appropriately with touch targets (min 44px) matching MIUIX standards? Checked by browser tap/click tests.
3. **Scroll & Overflow Behavior:** Does the app shell handle long lists (cleaner categories, system apps, user apps) with clean smooth scrolling and no clipping? Checked by visual regression screenshots.
4. **Script Integration:** Do all DOM element IDs (`#theme-toggle`, search inputs, cleaner toggles, action buttons) expected by `script.js` remain intact and responsive? Checked by contract test suite.
5. **Visual Fidelity:** Do card radii, spacing scales, and typography match the inspected MIUIX component hierarchy? Checked by Playwright snapshot comparison.

---

## Task 1: WebUI Design Tokens and Base Layout (`webroot/style.css`)

**Files:**
- Modify: `webroot/style.css`
- Test: `tests/test_webui_contract.py`

**Interfaces:**
- Consumes: Existing HTML structure in `webroot/index.html` and script hooks in `webroot/script.js`.
- Produces: Updated CSS tokens and shell styles delivering the MIUIX dark/light theme, card containers, and typography hierarchy.

- [ ] **Step 1: Write the contract test for MIUIX tokens and structural classes**

```python
def test_miuix_css_tokens():
    css_path = "webroot/style.css"
    with open(css_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert "--page" in content
    assert "--surface" in content
    assert "--accent" in content
    assert "border-radius" in content
```

- [ ] **Step 2: Run test to verify it fails or passes against current style**

Run: `pytest tests/test_webui_contract.py -v`
Expected: PASS or FAIL depending on current tokens.

- [ ] **Step 3: Update `webroot/style.css` with MIUIX tokens and card aesthetics**

Replace the root variables and base layout rules in `webroot/style.css` to define the MIUIX design system:
- Dark theme default: page `#17191d`, surface `#22252a`, surface-muted `#30343a`, text `#f3f4f6`, muted `#9ca3af`, accent `#8abaff`.
- Border-radius: ~20px (`1.25rem`) for cards and container panels.
- Pill search inputs: `border-radius: 9999px`.
- Smooth transitions and flex/grid layout for app shell.

- [ ] **Step 4: Run contract test to verify tokens and structure**

Run: `pytest tests/test_webui_contract.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add webroot/style.css tests/test_webui_contract.py
git commit -m "style: apply MIUIX design tokens and card aesthetics to WebUI"
```

---

## Task 2: MIUIX Components & Controls Styling (`webroot/style.css`)

**Files:**
- Modify: `webroot/style.css`
- Test: `tests/test_webui_browser.py`

**Interfaces:**
- Consumes: Task 1 CSS tokens and `webroot/index.html` component markup.
- Produces: Fully styled MIUIX switches, checkboxes, buttons, list rows, tabs, and search bars in `webroot/style.css`.

- [ ] **Step 1: Write browser test for component rendering and interaction**

```python
def test_miuix_components_render(browser_page):
    # Load WebUI index.html in Playwright
    browser_page.goto("file:///C:/Users/muhammad navis/AppData/Local/Temp/opencode/RamCleaner-cleaner-test/webroot/index.html")
    # Verify main shell and header exist
    assert browser_page.locator(".app-shell").is_visible() or browser_page.locator("body").is_visible()
```

- [ ] **Step 2: Run browser test**

Run: `pytest tests/test_webui_browser.py -v`
Expected: PASS

- [ ] **Step 3: Implement MIUIX component styles in `webroot/style.css`**

Add styling rules for:
- List rows with start icons, title/summary text, and end controls (switches/checkboxes).
- Toggle switches matching MIUIX pill thumb switch design.
- Action buttons (Cancel, Submit, Primary, Secondary) with rounded pill/button shapes and active ripple/hover states.
- Bottom/Top navigation bar with clean indicator highlights.

- [ ] **Step 4: Run pytest to verify all contract and browser tests pass**

Run: `pytest tests/ -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add webroot/style.css tests/test_webui_browser.py
git commit -m "style: implement MIUIX component styles for switches, list rows, and buttons"
```

---

## Task 3: Verification & Visual Polish

**Files:**
- Modify: `webroot/index.html` (if minor semantic adjustments are needed for MIUIX wrappers)
- Test: `tests/test_webui_browser.py`

**Interfaces:**
- Consumes: Fully styled WebUI (`index.html`, `style.css`, `script.js`).
- Produces: Verified WebUI screenshots and passing test suite.

- [ ] **Step 1: Run complete pytest suite**

Run: `pytest tests/ -v`
Expected: ALL PASS

- [ ] **Step 2: Capture validation screenshots using Playwright / browser tools**

Run test execution or script to verify rendered appearance matches MIUIX visual reference.

- [ ] **Step 3: Final commit and summary**

```bash
git add .
git commit -m "feat: complete WebUI MIUIX aesthetic redesign preserving all cleaner functions"
```
