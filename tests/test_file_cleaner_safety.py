from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
CLEANER = ROOT / "clean_files.sh"
RAM_CLEANER = ROOT / "clear.sh"
APP_CLEANER = ROOT / "clear-lite.sh"


class FileCleanerSafetyTests(unittest.TestCase):
    def test_cleaner_requires_a_valid_level_and_uses_only_named_cache_directories(self):
        self.assertTrue(CLEANER.exists(), "the separate file cleaner must exist")
        script = CLEANER.read_text(encoding="utf-8")

        self.assertIn('case "$LEVEL"', script)
        self.assertIn('/data/user/0/*/cache', script)
        self.assertIn('/data/user_de/0/*/cache', script)
        self.assertIn('/data/data/*/cache', script)
        self.assertNotIn('rm -rf /data/user/0/*', script)
        self.assertNotIn('rm -rf /sdcard', script)
        self.assertNotIn('rm -rf /data/system', script)

    def test_cleaner_checks_each_candidate_directory_before_deleting_contents(self):
        self.assertTrue(CLEANER.exists(), "the separate file cleaner must exist")
        script = CLEANER.read_text(encoding="utf-8")

        self.assertIn('[ -d "$cache_dir" ]', script)
        self.assertIn('find "$cache_dir"', script)
        self.assertIn('-mindepth 1', script)

    def test_overlapping_ram_actions_return_a_failure_status(self):
        for path in (RAM_CLEANER, APP_CLEANER):
            with self.subTest(path=path.name):
                script = path.read_text(encoding="utf-8")
                self.assertIn('exit 75', script)


if __name__ == "__main__":
    unittest.main(verbosity=2)
