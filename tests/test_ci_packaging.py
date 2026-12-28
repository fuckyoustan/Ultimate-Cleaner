from pathlib import Path
import sys
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class PackageModuleTests(unittest.TestCase):
    def test_package_contains_module_files_and_all_abi_binaries_only(self):
        from package_module import create_package

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source"
            source.mkdir()
            (source / "module.prop").write_text("version=v1\nversionCode=1\n", encoding="utf-8")
            (source / "customize.sh").write_text("#!/bin/sh\n", encoding="utf-8")
            (source / "uninstall.sh").write_text("#!/bin/sh\n", encoding="utf-8")
            (source / "exclude_list.txt").write_text("", encoding="utf-8")
            (source / "include_list.txt").write_text("", encoding="utf-8")
            (source / "clean_files.sh").write_text("legacy cleaner", encoding="utf-8")
            (source / "tests").mkdir()
            (source / "tests" / "test.py").write_text("test", encoding="utf-8")
            (source / "webroot").mkdir()
            (source / "webroot" / "index.html").write_text("legacy source must not ship", encoding="utf-8")
            built = source / "dist" / "webroot"
            (built / "assets").mkdir(parents=True)
            (built / "index.html").write_text('bundled Vue <script src="./assets/app.js"></script>', encoding="utf-8")
            (built / "assets" / "app.js").write_text("production bundle", encoding="utf-8")
            binaries = {}
            for abi in ("arm64-v8a", "armeabi-v7a", "x86", "x86_64"):
                binary = root / f"ultimate-cleaner-{abi}"
                binary.write_bytes(b"ELF-test")
                binaries[abi] = binary
            output = root / "module.zip"

            create_package(source, output, binaries)

            with zipfile.ZipFile(output) as archive:
                names = set(archive.namelist())
                for name in ("module.prop", "customize.sh", "uninstall.sh", "exclude_list.txt"):
                    self.assertIn(name, names)
                self.assertNotIn("include_list.txt", names)
                self.assertIn("customize.sh", names)
                self.assertIn("webroot/index.html", names)
                self.assertIn("webroot/assets/app.js", names)
                self.assertIn(b"bundled Vue", archive.read("webroot/index.html"))
                self.assertFalse(any(name.startswith(("node_modules/", "ui/", "dist/")) for name in names))
                self.assertNotIn("clean_files.sh", names)
                self.assertFalse(any(name.startswith("tests/") for name in names))
                archive_names = {
                    "arm64-v8a": "system/bin/ultimate-cleaner-arm64",
                    "armeabi-v7a": "system/bin/ultimate-cleaner-arm",
                    "x86": "system/bin/ultimate-cleaner-x86",
                    "x86_64": "system/bin/ultimate-cleaner-x86_64",
                }
                for abi, archive_name in archive_names.items():
                    self.assertIn(archive_name, names)
                    mode = archive.getinfo(archive_name).external_attr >> 16
                    self.assertTrue(mode & 0o111)
                self.assertFalse(any(name.startswith("native/") for name in names))

            (source / "include_list.txt").unlink()
            create_package(source, output, binaries)
            with zipfile.ZipFile(output) as archive:
                self.assertNotIn("include_list.txt", archive.namelist())

            (built / "index.html").unlink()
            with self.assertRaisesRegex(ValueError, "build|built"):
                create_package(source, output, binaries)

    def test_packager_accepts_explicit_built_webui_directory(self):
        from package_module import create_package

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source"
            source.mkdir()
            for name in ("module.prop", "customize.sh", "uninstall.sh", "exclude_list.txt"):
                (source / name).write_text("", encoding="utf-8")
            built = root / "built-ui"
            built.mkdir()
            (built / "index.html").write_text("external built UI", encoding="utf-8")
            binaries = {}
            for abi in ("arm64-v8a", "armeabi-v7a", "x86", "x86_64"):
                binaries[abi] = root / abi
                binaries[abi].write_bytes(b"ELF")
            create_package(source, root / "module.zip", binaries, webroot=built)
            with zipfile.ZipFile(root / "module.zip") as archive:
                self.assertEqual(archive.read("webroot/index.html"), b"external built UI")

    def test_packager_rejects_a_webroot_symlink_and_an_output_inside_source(self):
        from package_module import create_package

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "source"
            (root / "webroot").mkdir(parents=True)
            for name, value in (("module.prop", "version=v1\nversionCode=1\n"), ("customize.sh", ""), ("uninstall.sh", ""), ("exclude_list.txt", ""), ("include_list.txt", "")):
                (root / name).write_text(value, encoding="utf-8")
            target = root / "outside.txt"
            target.write_text("not package content", encoding="utf-8")
            link = root / "webroot" / "linked.txt"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is unavailable on this host")
            binaries = {}
            for abi in ("arm64-v8a", "armeabi-v7a", "x86", "x86_64"):
                binaries[abi] = Path(temporary) / f"binary-{abi}"
                binaries[abi].write_bytes(b"ELF")
            with self.assertRaises(ValueError):
                create_package(root, root / "generated.zip", binaries)

    def test_packager_rejects_output_path_inside_module_source(self):
        from package_module import create_package

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "source"
            (root / "webroot").mkdir(parents=True)
            for name in ("module.prop", "customize.sh", "uninstall.sh", "exclude_list.txt", "include_list.txt"):
                (root / name).write_text("version=v1\nversionCode=1\n", encoding="utf-8")
            (root / "webroot" / "index.html").write_text("web", encoding="utf-8")
            binaries = {}
            for abi in ("arm64-v8a", "armeabi-v7a", "x86", "x86_64"):
                binaries[abi] = Path(temporary) / f"binary-{abi}"
                binaries[abi].write_bytes(b"ELF")
            with self.assertRaises(ValueError):
                create_package(root, root / "module.zip", binaries)

    def test_release_tag_must_match_module_version(self):
        from package_module import validate_release_tag

        self.assertEqual(validate_release_tag("v1", "version=v1\nversionCode=1\n"), "v1")
        for tag in ("v2", "1", "v01", "v1.0"):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                validate_release_tag(tag, "version=v1\nversionCode=1\n")
        with self.assertRaises(ValueError):
            validate_release_tag("v2", "version=v2\nversionCode=1\n")

    def test_test_and_release_captions_identify_version_commit_tests_and_workflow(self):
        from package_module import make_caption

        test = make_caption("TEST", "v1", "abc123", "12 tests passed", "https://example.test/run/4")
        release = make_caption("RELEASE", "v1", "abc123", "12 tests passed", "https://example.test/run/4")
        self.assertIn("v1 | TEST | last commit abc123", test)
        self.assertIn("v1 | RELEASE | last commit abc123", release)
        for caption in (test, release):
            self.assertIn("12 tests passed", caption)
            self.assertIn("https://example.test/run/4", caption)


