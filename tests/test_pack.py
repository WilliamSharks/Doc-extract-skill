"""Check both packaging entry points and the published skill documents."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path, PurePosixPath

REPO = Path(__file__).resolve().parents[1]
PACK = REPO / "scripts" / "pack_skill.sh"
PY_PACK = PACK.with_suffix(".py")
SOURCE = REPO / ".agents" / "skills" / "doc-extract"
FORBIDDEN_SUFFIXES = {".pyc", ".pyo", ".env", ".key", ".pem", ".exe", ".msi", ".zip", ".db"}
FORBIDDEN_NAMES = {".env", "__pycache__", "runtime", "windows-pack"}
REQUIRED_STEPS = (
    "1. **Confirm what you can read.**",
    "2. **Define the extraction requirements before filling any fields.**",
    "3. **Cite the source for every value. Never invent data.**",
    "4. **Extract each document before combining results.**",
    "5. **Spot-check before delivery.**",
    "6. **Report the results and their limits.**",
)
CATEGORIES = ("Extracted", "Left blank", "To be checked", "Could not be read")
# Split the literals so repository-wide searches do not match the test data.
FORBIDDEN_TEXT = (
    "William" "Sharks/",
    "Doc" "_extract",
    "官" "方引擎",
    "不是正在调用" "官" "方引擎",
    "official" " engine",
    "not calling the " "official" " engine",
    "v1.0" ".0",
    "127.0.0.1:" "8000",
    "DOC_EXTRACT" "_DEMO",
    "DOC_EXTRACT" "_REVIEW_ROOT",
    "A23_" "API_TOKEN",
)


class PackTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.workdir = Path(tempfile.mkdtemp(prefix="pack-skill-test-"))
        self.addCleanup(shutil.rmtree, self.workdir, ignore_errors=True)

    def _assert_same_path(self, printed: str, expected: Path) -> None:
        # Windows may report the same directory as RUNNER~1 or runneradmin.
        self.assertEqual(Path(printed).resolve(), Path(expected).resolve())

    def _assert_printed_paths(self, printed: list[str], expected: list[Path]) -> None:
        self.assertEqual(
            [Path(line).resolve() for line in printed],
            [Path(path).resolve() for path in expected],
        )

    def _zip_names(self, archive: Path) -> list[str]:
        with zipfile.ZipFile(archive) as zf:
            return zf.namelist()

    def _assert_zip_layout(self, names: list[str]) -> None:
        self.assertIn("doc-extract/SKILL.md", names)
        self.assertFalse(any("doc-extract-skill/doc-extract/" in name for name in names))
        self.assertFalse(any(name == "README.md" or name.startswith("README.md/") for name in names))
        for name in names:
            parts = PurePosixPath(name).parts
            self.assertEqual(parts[0], "doc-extract")
            self.assertNotIn("dist", parts)
            self.assertNotIn("tests", parts)
            self.assertNotIn("scripts", parts)
            self.assertNotIn("README.md", parts)
            self.assertNotIn("__pycache__", parts)
            if Path(name).name in FORBIDDEN_NAMES or Path(name).suffix.lower() in FORBIDDEN_SUFFIXES:
                self.fail(f"Forbidden file in the ZIP archive: {name}")

    def _assert_skill_text(self, text: str) -> None:
        self.assertIn("name: doc-extract", text)
        frontmatter = text.split("---", 2)[1]
        descriptions = [
            line.split(":", 1)[1].strip()
            for line in frontmatter.splitlines()
            if line.startswith("description:")
        ]
        self.assertTrue(descriptions and descriptions[0])
        self.assertIn("Excel", descriptions[0])
        self.assertIn("Word", descriptions[0])
        self.assertIn("PDF", descriptions[0])
        headings = [line for line in text.splitlines() if line[:1].isdigit() and ". **" in line]
        self.assertEqual(headings, list(REQUIRED_STEPS))
        for phrase in FORBIDDEN_TEXT:
            self.assertNotIn(phrase, text)
        self.assertNotIn("disable-model-invocation: true", text)
        self.assertNotIn("allowed-tools", text)

    def _fixture_repo(self) -> Path:
        repo = self.workdir / "test repo"
        skill = repo / SOURCE.relative_to(REPO)
        skill.mkdir(parents=True)
        shutil.copy2(SOURCE / "SKILL.md", skill / "SKILL.md")
        (repo / "scripts").mkdir()
        shutil.copy2(PY_PACK, repo / PY_PACK.relative_to(REPO))
        return repo


@unittest.skipUnless(shutil.which("bash"), "the shell wrapper requires bash")
class PackSkillTests(PackTestCase):
    def test_pack_real_source_layout_and_frontmatter(self) -> None:
        output = self.workdir / "doc-extract-skill.zip"
        result = subprocess.run(
            ["bash", str(PACK), "--output", str(output)],
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertTrue(output.is_file())
        self._assert_printed_paths(result.stdout.splitlines(), [output])
        names = self._zip_names(output)
        self._assert_zip_layout(names)
        self.assertFalse(any(name.startswith("doc-extract/scripts/") for name in names))
        with zipfile.ZipFile(output) as zf:
            entry = zf.read("doc-extract/SKILL.md")
        # Compare the original bytes so CRLF checkouts are verified without newline conversion.
        self.assertEqual(entry, (SOURCE / "SKILL.md").read_bytes())
        self._assert_skill_text(entry.decode("utf-8"))

    def test_pack_excludes_junk_beside_skill_entry(self) -> None:
        temp_repo = self._fixture_repo()
        skill = temp_repo / ".agents" / "skills" / "doc-extract"
        (skill / "__pycache__").mkdir()
        (skill / "__pycache__" / "ignored.pyc").write_bytes(b"no")
        (skill / ".env").write_text("SECRET=1\n", encoding="utf-8")
        (skill / "foo.pyc").write_bytes(b"no")
        (skill / "secret.key").write_text("k", encoding="utf-8")
        (skill / "tests").mkdir()
        (skill / "tests" / "test_x.py").write_text("x", encoding="utf-8")
        pack_dir = temp_repo / "scripts"
        shutil.copy2(PACK, pack_dir / "pack_skill.sh")
        output = self.workdir / "from-temp.zip"
        subprocess.run(
            ["bash", str(pack_dir / "pack_skill.sh"), "--output", str(output)],
            check=True,
            capture_output=True,
            text=True,
        )
        names = self._zip_names(output)
        self._assert_zip_layout(names)
        joined = "\n".join(names)
        self.assertNotIn(".env", joined)
        self.assertNotIn(".pyc", joined)
        self.assertNotIn("__pycache__", joined)
        self.assertNotIn("secret.key", joined)

    def test_sync_codebuddy_matches_unique_source(self) -> None:
        destination_parent = self.workdir / "skills"
        stale = destination_parent / "doc-extract" / "leftover.txt"
        stale.parent.mkdir(parents=True)
        stale.write_text("old", encoding="utf-8")
        output = self.workdir / "sync.zip"
        subprocess.run(
            [
                "bash",
                str(PACK),
                "--output",
                str(output),
                "--sync-codebuddy",
                str(destination_parent),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        destination = destination_parent / "doc-extract"
        self.assertTrue((destination / "SKILL.md").is_file())
        self.assertFalse((destination / "scripts").exists())
        self.assertFalse((destination / "tests").exists())
        self.assertFalse(stale.exists())
        self.assertEqual(
            (destination / "SKILL.md").read_text(encoding="utf-8"),
            (SOURCE / "SKILL.md").read_text(encoding="utf-8"),
        )
        for path in destination.rglob("*"):
            self.assertNotIn(path.name, {".env", "__pycache__", "leftover.txt"})
            self.assertNotIn(path.suffix.lower(), {".pyc", ".pyo", ".key", ".pem"})


class PythonPackTests(PackTestCase):
    def _run_python(self, *args, repo=REPO, check=True):
        return subprocess.run(
            [sys.executable, str(repo / PY_PACK.relative_to(REPO)), *map(str, args)],
            cwd=self.workdir,
            capture_output=True,
            text=True,
            check=check,
        )

    def _check_archive(self, output: Path) -> None:
        self._assert_zip_layout(self._zip_names(output))
        with zipfile.ZipFile(output) as archive:
            self.assertEqual(archive.read("doc-extract/SKILL.md"), (SOURCE / "SKILL.md").read_bytes())

    def test_english_help_and_validation_messages(self) -> None:
        help_text = " ".join(self._run_python("--help").stdout.split())
        for phrase in (
            "Package the doc-extract skill",
            "Path to the output ZIP file",
            "Update DIR/doc-extract/ (repeatable)",
            "Compatibility alias for --sync",
        ):
            self.assertIn(phrase, help_text)

        repo = self._fixture_repo()
        (repo / SOURCE.relative_to(REPO) / "SKILL.md").unlink()
        result = self._run_python(repo=repo, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("The skill source must contain a regular SKILL.md file", result.stderr)

        parent = self.workdir / "skills"
        parent.mkdir()
        (parent / SOURCE.name).write_bytes(b"keep")
        result = self._run_python("--output", self.workdir / "invalid.zip", "--sync", parent, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("The sync destination must be a directory", result.stderr)
        self.assertEqual((parent / SOURCE.name).read_bytes(), b"keep")

    def test_python_default_output(self) -> None:
        repo = self._fixture_repo()
        output = repo / "dist" / "doc-extract-skill.zip"
        result = self._run_python(repo=repo)
        self._assert_printed_paths(result.stdout.splitlines(), [output])
        self._check_archive(output)

    def test_python_custom_output(self) -> None:
        relative = Path("output dir") / "custom.zip"
        result = self._run_python("--output", relative)
        output = self.workdir / relative
        self._assert_printed_paths(result.stdout.splitlines(), [output])
        self._check_archive(output)

    def test_skill_and_readme_isolation(self) -> None:
        self._assert_skill_text((SOURCE / "SKILL.md").read_text(encoding="utf-8"))
        for path in (SOURCE / "SKILL.md", REPO / "README.md"):
            with self.subTest(document=path.name):
                text = path.read_text(encoding="utf-8")
                for phrase in FORBIDDEN_TEXT:
                    self.assertNotIn(phrase, text)

    @staticmethod
    def _tree(root: Path) -> dict:
        return {path.relative_to(root): path.read_bytes() if path.is_file() else None
                for path in root.rglob("*")}

    def _check_sync(self, *options) -> None:
        output = self.workdir / "sync.zip"
        args = ["--output", output]
        destinations = []
        for option, directory in options:
            parent = self.workdir / directory / "skills"
            destination = parent / SOURCE.name
            stale = destination / "old" / "leftover.md"
            stale.parent.mkdir(parents=True, exist_ok=True)
            stale.write_bytes(b"old")
            (destination / "SKILL.md").write_bytes(b"obsolete")
            args.extend([option, parent])
            destinations.append(destination)

        result = self._run_python(*args)
        lines = result.stdout.splitlines()
        self._assert_same_path(lines[-1], output)
        self.assertCountEqual(
            [Path(line).resolve() for line in lines[:-1]],
            [Path(path).resolve() for path in destinations],
        )
        self._check_archive(output)
        for destination in destinations:
            self.assertEqual(self._tree(destination), self._tree(SOURCE))

    def test_sync_each_directory(self) -> None:
        for directory in (".codebuddy", ".agents", ".dsh"):
            with self.subTest(directory=directory):
                self._check_sync(("--sync", directory))

    def test_sync_all_directories_together(self) -> None:
        self._check_sync(("--sync", ".codebuddy"), ("--sync", ".agents"), ("--sync", ".dsh"))

    def test_sync_compatible_alias(self) -> None:
        self._check_sync(("--sync-codebuddy", ".codebuddy"))
        self._check_sync(("--sync-codebuddy", ".codebuddy"), ("--sync", ".agents"), ("--sync", ".dsh"))

    def test_reject_overlapping_paths_before_updates(self) -> None:
        parent = self.workdir / "skills"
        destination = parent / SOURCE.name
        destination.mkdir(parents=True)
        previous = destination / "previous.md"
        previous.write_bytes(b"keep")
        output = self.workdir / "previous.zip"
        output.write_bytes(b"keep zip")
        overlap = "Sync destinations must not overlap the skill source or the ZIP path"
        for archive, other, message in (
            (output, SOURCE.parent, overlap),
            (SOURCE / "invalid.zip", self.workdir / "other", "The ZIP output must be a file outside the skill source"),
            (destination / "invalid.zip", self.workdir / "other", overlap),
            (output, destination / "inside", "Sync destinations must not contain one another"),
        ):
            with self.subTest(archive=archive, other=other):
                result = self._run_python("--output", archive, "--sync", parent, "--sync", other, check=False)
                self.assertEqual(result.returncode, 2)
                self.assertIn(message, result.stderr)
                self.assertEqual(previous.read_bytes(), b"keep")
                self.assertEqual(output.read_bytes(), b"keep zip")

    def test_later_sync_error_preserves_previous_output_and_copy(self) -> None:
        output = self.workdir / "previous.zip"
        output.write_bytes(b"original zip")
        first = self.workdir / "first"
        original = first / SOURCE.name / "previous.md"
        original.parent.mkdir(parents=True)
        original.write_bytes(b"original skill")
        invalid = self.workdir / "file"
        invalid.write_bytes(b"already a file")
        result = self._run_python("--output", output, "--sync", first, "--sync", invalid, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(output.read_bytes(), b"original zip")
        self.assertEqual(list(original.parent.iterdir()), [original])
        self.assertEqual(original.read_bytes(), b"original skill")

    def test_tighten_continuous_extract_and_spot_check(self) -> None:
        skill = (SOURCE / "SKILL.md").read_text(encoding="utf-8")
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        self._assert_skill_text(skill)
        for document in (skill, readme):
            with self.subTest(document="SKILL.md" if document is skill else "README.md"):
                for category in CATEGORIES:
                    self.assertIn(f"- **{category}**", document)
                self.assertIn("{field_name}", document)
                self.assertIn('`修正值` ("corrected value")', document)
                self.assertIn("Chinese", document)
                self.assertIn("No file was generated.", document)
                self.assertNotRegex(document.replace("修正值", ""), r"[\u3400-\u9fff]")
                for phrase in (
                    "initial read",
                    "first full read",
                    "do not skip the initial read",
                    "verify every field to be filled",
                    "cross-check the entire result against the source",
                    "The assistant first confirms what is readable, then extracts and verifies "
                    "sources against the agreed requirements.",
                ):
                    self.assertNotIn(phrase.casefold(), document.casefold())

        for phrase in (
            "continuously in the same invocation",
            "deliver everything at once",
            "Only confirm that each file opens",
            "which sheets or pages you can read",
            "Do not read through all the data at this step",
            "clearly structured",
            "parse the structure directly",
            "Check as you extract",
            "only spot-check the row count, key cells",
            "Never silently choose a value",
            "sidecar JSON",
            "temporary helper scripts",
            "Never skip the pre-delivery spot check",
            "Do not connect an external extraction engine",
            "script pipeline",
            "Do not stop after each step to ask for approval",
            "Do not ask the user to confirm individual items along the way",
            "Do not ask for permission to read the files",
            "Do not delay the entire delivery to ask about individual items",
            "Never fill a field without reading the source",
            "Do not reread the source before delivery",
            "Do not go through the output table or the entire result row by row again",
            "conflicts already flagged",
            "Do not check every field that should be filled",
            "Do not review the whole table",
            "return only to the relevant source location",
            "Never reread the entire source for this check",
            "Leave missing values blank",
            "List all corrections, conflicts, and ambiguities under **To be checked**",
        ):
            self.assertIn(phrase, skill)

        for phrase in (
            "continuously in the same invocation",
            "delivers all at once",
            "only confirms that the file opens",
            "which sheets or pages can be read",
            "Do not read through all of the data at this step",
            "goes straight into extraction",
            "direct structured parse",
            "checking is done while extracting",
            "only spot-checks the row count and key cells",
            "helper script in the workbench",
            "external extraction engine",
            "sidecar JSON",
            "never silently chooses a value",
        ):
            self.assertIn(phrase, readme)

        step_one = skill.split(REQUIRED_STEPS[1], 1)[0]
        self.assertIn(REQUIRED_STEPS[0], step_one)
        step_three = skill.split(REQUIRED_STEPS[2], 1)[1].split(REQUIRED_STEPS[3], 1)[0]
        for phrase in (
            "all data rows",
            "read text and tables page by page",
            "read the body text and tables in document order",
        ):
            self.assertNotIn(phrase, step_one)
            self.assertIn(phrase, step_three)
        self.assertIn("Read the source during this step and cite evidence for every value", step_three)
        self.assertIn("record every value you see", step_three)
        self.assertIn("**To be checked**", step_three)
        self.assertIn("Never silently choose a value", step_three)


if __name__ == "__main__":
    unittest.main()
