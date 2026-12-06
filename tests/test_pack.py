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
    "先确认可读范围",
    "先锁定提取规范，再动笔",
    "带出处抽取，禁止编造",
    "先逐份、再汇总",
    "交付前自检",
    "向用户交代边界",
)
# 拆开书写，避免技能仓全文出现被禁止的连续字面量。
FORBIDDEN_TEXT = (
    "William" "Sharks/",
    "Doc" "_extract",
    "官" "方引擎",
    "不是正在调用" "官" "方引擎",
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
        # Windows 上同一用户目录可能是 8.3 短路径（RUNNER~1）或长路径（runneradmin）。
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
            self.assertNotIn("tests", parts)
            self.assertNotIn("scripts", parts)
            self.assertNotIn("README.md", parts)
            self.assertNotIn("__pycache__", parts)
            if Path(name).name in FORBIDDEN_NAMES or Path(name).suffix.lower() in FORBIDDEN_SUFFIXES:
                self.fail(f"禁入文件出现在 zip 中: {name}")

    def _assert_skill_text(self, text: str) -> None:
        self.assertIn("name: doc-extract", text)
        frontmatter = text.split("---", 2)[1]
        descriptions = [
            line.split(":", 1)[1].strip()
            for line in frontmatter.splitlines()
            if line.startswith("description:")
        ]
        self.assertTrue(descriptions and descriptions[0])
        for step in REQUIRED_STEPS:
            self.assertIn(step, text)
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
            text = zf.read("doc-extract/SKILL.md").decode("utf-8")
        original = (SOURCE / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(text, original)
        self._assert_skill_text(text)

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
        for archive, other in (
            (output, SOURCE.parent),
            (SOURCE / "invalid.zip", self.workdir / "other"),
            (destination / "invalid.zip", self.workdir / "other"),
            (output, destination / "inside"),
        ):
            with self.subTest(archive=archive, other=other):
                result = self._run_python("--output", archive, "--sync", parent, "--sync", other, check=False)
                self.assertEqual(result.returncode, 2)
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
        for phrase in ("已提取", "留空", "待核", "未能读取"):
            self.assertIn(phrase, skill)
            self.assertIn(phrase, readme)

        for phrase in (
            "同一次调用里连续",
            "一次性交付",
            "只确认文件能打开",
            "能读到哪些表或页",
            "不要在这一步把全部数据先通读完",
            "结构清楚",
            "直接按结构解析",
            "边抽边核",
            "只抽查行数、关键单元格",
            "修正值",
            "不得静默选用",
            "侧边 JSON",
            "临时辅助脚本",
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
            "修正值",
            "not chosen silently",
        ):
            self.assertIn(phrase, readme)

        for document in (skill, readme):
            with self.subTest(document="SKILL.md" if document is skill else "README.md"):
                self.assertNotIn("初读", document)
                self.assertNotIn("初次通读", document)
                self.assertNotIn("不省略初读", document)
                self.assertNotIn("核对应填位置", document)
                self.assertNotIn("对照原文核对", document)
                self.assertNotIn("助手先确认可读范围，再按锁定的规范提取并核对出处。", document)

        self.assertIn("交付前抽查不得省略", skill)
        self.assertIn("不要另接外部引擎", skill)
        self.assertIn("脚本流水线", skill)
        self.assertIn("不是每做完一步就停下来向用户请示或等待同意", skill)
        self.assertIn("中途不要向用户逐项确认", skill)
        self.assertIn("不是向用户征求读取许可", skill)
        self.assertIn("不要为了逐项请示而卡住整单交付", skill)
        self.assertIn("严禁不读原文就填", skill)
        self.assertIn("交付前不要再通读原文", skill)
        self.assertIn("也不要把输出表或整份结果再逐行走一遍", skill)
        self.assertIn("已经标记的冲突项", skill)
        self.assertIn("不要抽查全部应填位置", skill)
        self.assertIn("也不要整表复核", skill)
        self.assertIn("只回到相关出处位点修正", skill)
        self.assertIn("禁止为自检再通读整份源文件", skill)

        step_one = skill.split("2. **先锁定提取规范，再动笔。**", 1)[0]
        self.assertIn("1. **先确认可读范围。**", step_one)
        self.assertNotIn("全部数据行", step_one)
        self.assertNotIn("逐页读取文字和表格", step_one)
        self.assertNotIn("按正文和表格的阅读顺序读取", step_one)
        step_three = skill.split("3. **带出处抽取，禁止编造。**", 1)[1].split("4. **先逐份、再汇总。**", 1)[0]
        self.assertIn("全部数据行", step_three)
        self.assertIn("逐页读取文字和表格", step_three)
        self.assertIn("实际读取原文并有出处依据", step_three)




if __name__ == "__main__":
    unittest.main()
