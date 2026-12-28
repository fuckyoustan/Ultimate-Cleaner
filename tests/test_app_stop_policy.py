import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SHELL = shutil.which('sh')
if not SHELL:
    candidate = Path.home() / 'AppData/Local/Programs/MinGit/usr/bin/sh.exe'
    if candidate.is_file():
        SHELL = str(candidate)


@unittest.skipUnless(SHELL, 'a POSIX shell is required for legacy app-stop tests')
class LegacyAppStopPolicyTests(unittest.TestCase):
    def test_failed_safety_checks_do_not_change_swappiness(self):
        source = (ROOT / 'clear.sh').read_text(encoding='utf-8').split('sleep 1', 1)[0]
        for fail_pm in (True, False):
            with self.subTest(fail_pm=fail_pm), tempfile.TemporaryDirectory() as temporary:
                directory = Path(temporary)
                swappiness = directory / 'swappiness'
                swappiness.write_text('73\n')
                zram = directory / 'disksize'
                zram.write_text('1024\n')
                (directory / 'exclude_list.txt').write_text('com.safe.app\n')
                fixture_source = source.replace('MODPATH=/data/adb/modules/UltimateCleaner', f'MODPATH={shlex.quote(directory.as_posix())}')
                fixture_source = fixture_source.replace('/proc/sys/vm/swappiness', shlex.quote(swappiness.as_posix()))
                fixture_source = fixture_source.replace('/sys/block/zram0/disksize', shlex.quote(zram.as_posix()))
                fixture_source = fixture_source.replace('/data/local/tmp/inazuma_cleaner.lock', (directory / 'cleaner.lock').as_posix())
                setup = f"timeout() {{ shift; \"$@\"; }}\npm() {{ {'return 1' if fail_pm else 'printf package:com.test.app'}; }}\ndumpsys() {{ return 0; }}\n"
                fixture = directory / 'safe-failure.sh'
                fixture.write_text(setup + fixture_source, encoding='utf-8', newline='\n')
                environment = dict(os.environ)
                environment['PATH'] = str(Path(SHELL).parent) + os.pathsep + environment['PATH']
                result = subprocess.run([SHELL, str(fixture)], capture_output=True, text=True, env=environment, timeout=10)
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertEqual(swappiness.read_text(), '73\n')
                self.assertFalse((directory / 'cleaner.lock').exists())

    def run_policy(self, script_name, protected='com.safe.app\n', foreground='com.foreground.app/.Main', fail_pm=False):
        source = (ROOT / script_name).read_text(encoding='utf-8')
        block = source.split('# 2. READ CONFIG', 1)[1].split('sleep 1', 1)[0]
        block = '# 2. READ CONFIG' + block
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / 'exclude_list.txt').write_text(protected, encoding='utf-8')
            (directory / 'include_list.txt').write_text('com.legacy.system\n', encoding='utf-8')
            log = directory / 'commands.log'
            setup = f"""
MODPATH={shlex.quote(directory.as_posix())}
LOG={shlex.quote(log.as_posix())}
timeout() {{ shift; "$@"; }}
pm() {{
    [ "$*" = 'list packages -e -3' ] || exit 90
    {'return 1' if fail_pm else "printf 'package:com.running.app\\npackage:com.idle.app\\npackage:com.safe.app\\npackage:com.safe.app.extra\\npackage:com.foreground.app\\npackage:com.android.systemui\\n'"}
}}
dumpsys() {{ printf '%s\\n' {shlex.quote('topResumedActivity=ActivityRecord{abc u0 ' + foreground + ' t1}' if foreground else '')}; }}
ps() {{ printf 'USER PID NAME\\nuser 1 com.running.app\\nuser 2 com.safe.app\\nuser 3 com.legacy.system\\nuser 4 com.android.systemui\\n'; }}
am() {{ printf 'am %s\\n' "$*" >> "$LOG"; }}
killall() {{ printf 'killall %s\\n' "$*" >> "$LOG"; }}
pkill() {{ printf 'pkill %s\\n' "$*" >> "$LOG"; }}
"""
            fixture = directory / 'policy.sh'
            fixture.write_text(setup + block, encoding='utf-8', newline='\n')
            environment = dict(os.environ)
            environment['PATH'] = str(Path(SHELL).parent) + os.pathsep + environment['PATH']
            result = subprocess.run([SHELL, str(fixture)], capture_output=True, text=True, env=environment, timeout=10)
            commands = log.read_text(encoding='utf-8').splitlines() if log.exists() else []
            return result, commands

    def test_all_third_party_apps_are_stopped_except_exact_protected_and_foreground(self):
        for script in ('clear.sh', 'clear-lite.sh'):
            with self.subTest(script=script):
                result, commands = self.run_policy(script)
                self.assertEqual(result.returncode, 0, result.stderr)
                stopped = [line for line in commands if line.startswith('am ')]
                self.assertEqual(stopped, [
                    'am force-stop com.running.app',
                    'am force-stop com.idle.app',
                    'am force-stop com.safe.app.extra',
                ])
                self.assertFalse(any('com.legacy.system' in line for line in commands))
                self.assertFalse(any('com.android.systemui' in line for line in commands))

    def test_unknown_foreground_or_failed_package_query_stops_nothing(self):
        for script in ('clear.sh', 'clear-lite.sh'):
            for options in ({'foreground': ''}, {'fail_pm': True}):
                with self.subTest(script=script, options=options):
                    result, commands = self.run_policy(script, **options)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(commands, [])
