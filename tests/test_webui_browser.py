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
    label: 'Test app', rawPackages: 'com.test.app\ncom.android.systemui', excludeConfig: '', includeConfig: '', ramLevel: persistedLevels.ram || '3', fileLevel: persistedLevels.files || '0', saved: {} };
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
            const key = command.includes('exclude_list') ? 'excluded' : 'included';
            const file = key === 'excluded' ? 'exclude_list.txt' : 'include_list.txt';
            if (state.failSave || state.failSaveFile === file) { code = 1; error = 'Write denied'; }
            else {
                const encoded = command.match(/printf '%s' '([^']*)'/)?.[1] || '';
                state.saved[key] = command;
                state[key === 'excluded' ? 'excludeConfig' : 'includeConfig'] = atob(encoded);
            }
        } else if (command.startsWith('cat ') && command.includes('_list.txt')) output = command.includes('exclude_list') ? state.excludeConfig : state.includeConfig;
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
        queueMicrotask(() => { window[callback].stdout.emit('data', 'Test output'); window[callback].emit('exit', state.exitCode); });
    },
    getPackagesInfo(packages) {
        return JSON.stringify(JSON.parse(packages).map(packageName => ({ packageName, appLabel: packageName === 'com.test.app' ? window.testBridge.label : packageName })));
    }
};
"""


class WebUiBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(ROOT / 'webroot')))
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
        self.page.locator('#theme-toggle').click()
        self.page.reload()
        self.assertEqual(self.page.locator('html').get_attribute('data-theme'), 'light')

    def test_picker_search_tabs_keyboard_save_and_navigation(self):
        self.open_picker()
        row = self.page.locator('.app-item[data-pkg="com.test.app"]')
        row.focus()
        self.page.keyboard.press('Space')
        self.page.wait_for_function("document.querySelector('.app-item[data-pkg=\\\"com.test.app\\\"]').getAttribute('aria-pressed') === 'true'")
        self.assertEqual(row.get_attribute('aria-pressed'), 'true')
        self.page.locator('#tab-included').click()
        self.assertEqual(self.page.locator('#tab-included').get_attribute('aria-pressed'), 'true')
        self.assertEqual(row.get_attribute('aria-pressed'), 'false')
        row.click()
        self.page.locator('#tab-excluded').click()
        self.assertEqual(row.get_attribute('aria-pressed'), 'false')
        self.page.locator('#app-search').fill('does-not-exist')
        self.assertTrue(self.page.locator('.empty-msg').is_visible())
        self.page.locator('#clear-search-btn').click()
        self.assertTrue(row.is_visible())
        self.page.locator('#toggle-sys-btn').click()
        self.assertTrue(self.page.locator('.app-item[data-pkg="com.android.systemui"]').is_disabled())
        self.page.locator('#save-script').click()
        self.page.locator('#view-home').wait_for(state='visible')
        self.assertIn('com.test.app', self.page.evaluate('testBridge.includeConfig'))
        self.assertNotIn('com.test.app', self.page.evaluate('testBridge.excludeConfig'))
        for back in ('#cancel-script', '#btn-back-home'):
            self.open_picker()
            self.page.locator(back).click()
            self.page.locator('#view-home').wait_for(state='visible')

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
            self.page.locator('.clear-terminal').click()
            self.page.locator(selector).click()
            self.page.locator('.terminal-loader').wait_for(state='detached')
            self.assertIn('exit 7', self.page.locator('.output-terminal-content').inner_text())

    def test_failed_save_keeps_picker_open_with_error(self):
        self.open_picker()
        self.page.evaluate('testBridge.failSave = true')
        self.page.locator('#save-script').click()
        self.page.wait_for_function("document.querySelector('#view-picker').textContent.includes('Write denied')", timeout=2000)
        self.assertTrue(self.page.locator('#view-picker').is_visible())

    def test_invalid_package_output_cannot_inject_markup(self):
        self.page.evaluate("testBridge.rawPackages += '\\ncom.bad.app\"><img src=x onerror=window.packageInjected=true>'")
        self.open_picker()
        self.page.locator('#toggle-sys-btn').click()
        self.assertEqual(self.page.locator('.app-item img').count(), 0)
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

    def test_failed_second_config_write_rolls_back_first_list(self):
        self.page.evaluate("testBridge.excludeConfig = 'com.old.protected'; testBridge.failSaveFile = 'include_list.txt'")
        self.open_picker()
        self.page.locator('.app-item[data-pkg="com.test.app"]').click()
        self.page.locator('#save-script').click()
        self.page.wait_for_function("document.querySelector('#view-picker').textContent.includes('Write denied')", timeout=2000)
        self.assertIn('com.old.protected', self.page.evaluate('testBridge.excludeConfig'))
        self.assertNotIn('com.test.app', self.page.evaluate('testBridge.excludeConfig'))

    def test_app_labels_are_text_not_markup(self):
        self.page.evaluate("testBridge.label = '<img src=x onerror=window.labelInjected=true> & test'")
        self.open_picker()
        row = self.page.locator('.app-item[data-pkg="com.test.app"]')
        self.assertIn('<img', row.inner_text())
        self.assertEqual(row.locator('img').count(), 0)
        self.assertFalse(self.page.evaluate('!!window.labelInjected'))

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


if __name__ == '__main__':
    unittest.main(verbosity=2)
