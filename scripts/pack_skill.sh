#!/usr/bin/env bash
set -eu

repo_root=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
exec python3 -I -B - "$repo_root" "$@" <<'PY'
import argparse
from fnmatch import fnmatchcase
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


repo = Path(sys.argv[1])
source = repo / ".agents/skills/doc-extract"
parser = argparse.ArgumentParser(prog="pack_skill.sh", description="打包 Work Buddy 可导入的 doc-extract 技能")
parser.add_argument("--output", type=Path, default=repo / "dist/doc-extract-skill.zip", help="zip 输出路径")
parser.add_argument("--sync-codebuddy", type=Path, metavar="DIR", help="同时更新 DIR/doc-extract/")
args = parser.parse_args(sys.argv[2:])

# Apply exclusions to directory names too, before traversing their contents.
excluded = (
    ".*", "__pycache__", "tests", "runtime", "windows-pack", "venv", "dist",
    "a23_llm_config.local.json*", "*.py[cod]", "*.key", "*.pem", "*.db", "*.db-*",
    "*.sqlite*", "*.exe", "*.msi", "*.zip", "*.dmg", "*.pkg", "*.whl", "*.app",
)


def ignore(directory, names):
    skipped = []
    for name in names:
        path = Path(directory, name)
        if path.is_symlink() or any(fnmatchcase(name.casefold(), pattern) for pattern in excluded):
            skipped.append(name)
        elif not path.is_dir():
            # The skill's own source checks allow Python, shell and Markdown files.
            if not path.is_file() or path.suffix.lower() not in {".py", ".sh", ".md"}:
                skipped.append(name)
    return skipped


def overlaps(first, second):
    return first == second or first in second.parents or second in first.parents


entry = source / "SKILL.md"
scripts = source / "scripts"
if (source != source.resolve() or entry.is_symlink() or not entry.is_file()
        or scripts.is_symlink() or not scripts.is_dir()):
    parser.error("技能源目录需要原始 SKILL.md 文件和 scripts/ 目录")

output = args.output.parent.resolve() / args.output.name
if output.is_dir() or overlaps(output, source):
    parser.error("zip 输出路径须为技能源目录之外的文件")
destination = None
if args.sync_codebuddy is not None:
    destination = args.sync_codebuddy.resolve() / source.name
    if overlaps(destination, source) or overlaps(destination, output):
        parser.error("同步目录不能与技能源目录或 zip 路径重叠")
    if destination.is_symlink() or (destination.exists() and not destination.is_dir()):
        parser.error("同步位置需要目录")
    destination.parent.mkdir(parents=True, exist_ok=True)

output.parent.mkdir(parents=True, exist_ok=True)
stage_parent = destination.parent if destination else output.parent
with TemporaryDirectory(prefix=".pack-skill-", dir=stage_parent) as stage:
    bundle = Path(stage) / source.name
    bundle.mkdir()
    shutil.copy2(entry, bundle / entry.name)
    shutil.copytree(scripts, bundle / "scripts", ignore=ignore)

    # Build a fresh archive so repeated builds cannot retain obsolete entries.
    with TemporaryDirectory(prefix=".pack-zip-", dir=output.parent) as temp:
        archive = Path(temp) / "skill.zip"
        with ZipFile(archive, "w", compression=ZIP_DEFLATED) as package:
            for path in [bundle, *sorted(bundle.rglob("*"))]:
                package.write(path, path.relative_to(stage))
        archive.replace(output)

    if destination:
        previous = Path(stage) / "previous"
        if destination.exists():
            destination.rename(previous)
        try:
            bundle.rename(destination)
        except OSError:
            if previous.exists() and not destination.exists():
                previous.rename(destination)
            raise
        print(destination)
print(output)
PY
