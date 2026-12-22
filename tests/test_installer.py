from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
INSTALLER = (ROOT / "customize.sh").read_text(encoding="utf-8")


class InstallerTests(unittest.TestCase):
    def test_empty_existing_lists_are_migrated_and_legacy_level_is_not_truncated(self):
        self.assertIn('HAS_EXC=1', INSTALLER)
        self.assertIn('HAS_INC=1', INSTALLER)
        self.assertNotIn('[ -n "$EXC" ]', INSTALLER)
        self.assertNotIn('[ -n "$INC" ]', INSTALLER)
        self.assertIn("s/^LVL=\\([0-3]\\)$/\\1/p", INSTALLER)

    def test_installer_selects_each_supported_abi_and_fails_closed(self):
        mappings = {
            "arm64-v8a": "arm64-v8a|arm64)",
            "armeabi-v7a": "armeabi-v7a|arm)",
            "x86": "x86)",
            "x86_64": "x86_64|x64)",
        }
        for abi, case_pattern in mappings.items():
            with self.subTest(abi=abi):
                self.assertIn(case_pattern, INSTALLER)
        self.assertIn('"$MODPATH/native/$ABI/ultimate-cleaner"', INSTALLER)
        self.assertRegex(INSTALLER, r"Unsupported.*ABI|unsupported.*ABI")
        self.assertIn("abort", INSTALLER)

    def test_installer_places_only_the_selected_executable(self):
        self.assertIn('"$MODPATH/ultimate-cleaner"', INSTALLER)
        self.assertRegex(INSTALLER, r"chmod\s+0755\s+\"\$MODPATH/ultimate-cleaner\"")
        self.assertNotIn('chmod 0755 "$MODPATH"/*.sh', INSTALLER)

    def test_installer_migrates_ram_file_and_app_settings(self):
        self.assertIn("ram_level.conf", INSTALLER)
        self.assertIn("file_cleaner.conf", INSTALLER)
        self.assertIn("exclude_list.txt", INSTALLER)
        self.assertIn("include_list.txt", INSTALLER)
        self.assertRegex(INSTALLER, r"LVL=.*clear\.sh|clear\.sh.*LVL=")
        self.assertNotRegex(INSTALLER, r"(sh|bash)\s+\"?\$MODPATH/(clear|clean_files|force_compact)")

    def test_packaged_binary_paths_are_not_duplicated_after_install(self):
        self.assertIn('rm -rf "$MODPATH/native"', INSTALLER)


if __name__ == "__main__":
    unittest.main(verbosity=2)
