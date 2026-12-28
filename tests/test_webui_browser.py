from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import unittest

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


BRIDGE = r"""
const persistedLevels = JSON.parse(localStorage.getItem('test-levels') || '{}');
window.testBridge = { commands: [], spawns: [], throwSpawn: false, exitCode: 0, failSave: false, failSaveFile: '', failPackages: false,
    label: 'Test app', rawPackages: 'com.test.app\ncom.android.systemui', excludeConfig: '', includeConfig: '', failConfig: false, holdSave: false, holdSpawn: false, pendingSave: '', pendingSpawn: '', iconCalls: [], iconsUnavailable: false, ramLevel: persistedLevels.ram || '3', fileLevel: persistedLevels.files || '0', saved: {} };
window.ksu = {
    exec(command, _options, callback) {
        const state = window.testBridge;
        state.commands.push(command);
        let output = '', code = 0, error = '';
        if (command.includes('ultimate-cleaner get-level ram')) output = state.ramLevel;
        else if (command.includes('ultimate-cleaner get-level files')) output = state.fileLevel;
        else if (command.includes('ultimate-cleaner set-level ram --level ')) { state.ramLevel = command.split('--level ')[1]; localStorage.setItem('test-levels', JSON.stringify({ ram: state.ramLevel, files: state.fileLevel })); }
        else if (command.includes('ultimate-cleaner set-level files --level ')) { state.fileLevel = command.split('--level ')[1]; localStorage.setItem('test-levels', JSON.stringify({ ram: state.ramLevel, files: state.fileLevel })); }
        else if (command.startsWith('sed -n')) output = state.ramLevel;
        else if (command.startsWith('cat ') && command.includes('file_cleaner.conf')) output = state.fileLevel;
        else if (command.startsWith("printf '%s' ") && command.includes('_list.txt')) {
            if (state.holdSave) { state.pendingSave = callback; return; }
            const key = command.includes('exclude_list') ? 'excluded' : 'included';
            const file = key === 'excluded' ? 'exclude_list.txt' : 'include_list.txt';
            if (state.failSave || state.failSaveFile === file) { code = 1; error = 'Write denied'; }
            else {
                const encoded = command.match(/printf '%s' '([^']*)'/)?.[1] || '';
                state.saved[key] = command;
                state[key === 'excluded' ? 'excludeConfig' : 'includeConfig'] = atob(encoded);
            }
        } else if (command.startsWith('cat ') && command.includes('_list.txt')) {
            if (state.failConfig) { code = 1; error = 'Protected read denied'; }
            else output = command.includes('exclude_list') ? state.excludeConfig : state.includeConfig;
        }
        else if (command.startsWith('cmd package')) output = 'com.test.launcher/.Home';
        else if (command.startsWith('pm list')) {
            if (state.failPackages) { code = 1; error = 'Package query denied'; }
            else output = command.includes(' -3') ? state.rawPackages.split('\n')[0] : state.rawPackages;
        }
        queueMicrotask(() => window[callback](code, output, error));
    },
    spawn(command, args, _options, callback) {
        const state = window.testBridge;
        state.spawns.push({ command, args: JSON.parse(args) });
        if (state.throwSpawn) throw new Error('Bridge unavailable');
        if (state.holdSpawn) { state.pendingSpawn = callback; return; }
        queueMicrotask(() => { window[callback].stdout.emit('data', 'Test output'); window[callback].emit('exit', state.exitCode); });
    },
    getPackagesIcons(packages) {
        window.testBridge.iconCalls.push(JSON.parse(packages));
        if (window.testBridge.iconsUnavailable) return 'invalid';
        return JSON.stringify(JSON.parse(packages).map(packageName => ({ packageName, icon: 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jCr0AAAAASUVORK5CYII=' })));
    },
    getPackagesInfo(packages) {
        return JSON.stringify(JSON.parse(packages).map(packageName => ({ packageName, appLabel: packageName === 'com.test.app' ? window.testBridge.label : packageName })));
    }
};
"""


class WebUiBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        webroot = ROOT / 'dist' / 'webroot'
        if not (webroot / 'index.html').is_file():
            raise RuntimeError('Build the production WebUI first: npm ci && npm run build')
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(webroot)))
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f'http://127.0.0.1:{cls.server.server_port}/index.html'
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def setUp(self):
        self.context = self.browser.new_context(viewport={'width': 390, 'height': 844}, color_scheme='light')
        self.context.add_init_script(BRIDGE)
        self.page = self.context.new_page()
        self.errors = []
        self.page.on('pageerror', lambda error: self.errors.append(str(error)))
        self.page.goto(self.url)
        self.page.wait_for_function("document.querySelector('#btn-3').getAttribute('aria-pressed') === 'true'")

    def tearDown(self):
        self.context.close()
        self.assertEqual(self.errors, [])

    def open_picker(self):
        self.page.locator('#edit-script-btn').click()
        self.page.locator('.app-item[data-pkg="com.test.app"]').wait_for()

    def test_vue_navigation_and_real_application_icons(self):
        self.assertEqual(self.page.locator('#app').get_attribute('data-v-app'), '')
        self.assertEqual(self.page.locator('nav[aria-label="Main navigation"] a').count(), 3)
        self.open_picker()
        icon = self.page.locator('.app-item[data-pkg="com.test.app"] .app-icon')
        icon.wait_for()
        self.page.wait_for_function("document.querySelector('.app-icon').naturalWidth > 0")
        self.assertTrue(icon.get_attribute('src').startswith('data:image/png;base64,'))
        self.assertEqual(icon.get_attribute('alt'), '')
        self.assertEqual(icon.bounding_box()['width'], 46)
        self.page.locator('#nav-activity').click()
        self.page.locator('#view-activity').wait_for(state='visible')
        self.page.go_back()
        self.page.locator('#view-picker').wait_for(state='visible')

    def test_navigation_focuses_the_visible_page_heading(self):
        for route, heading in (('activity', 'activity-title'), ('picker', 'picker-title-text'), ('cleaner', 'cleaner-title')):
            self.page.locator(f'#nav-{route}').click()
            self.page.locator(f'#{heading}').wait_for(state='visible')
            self.page.wait_for_function('(id) => document.activeElement.id === id', arg=heading, timeout=2000)

    def test_focused_heading_fits_after_keyboard_navigation_at_large_text(self):
        self.page.set_viewport_size({'width': 195, 'height': 422})
        self.page.evaluate("document.documentElement.style.fontSize = '200%'")
        for route, heading in (('picker', 'picker-title-text'), ('activity', 'activity-title'), ('cleaner', 'cleaner-title')):
            self.page.locator(f'#nav-{route}').press('Enter')
            title = self.page.locator(f'#{heading}:focus')
            title.wait_for(timeout=2000)
            rect = title.bounding_box()
            self.assertGreaterEqual(rect['y'], 0)
            self.assertLessEqual(rect['y'] + rect['height'], 422, route)

    def test_pending_cleanup_disables_duplicate_native_operations(self):
        self.page.evaluate('testBridge.holdSpawn = true')
        self.page.locator('#fetch').click()
        self.page.locator('.terminal-loader').wait_for()
        for selector in ('#fetch', '#clean-files', '#clr-lite-btn', '#btn-0', '#file-level-1'):
            self.assertTrue(self.page.locator(selector).is_disabled())
        self.assertEqual(len(self.page.evaluate('testBridge.spawns')), 1)
        self.page.locator('#nav-activity').click()
        self.page.evaluate("window[testBridge.pendingSpawn].stdout.emit('data', '<b>plain output</b>'); window[testBridge.pendingSpawn].emit('exit', 0)")
        self.page.locator('.terminal-loader').wait_for(state='detached')
        self.assertIn('<b>plain output</b>', self.page.locator('.output-terminal-content').inner_text())
        self.assertEqual(self.page.locator('.output-terminal-content b').count(), 0)
        self.page.locator('#nav-cleaner').click()
        self.assertFalse(self.page.locator('#fetch').is_disabled())

    def test_pending_save_blocks_navigation_and_duplicate_writes(self):
        self.open_picker()
        self.page.evaluate('testBridge.holdSave = true')
        self.page.locator('#save-script').click()
        self.page.wait_for_function('Boolean(testBridge.pendingSave)')
        self.assertTrue(self.page.locator('#save-script').is_disabled())
        self.page.locator('#nav-activity').click(force=True)
        self.assertTrue(self.page.locator('#view-picker').is_visible())
        self.page.locator('#cancel-script').click(force=True)
        self.assertTrue(self.page.locator('#view-picker').is_visible())
        self.assertEqual(self.page.evaluate("testBridge.commands.filter(c => c.startsWith(\"printf '%s'\")).length"), 1)
        self.page.evaluate("window[testBridge.pendingSave](1, '', 'Write denied')")
        self.page.locator('#picker-error').wait_for()
        self.assertFalse(self.page.locator('#save-script').is_disabled())

    def test_package_failure_is_recoverable_without_overwriting_protected(self):
        self.page.evaluate("testBridge.failPackages = true; testBridge.excludeConfig = 'com.saved.app'")
        self.page.locator('#nav-picker').click()
        self.page.locator('.picker-load-error').wait_for()
        self.assertTrue(self.page.locator('#save-script').is_disabled())
        self.assertEqual(self.page.evaluate('testBridge.excludeConfig'), 'com.saved.app')
        self.page.evaluate('testBridge.failPackages = false')
        self.page.locator('#retry-apps').click()
        self.page.locator('.app-item[data-pkg="com.test.app"]').wait_for()

    def test_unsupported_icons_have_a_stable_initial_fallback(self):
        self.page.evaluate('testBridge.iconsUnavailable = true')
        self.open_picker()
        row = self.page.locator('.app-item[data-pkg="com.test.app"]')
        self.assertEqual(row.locator('.app-icon-placeholder').inner_text(), 'T')
        self.assertEqual(row.locator('.app-icon-placeholder').bounding_box()['width'], 46)
        self.assertEqual(self.page.evaluate("testBridge.iconCalls.filter(items => items.includes('com.test.app')).length"), 1)

    def test_failed_config_read_blocks_save_until_retry(self):
        self.page.evaluate("testBridge.failConfig = true; testBridge.excludeConfig = 'com.saved.app'")
        self.page.locator('#edit-script-btn').click()
        self.page.locator('.picker-load-error').wait_for()
        self.assertTrue(self.page.locator('#save-script').is_disabled())
        self.assertEqual(self.page.evaluate('testBridge.excludeConfig'), 'com.saved.app')
        self.page.evaluate('testBridge.failConfig = false')
        self.page.locator('#retry-apps').click()
        self.page.locator('.app-item[data-pkg="com.test.app"]').wait_for()
        self.assertFalse(self.page.locator('#save-script').is_disabled())

    def test_picker_navigation_loads_app_lists_once(self):
        self.open_picker()
        self.page.wait_for_function("document.querySelector('.app-item[data-pkg=\"com.test.app\"]') && !document.querySelector('.loading-state')")
        count = self.page.evaluate("testBridge.commands.filter(command => command.startsWith('pm list packages -3')).length")
        self.assertEqual(count, 1)

    def test_independent_levels_and_all_clean_actions(self):
        for level in range(4):
            self.page.locator(f'#btn-{level}').click()
            self.page.wait_for_function(f"document.querySelector('#btn-{level}').getAttribute('aria-pressed') === 'true'")
        for level in range(4):
            self.page.locator(f'#file-level-{level}').click()
            self.page.wait_for_function(f"document.querySelector('#file-level-{level}').getAttribute('aria-pressed') === 'true'")
        self.page.once('dialog', lambda dialog: dialog.accept())
        for selector in ('#fetch', '#clean-files', '#clr-lite-btn'):
            self.page.locator(selector).click()
            self.page.locator('.terminal-loader').wait_for(state='detached')
        spawns = self.page.evaluate('testBridge.spawns')
        self.assertEqual([item['args'] for item in spawns], [
            ['ram', '--level', '3'],
            ['clean-files', '--level', '3'],
            ['stop-apps'],
        ])
        self.assertTrue(all(item['command'].endswith('/ultimate-cleaner') for item in spawns))
        self.page.locator('#nav-activity').click()
        self.page.locator('.clear-terminal').click()
        self.assertEqual(self.page.locator('.output-terminal-content').inner_text(), '')

    def test_extreme_warning_cancel_prevents_cleanup_and_accept_runs_level_three(self):
        self.page.locator('#file-level-3').click()
        self.page.once('dialog', lambda dialog: dialog.dismiss())
        self.page.locator('#clean-files').click()
        self.assertEqual(self.page.evaluate('testBridge.spawns'), [])

        accepted = []
        self.page.once('dialog', lambda dialog: (accepted.append(dialog.message), dialog.accept()))
        self.page.locator('#clean-files').click()
        self.page.locator('.terminal-loader').wait_for(state='detached')
        self.assertIn('.nomedia', accepted[0])
        self.assertIn('gallery', accepted[0].lower())
        self.assertEqual(self.page.evaluate('testBridge.spawns[0].args'), ['clean-files', '--level', '3'])

    def test_saved_ram_and_file_levels_restore_after_reload(self):
        self.page.locator('#btn-1').click()
        self.page.locator('#file-level-2').click()
        self.page.reload()
        self.page.wait_for_function("document.querySelector('#btn-1').getAttribute('aria-pressed') === 'true'")
        self.assertEqual(self.page.locator('#file-level-2').get_attribute('aria-pressed'), 'true')

    def test_theme_follows_system_and_persists_override(self):
        self.assertEqual(self.page.locator('html').get_attribute('data-theme'), 'light')
        self.page.emulate_media(color_scheme='dark')
        self.page.wait_for_function("document.documentElement.dataset.theme === 'dark'")
        self.page.locator('#theme-toggle').select_option('light')
        self.page.reload()
        self.assertEqual(self.page.locator('html').get_attribute('data-theme'), 'light')

    def test_protected_picker_search_keyboard_save_and_navigation(self):
        self.open_picker()
        self.assertEqual(self.page.locator('#tab-included, #tab-excluded').count(), 0)
        self.assertEqual(self.page.locator('#picker-title-text').inner_text(), 'Protected apps')
        row = self.page.locator('.app-item[data-pkg="com.test.app"]')
        row.focus()
        self.page.keyboard.press('Space')
        self.page.wait_for_function("document.querySelector('.app-item[data-pkg=\\\"com.test.app\\\"]').getAttribute('aria-pressed') === 'true'")
        self.assertEqual(row.get_attribute('aria-pressed'), 'true')
        self.page.locator('#app-search').fill('does-not-exist')
        self.assertTrue(self.page.locator('.empty-msg').is_visible())
        self.page.locator('#clear-search-btn').click()
        self.assertTrue(row.is_visible())
        self.page.locator('#toggle-sys-btn').click()
        self.assertTrue(self.page.locator('.app-item[data-pkg="com.android.systemui"]').is_disabled())
        self.assertTrue(self.page.locator('.app-item[data-pkg="com.test.launcher"]').is_disabled())
        self.page.locator('#save-script').click()
        self.page.locator('#view-home').wait_for(state='visible')
        self.assertIn('com.test.app', self.page.evaluate('testBridge.excludeConfig'))
        for back in ('#cancel-script', '#btn-back-home'):
            self.open_picker()
            self.assertEqual(row.get_attribute('aria-pressed'), 'true')
            row.click()
            self.page.locator(back).click()
            self.page.locator('#view-home').wait_for(state='visible')
        self.open_picker()
        self.assertEqual(row.get_attribute('aria-pressed'), 'true')
        self.assertFalse(self.page.evaluate("testBridge.commands.some(command => command.includes('include_list.txt'))"))

    def test_spawn_exception_is_visible_and_action_can_be_retried(self):
        self.page.evaluate('testBridge.throwSpawn = true')
        self.page.locator('#clean-files').click()
        self.page.wait_for_function("document.querySelector('.output-terminal-content').textContent.includes('Bridge unavailable')", timeout=2000)
        self.assertEqual(self.page.locator('.terminal-loader').count(), 0)
        self.page.evaluate('testBridge.throwSpawn = false')
        self.page.locator('#clean-files').click()
        self.page.wait_for_function("document.querySelector('.output-terminal-content').textContent.includes('Temporary file cleanup finished')")

    def test_nonzero_ram_and_stop_exit_are_not_reported_as_success(self):
        self.page.evaluate('testBridge.exitCode = 7')
        for selector in ('#fetch', '#clr-lite-btn'):
            self.page.locator('#nav-activity').click()
            self.page.locator('.clear-terminal').click()
            self.page.locator('#nav-cleaner').click()
            self.page.locator(selector).click()
            self.page.locator('.terminal-loader').wait_for(state='detached')
            self.assertIn('exit 7', self.page.locator('.output-terminal-content').inner_text())

    def test_failed_save_keeps_picker_open_with_error(self):
        self.page.evaluate("testBridge.excludeConfig = 'com.old.protected'")
        self.open_picker()
        self.page.locator('.app-item[data-pkg="com.test.app"]').click()
        self.page.evaluate('testBridge.failSave = true')
        self.page.locator('#save-script').click()
        self.page.wait_for_function("document.querySelector('#view-picker').textContent.includes('Write denied')", timeout=2000)
        self.assertTrue(self.page.locator('#view-picker').is_visible())
        self.assertEqual(self.page.evaluate('testBridge.excludeConfig'), 'com.old.protected')

    def test_invalid_package_output_cannot_inject_markup(self):
        self.page.evaluate("testBridge.rawPackages += '\\ncom.bad.app\"><img src=x onerror=window.packageInjected=true>'")
        self.open_picker()
        self.page.locator('#toggle-sys-btn').click()
        self.assertEqual(self.page.locator('.app-item img[onerror]').count(), 0)
        packages = self.page.locator('.app-item').evaluate_all('(items) => items.map(item => item.dataset.pkg)')
        self.assertEqual(set(packages), {'android', 'com.android.systemui', 'com.android.phone', 'com.test.launcher', 'com.test.app'})
        self.assertFalse(self.page.evaluate('!!window.packageInjected'))

    def test_config_values_are_not_forwarded_as_shell_source(self):
        self.page.evaluate("testBridge.excludeConfig = 'com.test.app $(touch /tmp/injected)' ")
        self.open_picker()
        self.page.locator('#save-script').click()
        self.page.locator('#view-home').wait_for(state='visible')
        commands = self.page.evaluate('testBridge.commands')
        self.assertFalse(any('$(' in command for command in commands))
        self.assertIn('com.test.app', self.page.evaluate('testBridge.excludeConfig'))

    def test_obsolete_stop_list_is_ignored_even_if_unwritable(self):
        self.page.evaluate("testBridge.excludeConfig = 'com.old.protected'; testBridge.includeConfig = 'com.legacy.system'; testBridge.failSaveFile = 'include_list.txt'")
        self.open_picker()
        self.page.locator('#toggle-sys-btn').click()
        self.assertEqual(self.page.locator('.app-item[data-pkg="com.legacy.system"]').count(), 0)
        self.page.locator('.app-item[data-pkg="com.test.app"]').click()
        self.page.locator('#save-script').click()
        self.page.locator('#view-home').wait_for(state='visible')
        self.assertIn('com.old.protected', self.page.evaluate('testBridge.excludeConfig'))
        self.assertIn('com.test.app', self.page.evaluate('testBridge.excludeConfig'))
        self.assertEqual(self.page.evaluate('testBridge.includeConfig'), 'com.legacy.system')
        self.assertFalse(self.page.evaluate("testBridge.commands.some(command => command.includes('include_list.txt'))"))

    def test_app_labels_are_text_not_markup(self):
        self.page.evaluate("testBridge.label = '<img src=x onerror=window.labelInjected=true> & test'")
        self.open_picker()
        row = self.page.locator('.app-item[data-pkg="com.test.app"]')
        self.assertIn('<img', row.inner_text())
        self.assertEqual(row.locator('img[onerror]').count(), 0)
        self.assertFalse(self.page.evaluate('!!window.labelInjected'))

    def test_pingpimp_bar_and_controls(self):
        self.page.set_viewport_size({'width': 768, 'height': 700})
        nav = self.page.locator('.bottom-nav')
        header = self.page.locator('.app-header')
        last = self.page.locator('.activity-link')
        self.assertEqual(nav.bounding_box()['width'], 768)
        self.assertEqual(nav.bounding_box()['height'], 80)
        self.assertLessEqual(self.page.locator('main').bounding_box()['width'], 500)
        indicator = nav.locator('[aria-current="page"] .nav-symbol').bounding_box()
        self.assertEqual((indicator['width'], indicator['height']), (64, 36))
        self.assertEqual(header.bounding_box()['height'], 76)
        self.assertEqual(self.page.locator('#view-home .page-tile').bounding_box()['width'], 48)
        self.page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
        self.assertGreater(self.page.evaluate('scrollY'), 0)
        self.assertEqual(header.bounding_box()['y'], 0)
        self.assertLessEqual(last.bounding_box()['y'] + last.bounding_box()['height'], nav.bounding_box()['y'])
        self.assertEqual(self.page.locator('.level-button svg').count(), 2)
        self.page.locator('#btn-1').click()
        self.page.locator('#btn-1 svg').wait_for()
        self.assertEqual(self.page.locator('#btn-3 svg').count(), 0)
        self.assertEqual(self.page.locator('#file-level-0 svg').count(), 1)

    def test_pingpimp_protection_switch(self):
        self.page.set_viewport_size({'width': 320, 'height': 640})
        self.page.evaluate("testBridge.label = 'LongName'.repeat(12)")
        self.open_picker()
        row = self.page.locator('.app-item[data-pkg="com.test.app"]')
        switch = row.locator('.app-switch')
        self.assertEqual(switch.count(), 1)
        self.assertEqual(switch.bounding_box()['width'], 47)
        self.assertEqual(switch.bounding_box()['height'], 28)
        self.assertEqual(row.locator('.app-icon').bounding_box()['width'], 46)
        self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'), 320)
        knob = switch.locator('.switch-knob')
        off = knob.bounding_box()['x']
        row.press('Space')
        self.assertEqual(row.get_attribute('aria-pressed'), 'true')
        self.assertGreater(knob.bounding_box()['x'], off)
        self.page.locator('#toggle-sys-btn').click()
        locked = self.page.locator('.app-item[data-pkg="com.android.systemui"]')
        self.assertTrue(locked.is_disabled())
        self.assertEqual(locked.get_attribute('aria-pressed'), 'true')
        self.assertEqual(locked.locator('.switch-knob').bounding_box()['x'], knob.bounding_box()['x'])

    def test_long_app_switch_stays_visible_when_tabbing_and_toggling(self):
        self.page.set_viewport_size({'width': 195, 'height': 422})
        self.page.evaluate("document.documentElement.style.fontSize = '200%'; testBridge.label = 'LongName'.repeat(12)")
        self.open_picker()
        row = self.page.locator('.app-item[data-pkg="com.test.app"]')
        switch = row.locator('.app-switch')
        self.page.locator('#toggle-sys-btn').focus()
        for key, selected in (('Tab', 'true'), ('Shift+Tab', 'false')):
            self.page.keyboard.press(key)
            self.assertTrue(row.evaluate('(el) => el === document.activeElement'))
            for action in ('focus', 'toggle'):
                if action == 'toggle':
                    self.page.keyboard.press('Space')
                    self.assertEqual(row.get_attribute('aria-pressed'), selected)
                rect = switch.bounding_box()
                self.assertGreaterEqual(rect['y'], 0, (key, action))
                self.assertLessEqual(rect['y'] + rect['height'], 422, (key, action))
            self.page.keyboard.press('Tab')

    def test_protection_knob_is_distinct_in_forced_colors(self):
        self.open_picker()
        row = self.page.locator('.app-item[data-pkg="com.test.app"]')
        for theme in ('light', 'dark'):
            self.page.emulate_media(forced_colors='active', color_scheme=theme)
            for selected in ('false', 'true'):
                self.assertEqual(row.get_attribute('aria-pressed'), selected)
                track, knob = row.locator('.app-switch, .switch-knob').evaluate_all(
                    '(els) => els.map(el => getComputedStyle(el).backgroundColor)'
                )
                self.assertNotEqual(track, knob, (theme, selected))
                row.press('Space')

    def test_responsive_layout_touch_targets_and_keyboard_focus(self):
        for width in (320, 390, 600, 768, 1024, 1440):
            self.page.set_viewport_size({'width': width, 'height': 900})
            for theme in ('light', 'dark'):
                self.page.evaluate('(theme) => document.documentElement.dataset.theme = theme', theme)
                self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'), width)
                for button in self.page.locator('#view-home button').all():
                    box = button.bounding_box()
                    self.assertGreaterEqual(box['height'], 44)
                    self.assertGreaterEqual(box['width'], 44)
        self.open_picker()
        for width in (320, 600, 1024):
            self.page.set_viewport_size({'width': width, 'height': 700})
            self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'), width)
            self.assertTrue(self.page.locator('label[for="app-search"]').is_visible())
            self.page.locator('#app-search').fill('test')
            boxes = self.page.locator('#view-picker button:visible').evaluate_all(
                '(buttons) => buttons.map(button => { const rect = button.getBoundingClientRect(); return { width: rect.width, height: rect.height }; })'
            )
            self.assertTrue(boxes)
            for box in boxes:
                self.assertGreaterEqual(box['height'], 44)
                self.assertGreaterEqual(box['width'], 44)
        self.page.locator('#clear-search-btn').click()
        self.page.locator('#app-search').focus()
        self.page.keyboard.press('Tab')
        self.assertEqual(self.page.evaluate('document.activeElement.id'), 'toggle-sys-btn')
        self.assertNotEqual(self.page.locator('#toggle-sys-btn').evaluate('(el) => getComputedStyle(el).outlineStyle'), 'none')

    def test_pingpimp_bars_leave_keyboard_focus_visible_at_large_text_sizes(self):
        self.page.evaluate("document.documentElement.style.fontSize = '200%'")
        for width, height in ((320, 640), (195, 422)):
            self.page.set_viewport_size({'width': width, 'height': height})
            self.page.locator('#theme-toggle').focus()
            for control in self.page.locator('#view-home :is(button, a):visible').all():
                self.page.keyboard.press('Tab')
                self.assertTrue(control.evaluate('(el) => el === document.activeElement'))
                rect = control.bounding_box()
                header = self.page.locator('header').bounding_box()
                nav = self.page.locator('nav').bounding_box()
                self.assertGreaterEqual(rect['y'], max(0, header['y'] + header['height']))
                self.assertLessEqual(rect['y'] + rect['height'], min(height, nav['y']))

    def test_level_labels_reflow_at_two_hundred_percent_text_size(self):
        self.page.evaluate("document.documentElement.style.fontSize = '200%'")
        for width in (195, 320, 390):
            self.page.set_viewport_size({'width': width, 'height': 844})
            for button in self.page.locator('.level-button').all():
                self.assertTrue(button.evaluate('(el) => el.scrollWidth <= el.clientWidth'), button.inner_text())
            self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'), width)

    def test_search_placeholder_has_readable_contrast_in_both_themes(self):
        self.open_picker()
        for theme in ('light', 'dark'):
            self.page.locator('#theme-toggle').select_option(theme)
            contrast = self.page.locator('#app-search').evaluate(r'''(input) => {
                const luminance = color => {
                    const channels = color.match(/[\d.]+/g).slice(0, 3).map(Number).map(value => {
                        value /= 255;
                        return value <= .03928 ? value / 12.92 : ((value + .055) / 1.055) ** 2.4;
                    });
                    return channels.reduce((sum, value, i) => sum + value * [.2126, .7152, .0722][i], 0);
                };
                const text = luminance(getComputedStyle(input, '::placeholder').color);
                const background = luminance(getComputedStyle(input.parentElement).backgroundColor);
                return (Math.max(text, background) + .05) / (Math.min(text, background) + .05);
            }''')
            self.assertGreaterEqual(contrast, 4.5, theme)


if __name__ == '__main__':
    unittest.main(verbosity=2)
