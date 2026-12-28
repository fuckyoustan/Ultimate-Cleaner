#!/usr/bin/env python3
"""Package the installable module without tests or cleaner source files."""

import argparse
from pathlib import Path
import re
import shutil
import stat
import tempfile
import zipfile


SUPPORTED_ABIS = ("arm64-v8a", "armeabi-v7a", "x86", "x86_64")
ROOT_FILES = ("module.prop", "customize.sh", "uninstall.sh", "exclude_list.txt")
REPLACED_SCRIPTS = {"clear.sh", "clear-lite.sh", "clean_files.sh", "force_compact.sh"}
ABI_BINARY_NAMES = {
    "arm64-v8a": "ultimate-cleaner-arm64",
    "armeabi-v7a": "ultimate-cleaner-arm",
    "x86": "ultimate-cleaner-x86",
    "x86_64": "ultimate-cleaner-x86_64",
}


def validate_release_tag(tag, module_prop):
    values = {}
    for line in module_prop.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    version = values.get("version", "")
    code = values.get("versionCode", "")
    if not re.fullmatch(r"v[1-9][0-9]*", tag) or tag != version:
        raise ValueError(f"release tag {tag!r} must exactly match module version {version!r}")
    if not code.isdecimal() or int(code) != int(tag[1:]):
        raise ValueError("module versionCode must match the numeric release tag")
    return tag


def make_caption(kind, version, sha, test_summary, workflow_url):
    if kind not in {"TEST", "RELEASE"}:
        raise ValueError("build kind must be TEST or RELEASE")
    if not all((version, sha, test_summary, workflow_url)):
        raise ValueError("caption fields must not be empty")
    return f"{version} | {kind} | last commit {sha}\n{test_summary}\n{workflow_url}"


def _add_file(archive, path, archive_name, executable=False):
    info = zipfile.ZipInfo(archive_name)
    info.compress_type = zipfile.ZIP_DEFLATED
    mode = stat.S_IFREG | (0o755 if executable else 0o644)
    info.external_attr = mode << 16
    archive.writestr(info, path.read_bytes())


def create_package(source_root, output_path, binaries, webroot=None):
    root = Path(source_root).resolve()
    output = Path(output_path).resolve()
    try:
        output.relative_to(root)
    except ValueError:
        pass
    else:
        raise ValueError("generated ZIP must be outside the module source tree")
    if set(binaries) != set(SUPPORTED_ABIS):
        raise ValueError("exactly one binary is required for each supported ABI")
    for name in ROOT_FILES:
        path = root / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"required module file is missing: {name}")
    for abi, binary in binaries.items():
        path = Path(binary)
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"binary for {abi} is missing")
    webroot = Path(webroot) if webroot is not None else root / "dist" / "webroot"
    if webroot.is_symlink() or not (webroot / "index.html").is_file():
        raise ValueError("built WebUI is missing; run npm ci and npm run build first")
    for path in sorted(webroot.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"webroot must not contain symlinks: {path.relative_to(webroot)}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ultimate-cleaner-module-") as temporary:
        staging = Path(temporary)
        for name in ROOT_FILES:
            destination = staging / name
            shutil.copyfile(root / name, destination)
            if name in {"customize.sh", "uninstall.sh"}:
                destination.chmod(0o755)
        shutil.copytree(webroot, staging / "webroot")
        binary_dir = staging / "system" / "bin"
        binary_dir.mkdir(parents=True)
        for abi in SUPPORTED_ABIS:
            shutil.copyfile(binaries[abi], binary_dir / ABI_BINARY_NAMES[abi])
            (binary_dir / ABI_BINARY_NAMES[abi]).chmod(0o755)
        with zipfile.ZipFile(output, "w") as archive:
            for path in sorted(staging.rglob("*")):
                if path.is_file():
                    archive_name = path.relative_to(staging).as_posix()
                    _add_file(
                        archive,
                        path,
                        archive_name,
                        executable=(
                            archive_name in {"customize.sh", "uninstall.sh"}
                            or archive_name.startswith("system/bin/")
                        ),
                    )
    return output


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    package = commands.add_parser("package")
    package.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    package.add_argument("--output", type=Path, required=True)
    package.add_argument("--webroot", type=Path, help="built WebUI directory (default: dist/webroot)")
    package.add_argument("--binary", action="append", required=True, metavar="ABI=PATH")
    validate = commands.add_parser("validate-tag")
    validate.add_argument("tag")
    validate.add_argument("--module-prop", type=Path, default=Path(__file__).resolve().parents[1] / "module.prop")
    args = parser.parse_args()
    if args.command == "validate-tag":
        validate_release_tag(args.tag, args.module_prop.read_text(encoding="utf-8"))
        print(f"validated {args.tag}")
        return
    binaries = {}
    for entry in args.binary:
        abi, separator, path = entry.partition("=")
        if not separator or abi in binaries:
            parser.error(f"invalid or duplicate binary mapping: {entry}")
        binaries[abi] = Path(path)
    create_package(args.root, args.output, binaries, webroot=args.webroot)
    print(f"packaged {args.output}")


if __name__ == "__main__":
    main()
