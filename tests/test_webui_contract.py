import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / 'ui/index.html').read_text(encoding='utf-8')
APP = (ROOT / 'ui/src/App.vue').read_text(encoding='utf-8')
PICKER = (ROOT / 'ui/src/components/ProtectedApps.vue').read_text(encoding='utf-8')
BRIDGE = (ROOT / 'ui/src/bridge.js').read_text(encoding='utf-8')
ICON = (ROOT / 'ui/src/components/AppIcon.vue').read_text(encoding='utf-8')
CSS = (ROOT / 'ui/src/style.css').read_text(encoding='utf-8')


class WebUiContractTests(unittest.TestCase):
    def test_vue_is_bundled_locally_and_sources_are_separate(self):
        package = json.loads((ROOT / 'package.json').read_text())
        self.assertIn('vue', package['dependencies'])
        self.assertIn('vite build', package['scripts']['build'])
        self.assertIn("createApp(App).mount('#app')", (ROOT / 'ui/src/main.js').read_text())
        self.assertNotIn('https://', HTML)

    def test_document_and_component_landmarks_allow_zoom(self):
        self.assertIn('<html lang="en">', HTML)
        self.assertNotIn('user-scalable=no', HTML)
        self.assertNotIn('maximum-scale=1', HTML)
        for landmark in ('<header', '<main', '<nav'):
            self.assertIn(landmark, APP)
        self.assertIn('<footer', PICKER)
        self.assertEqual(APP.count('<h1'), 1)
        self.assertIn('for="app-search">Search applications</label>', PICKER)

    def test_pingpimp_palette_and_mobile_dimensions_have_explicit_tokens(self):
        for value in ('#141218', '#211f26', '#d0bcff', '#f7f2fa', '#6750a4'):
            self.assertIn(value, CSS)
        self.assertIn('max-width: 500px', CSS)
        self.assertIn('safe-area-inset-bottom', CSS)
        self.assertIn('min-height: 48px', CSS)
        self.assertIn(':focus-visible', CSS)
        self.assertIn('prefers-reduced-motion', CSS)

    def test_icons_use_native_endpoint_then_bridge_with_reserved_dimensions(self):
        self.assertIn('ksu://icon/${props.pkg}', ICON)
        self.assertIn('resolveIcon(props.pkg)', ICON)
        self.assertIn('width="46" height="46"', ICON)
        self.assertIn('alt=""', ICON)
        self.assertIn('app-icon-placeholder', ICON)
        self.assertIn('getPackagesIcons', BRIDGE)

    def test_protected_selection_is_text_only_and_has_no_stop_list(self):
        for source in (APP, PICKER, BRIDGE):
            self.assertNotIn('v-html', source)
            self.assertNotIn('include_list.txt', source)
            self.assertNotIn('Stop list', source)
        self.assertIn(':aria-pressed="selected.has(app.pkg)"', PICKER)
        self.assertIn('app.isLocked || saving', PICKER)
        self.assertIn('!loaded || loading || saving', PICKER)

    def test_cleaner_contract_preserves_levels_commands_and_warnings(self):
        self.assertIn('/data/adb/modules/UltimateCleaner', BRIDGE)
        self.assertIn("['ram', '--level', String(ramLevel.value)]", APP)
        self.assertIn("['clean-files', '--level', String(fileLevel.value)]", APP)
        self.assertIn("['stop-apps']", APP)
        self.assertIn('confirm(', APP)
        self.assertIn('.nomedia', APP)
        self.assertIn('gallery apps', APP)
        self.assertIn('Notifications may pause until you reopen stopped apps', APP)
        self.assertNotIn('clear.sh', APP)

    def test_theme_choices_and_activity_have_no_endless_animation(self):
        for option in ('system', 'light', 'dark'):
            self.assertIn(f'value="{option}"', APP)
        self.assertIn('prefers-color-scheme: dark', APP)
        self.assertNotIn('setInterval(', APP)
        self.assertNotIn('infinite', CSS)


if __name__ == '__main__':
    unittest.main(verbosity=2)
