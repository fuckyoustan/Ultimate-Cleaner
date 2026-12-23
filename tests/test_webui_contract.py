from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "webroot" / "index.html").read_text(encoding="utf-8")
SCRIPT = (ROOT / "webroot" / "script.js").read_text(encoding="utf-8")
CSS = (ROOT / "webroot" / "style.css").read_text(encoding="utf-8")
MODULE = (ROOT / "module.prop").read_text(encoding="utf-8")
INSTALLER = (ROOT / "customize.sh").read_text(encoding="utf-8")
CLEANER_SCRIPTS = "\n".join((ROOT / name).read_text(encoding="utf-8") for name in ("clear.sh", "clear-lite.sh", "clean_files.sh"))


class WebUiContractTests(unittest.TestCase):
    def test_ultimate_cleaner_brand_and_module_paths_are_consistent(self):
        self.assertIn("id=UltimateCleaner", MODULE)
        self.assertIn("name=Ultimate Cleaner", MODULE)
        self.assertIn("author=@fuckyoustan", MODULE)
        self.assertNotIn("updateJson=", MODULE)
        self.assertIn("Ultimate Cleaner", HTML)
        self.assertIn('grep_prop author "$MODPATH/module.prop"', INSTALLER)
        self.assertIn("/data/adb/modules/UltimateCleaner", SCRIPT)
        self.assertIn("/data/adb/modules/UltimateCleaner", CLEANER_SCRIPTS)
        self.assertIn("/data/adb/modules/InazumaRamCleaner", INSTALLER)

    def test_ram_and_file_cleaning_have_independent_levels_and_actions(self):
        for control_id in ("btn-0", "btn-1", "btn-2", "btn-3", "file-level-0", "file-level-1", "file-level-2", "file-level-3", "clean-files"):
            with self.subTest(control_id=control_id):
                self.assertIn(f'id="{control_id}"', HTML)

        self.assertIn("ultimate-cleaner", SCRIPT)
        self.assertIn("get-level ${target}", SCRIPT)
        self.assertIn("set-level ram --level", SCRIPT)
        self.assertIn("set-level files --level", SCRIPT)
        self.assertIn("['clean-files', '--level', String(level)]", SCRIPT)
        self.assertIn("ram --level", SCRIPT)
        self.assertIn("stop-apps", SCRIPT)
        self.assertNotIn("clear.sh", SCRIPT)
        self.assertNotIn("clean_files.sh", SCRIPT)

    def test_extreme_level_warns_about_nomedia_before_cleanup(self):
        self.assertIn('id="file-level-3"', HTML)
        self.assertIn("Extreme uses a fixed allowlist", HTML)
        self.assertIn(".nomedia", SCRIPT)
        self.assertIn("gallery apps", SCRIPT)
        self.assertIn("confirm(", SCRIPT)
        self.assertIn("['clean-files', '--level', String(level)]", SCRIPT)

    def test_theme_control_supports_system_light_and_dark_modes(self):
        self.assertIn('id="theme-toggle"', HTML)
        self.assertIn("prefers-color-scheme: dark", CSS)
        self.assertIn("localStorage", SCRIPT)

    def test_miuix_css_tokens(self):
        self.assertIn("--page", CSS)
        self.assertIn("--surface", CSS)
        self.assertIn("--accent", CSS)
        self.assertIn("border-radius", CSS)

    def test_document_is_zoomable_and_has_application_landmarks(self):
        self.assertIn('<html lang="en">', HTML)
        self.assertNotIn("user-scalable=no", HTML)
        self.assertNotIn("maximum-scale=1", HTML)
        for landmark in ("<header", "<main", "<footer"):
            with self.subTest(landmark=landmark):
                self.assertIn(landmark, HTML)

    def test_every_interactive_control_uses_a_native_button(self):
        self.assertIn('id="clr-lite-btn"', HTML)
        self.assertIn("<button", HTML)
        self.assertNotIn('<div class="button" id="clr-lite-btn"', HTML)
        self.assertIn('<button type="button" class="app-item', SCRIPT)

    def test_picker_state_updates_are_exposed_to_assistive_technology(self):
        self.assertIn("tabExcluded.setAttribute('aria-pressed', String(isExc));", SCRIPT)
        self.assertIn("tabIncluded.setAttribute('aria-pressed', String(!isExc));", SCRIPT)
        self.assertIn("toggleSysBtn.setAttribute('aria-pressed', String(showSystem));", SCRIPT)

    def test_document_has_one_heading_root_and_a_visible_search_label(self):
        self.assertEqual(HTML.count('<h1'), 1)
        self.assertIn('<label class="search-label" for="app-search">Search applications</label>', HTML)
        self.assertEqual(HTML.count('<main'), 1)

    def test_app_picker_buttons_reset_native_button_chrome(self):
        self.assertIn(".app-item {", CSS)
        for declaration in ("width: 100%", "border: 0", "background: transparent", "color: inherit", "font: inherit", "text-align: left"):
            with self.subTest(declaration=declaration):
                self.assertIn(declaration, CSS)

    def test_app_picker_button_contents_are_valid_and_search_label_stays_visible(self):
        self.assertIn('<span class="app-info">', SCRIPT)
        self.assertNotIn('<div class="app-info">', SCRIPT)
        self.assertNotIn(".search-label { display: none", CSS)

    def test_buttons_have_distinct_active_and_disabled_visual_states(self):
        self.assertIn("button:active:not(:disabled)", CSS)
        self.assertIn("button:disabled", CSS)

    def test_stop_action_description_matches_its_memory_work(self):
        self.assertIn("Stops selected apps and reclaims memory", HTML)
        self.assertNotIn("app-only action", HTML)

    def test_processing_status_does_not_animate_indefinitely(self):
        self.assertNotIn("setInterval(", SCRIPT)
        self.assertNotIn("terminal-dots", SCRIPT)


if __name__ == "__main__":
    unittest.main(verbosity=2)
