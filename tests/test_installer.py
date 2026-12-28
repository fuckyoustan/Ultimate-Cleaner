from pathlib import Path
import os
import shlex
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
INSTALLER = (ROOT / "customize.sh").read_text(encoding="utf-8")
SHELL = shutil.which('sh')
if not SHELL:
    candidate = Path.home() / 'AppData/Local/Programs/MinGit/usr/bin/sh.exe'
    if candidate.is_file():
        SHELL = str(candidate)


class InstallerTests(unittest.TestCase):
    @unittest.skipUnless(SHELL, 'a POSIX shell is required for migration behavior tests')
    def test_migration_preserves_empty_and_populated_protected_lists_without_stop_list(self):
        read_block = INSTALLER.split('EXC="";', 1)[1].split('[ -d "$OLD_DIR" ]', 1)[0]
        write_block = INSTALLER.split('ui_print "- Preserving existing configuration files..."', 1)[1].split('cp -f "$BINARY_SOURCE"', 1)[0]
        for protected in ('', 'com.saved.protected\n'):
            with self.subTest(protected=protected), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                paths = {name: root / name for name in ('OLD_DIR', 'PREVIOUS_DIR', 'LIVE_DIR', 'MODPATH')}
                for path in paths.values():
                    path.mkdir()
                (paths['MODPATH'] / 'exclude_list.txt').write_text('com.default.protected')
                (paths['LIVE_DIR'] / 'exclude_list.txt').write_text(protected)
                (paths['LIVE_DIR'] / 'include_list.txt').write_text('com.obsolete.stop')
                (paths['LIVE_DIR'] / 'clear.sh').write_text('LVL=3\n')
                (paths['LIVE_DIR'] / 'file_cleaner.conf').write_text('2\n')
                setup = '\n'.join(f'{name}={shlex.quote(path.as_posix())}' for name, path in paths.items()) + '\n'
                script = root / 'migration.sh'
                script.write_text(setup + 'EXC="";' + read_block + write_block, encoding='utf-8', newline='\n')
                environment = dict(os.environ)
                environment['PATH'] = str(Path(SHELL).parent) + os.pathsep + environment['PATH']
                result = subprocess.run([SHELL, str(script)], env=environment, capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((paths['MODPATH'] / 'exclude_list.txt').read_text().strip(), protected.strip())
                self.assertEqual((paths['MODPATH'] / 'ram_level.conf').read_text().strip(), '3')
                self.assertEqual((paths['MODPATH'] / 'file_cleaner.conf').read_text().strip(), '2')
                self.assertFalse((paths['MODPATH'] / 'include_list.txt').exists())

    def test_empty_existing_lists_are_migrated_and_legacy_level_is_not_truncated(self):
        self.assertIn('HAS_EXC=1', INSTALLER)
        self.assertNotIn('HAS_INC', INSTALLER)
        self.assertNotIn('[ -n "$EXC" ]', INSTALLER)
        self.assertNotIn('[ -n "$INC" ]', INSTALLER)
        self.assertIn("s/^LVL=\\([0-3]\\)$/\\1/p", INSTALLER)

    def test_installer_selects_each_supported_abi_and_fails_closed(self):
        mappings = {
            "arm64-v8a": 'arm64-v8a|arm64) ABI="arm64-v8a"',
            "armeabi-v7a": 'armeabi-v7a|arm) ABI="armeabi-v7a"',
            "x86": 'x86) ABI="x86"',
            "x86_64": 'x86_64|x64) ABI="x86_64"',
        }
        for abi, case_pattern in mappings.items():
            with self.subTest(abi=abi):
                self.assertIn(case_pattern, INSTALLER)
        self.assertIn('"$MODPATH/system/bin/ultimate-cleaner-$BINARY_SUFFIX"', INSTALLER)
        self.assertRegex(INSTALLER, r"Unsupported.*ABI|unsupported.*ABI")

    def test_installer_validates_binary_before_removing_legacy_module_or_copying(self):
        validation_at = INSTALLER.index('[ -f "$BINARY_SOURCE" ]')
        remove_old_at = INSTALLER.index('[ -d "$OLD_DIR" ] && rm -rf "$OLD_DIR"')
        copy_at = INSTALLER.index('cp -f "$BINARY_SOURCE" "$MODPATH/ultimate-cleaner"')

        self.assertLess(validation_at, remove_old_at)
        self.assertLess(validation_at, copy_at)
        self.assertIn('rm -rf "$MODPATH/system"', INSTALLER)

    def test_installer_prints_module_device_root_and_install_sections(self):
        for heading in (
            "MODULE INFORMATION",
            "DEVICE INFORMATION",
            "ROOT ENVIRONMENT",
            "CLEANER INSTALLATION",
            "FINALIZATION",
        ):
            with self.subTest(heading=heading):
                self.assertIn(heading, INSTALLER)
        self.assertIn("abort", INSTALLER)

    def test_installer_places_only_the_selected_executable(self):
        self.assertIn('"$MODPATH/ultimate-cleaner"', INSTALLER)
        self.assertRegex(INSTALLER, r"chmod\s+0755\s+\"\$MODPATH/ultimate-cleaner\"")
        self.assertNotIn('chmod 0755 "$MODPATH"/*.sh', INSTALLER)

    def test_installer_migrates_ram_file_and_app_settings(self):
        self.assertIn("ram_level.conf", INSTALLER)
        self.assertIn("file_cleaner.conf", INSTALLER)
        self.assertIn("exclude_list.txt", INSTALLER)
        self.assertNotIn("include_list.txt", INSTALLER)
        self.assertRegex(INSTALLER, r"LVL=.*clear\.sh|clear\.sh.*LVL=")
        self.assertNotRegex(INSTALLER, r"(sh|bash)\s+\"?\$MODPATH/(clear|clean_files|force_compact)")

    def test_packaged_binary_paths_are_not_duplicated_after_install(self):
        self.assertIn('rm -rf "$MODPATH/system"', INSTALLER)


if __name__ == "__main__":
    unittest.main(verbosity=2)
