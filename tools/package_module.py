#!/usr/bin/env python3
"""Package the installable module without tests or cleaner source files."""

import argparse
from pathlib import Path
import re
import stat
import zipfile


SUPPORTED_ABIS = ("arm64-v8a", "armeabi-v7a", "x86", "x86_64")
ROOT_FILES = ("module.prop", "customize.sh", "uninstall.sh", "exclude_list.txt", "include_list.txt")
REPLACED_SCRIPTS = {"clear.sh", "clear-lite.sh", "clean_files.sh", "force_compact.sh"}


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


def create_package(source_root, output_path, binaries):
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
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w") as archive:
        for name in ROOT_FILES:
            _add_file(archive, root / name, name, executable=name in {"customize.sh", "uninstall.sh"})
        webroot = root / "webroot"
        if webroot.is_symlink() or not webroot.is_dir():
            raise ValueError("webroot is missing")
        for path in sorted(webroot.rglob("*")):
            if path.is_symlink():
                raise ValueError(f"webroot must not contain symlinks: {path.relative_to(root)}")
            if path.is_file():
                _add_file(archive, path, path.relative_to(root).as_posix())
        for abi in SUPPORTED_ABIS:
            _add_file(archive, Path(binaries[abi]), f"native/{abi}/ultimate-cleaner", executable=True)
    return output


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    package = commands.add_parser("package")
    package.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    package.add_argument("--output", type=Path, required=True)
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
    create_package(args.root, args.output, binaries)
    print(f"packaged {args.output}")


if __name__ == "__main__":
    main()