class WorkflowTests(unittest.TestCase):
    def test_vue_bundle_is_built_and_tested_before_python_and_packaging(self):
        workflow = (ROOT / ".github/workflows/build.yml").read_text(encoding="utf-8")
        self.assertIn("actions/setup-node@v4", workflow)
        self.assertIn("npm ci", workflow)
        self.assertIn("npm test", workflow)
        self.assertLess(workflow.index("npm run build"), workflow.index("python -m unittest discover"))
        self.assertLess(workflow.index("npm run build"), workflow.index("- name: Package successful build"))
    def test_successful_push_and_manual_builds_send_zip_but_pull_requests_do_not(self):
        workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
        self.assertIn("branches: ['**']", workflow)
        self.assertIn("tags: ['v*']", workflow)
        self.assertIn("workflow_dispatch:", workflow)
        send_step = workflow.split("- name: Send successful build to Telegram", 1)[1].split("- name: Send failed build status to Telegram", 1)[0]
        self.assertIn("github.event_name == 'push' || github.event_name == 'workflow_dispatch'", send_step)
        self.assertIn("TELEGRAM_BOT_TOKEN:", send_step)
        self.assertIn('python tools/send_telegram.py --document "$RUNNER_TEMP/UltimateCleaner.zip"', send_step)
        self.assertNotIn("name: Send successful main build to Telegram", workflow)
        self.assertNotIn("name: Send successful release tag to Telegram", workflow)

    def test_android_binary_command_check_includes_three_character_commands(self):
        workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
        self.assertIn('strings -n 3 "$binary" | grep -Fx "$command"', workflow)

    def test_android_setup_does_not_request_removed_sdk_tools_package(self):
        workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
        android_setup = workflow.split("- name: Install Android NDK", 1)[1].split("- name: Build API 26 cleaner binaries", 1)[0]
        self.assertIn("uses: android-actions/setup-android@v4", android_setup)
        self.assertIn("packages: ''", android_setup)
        self.assertNotIn('sdkmanager "tools"', android_setup)

    def test_non_main_branch_failures_do_not_send_telegram_status(self):
        workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
        self.assertIn("branches: ['**']", workflow)
        failure_step = workflow.split("- name: Send failed build status to Telegram", 1)[1]
        failure_condition = failure_step.split("env:", 1)[0]
        self.assertIn("github.ref == 'refs/heads/main'", failure_condition)

    def test_workflow_packages_before_single_branch_and_tag_delivery_step(self):
        workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
        self.assertIn("refs/tags/v", workflow)
        build_step = workflow.split("- name: Build API 26 cleaner binaries", 1)[1].split("- name: Validate release tag", 1)[0]
        for abi in ("arm64-v8a", "armeabi-v7a", "x86", "x86_64"):
            with self.subTest(abi=abi):
                self.assertIn(abi, build_step)
        self.assertIn('args+=(--binary "$abi=$RUNNER_TEMP/cleaner-binaries/$abi/ultimate-cleaner")', workflow)
        self.assertIn('python tools/package_module.py package --output "$RUNNER_TEMP/UltimateCleaner.zip" "${args[@]}"', workflow)
        package_at = workflow.index("- name: Package successful build")
        delivery_at = workflow.index("- name: Send successful build to Telegram")
        self.assertLess(package_at, delivery_at)
        self.assertIn("if: success() && (github.event_name == 'push' || github.event_name == 'workflow_dispatch')", workflow)
        self.assertIn("validate-tag", workflow)
        self.assertIn("package_module.py", workflow)
        self.assertIn("send_telegram.py", workflow)

    def test_fork_pull_requests_never_reference_telegram_secrets_in_delivery_steps(self):
        workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
        self.assertIn("pull_request", workflow)
        self.assertRegex(workflow, r"if:.*github\.event_name == 'push'")
        self.assertIn("python -m pip install playwright", workflow)
        self.assertIn("python -m playwright install chromium", workflow)
        self.assertIn("npm run build", workflow)
        self.assertNotRegex(workflow, r"upload-artifact|create-release|gh release upload")
        self.assertIn("TELEGRAM_BOT_TOKEN", workflow)
        self.assertIn("TELEGRAM_CHAT_ID", workflow)


if __name__ == "__main__":
    unittest.main(verbosity=2)
