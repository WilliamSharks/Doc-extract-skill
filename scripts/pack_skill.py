"""Build the doc-extract archive and replace any requested skill copies."""

import argparse
from contextlib import ExitStack
from fnmatch import fnmatchcase
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


EXCLUDED = (
    ".*", "__pycache__", "tests", "runtime", "windows-pack", "venv", "dist",
    "*.py[cod]", "*.key", "*.pem", "*.db", "*.db-*",
    "*.sqlite*", "*.exe", "*.msi", "*.zip", "*.dmg", "*.pkg", "*.whl", "*.app",
)


def ignore(directory, names):
    skipped = []
    for name in names:
        path = Path(directory, name)
        if path.is_symlink() or any(fnmatchcase(name.casefold(), pattern) for pattern in EXCLUDED):
            skipped.append(name)
        elif not path.is_dir():
            if not path.is_file() or path.suffix.lower() not in {".py", ".sh", ".md"}:
                skipped.append(name)
    return skipped


def overlaps(first, second):
    return first == second or first in second.parents or second in first.parents


def sync_destinations(parents, source, output, parser):
    destinations = []
    for parent in parents:
        destination = parent.resolve() / source.name
        if overlaps(destination, source) or overlaps(destination, output):
            parser.error("Sync destinations must not overlap the skill source or the ZIP path")
        if destination.is_symlink() or (destination.exists() and not destination.is_dir()):
            parser.error("The sync destination must be a directory")
        if destination in destinations:
            continue
        if any(overlaps(destination, other) for other in destinations):
            parser.error("Sync destinations must not contain one another")
        destinations.append(destination)
    return destinations


def build(source, output, destinations):
    output.parent.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stages:
        stage = Path(stages.enter_context(TemporaryDirectory(prefix=".pack-zip-", dir=output.parent)))
        bundle = stage / source.name
        bundle.mkdir()
        shutil.copy2(source / "SKILL.md", bundle / "SKILL.md")
        scripts = source / "scripts"
        if not scripts.is_symlink() and scripts.is_dir() and any(scripts.iterdir()):
            shutil.copytree(scripts, bundle / "scripts", ignore=ignore)

        archive = stage / "skill.zip"
        with ZipFile(archive, "w", compression=ZIP_DEFLATED) as package:
            for path in [bundle, *sorted(bundle.rglob("*"))]:
                package.write(path, path.relative_to(stage))

        # Stage each rename on its own filesystem. Restore earlier copies if a later update fails.
        with ExitStack() as rollback:
            for destination in destinations:
                destination.parent.mkdir(parents=True, exist_ok=True)
                temp = TemporaryDirectory(prefix=".pack-skill-", dir=destination.parent)
                local_stage = Path(stages.enter_context(temp))
                replacement = local_stage / source.name
                shutil.copytree(bundle, replacement)
                if destination.exists():
                    previous = local_stage / "previous"
                    destination.rename(previous)
                    rollback.callback(previous.rename, destination)
                replacement.rename(destination)
                rollback.callback(destination.rename, replacement)
            archive.replace(output)
            rollback.pop_all()


def main():
    repo = Path(__file__).resolve().parents[1]
    source = repo / ".agents" / "skills" / "doc-extract"
    parser = argparse.ArgumentParser(
        prog=os.environ.get("PACK_SKILL_PROG", "pack_skill.py"),
        description="Package the doc-extract skill",
    )
    parser.add_argument("--output", type=Path, default=repo / "dist/doc-extract-skill.zip",
                        help="Path to the output ZIP file")
    parser.add_argument("--sync", type=Path, action="append", default=[], metavar="DIR",
                        help="Update DIR/doc-extract/ (repeatable)")
    parser.add_argument("--sync-codebuddy", type=Path, metavar="DIR",
                        help="Compatibility alias for --sync")
    args = parser.parse_args()

    entry = source / "SKILL.md"
    if source != source.resolve() or entry.is_symlink() or not entry.is_file():
        parser.error("The skill source must contain a regular SKILL.md file")
    output = args.output.parent.resolve() / args.output.name
    if output.is_dir() or overlaps(output, source):
        parser.error("The ZIP output must be a file outside the skill source")
    if args.sync_codebuddy is not None:
        args.sync.append(args.sync_codebuddy)
    destinations = sync_destinations(args.sync, source, output, parser)
    build(source, output, destinations)
    for destination in destinations:
        print(destination)
    print(output)


if __name__ == "__main__":
    main()
