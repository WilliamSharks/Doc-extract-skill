"""Structure checks for scripts/pack_skill.sh."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PACK = REPO / "scripts" / "pack_skill.sh"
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


class PackSkillTests(unittest.TestCase):
    def setUp(self) -> None:
        self.workdir = Path(tempfile.mkdtemp(prefix="pack-skill-test-"))
        self.addCleanup(shutil.rmtree, self.workdir, ignore_errors=True)

    def _zip_names(self, archive: Path) -> list[str]:
        with zipfile.ZipFile(archive) as zf:
            return zf.namelist()

    def _assert_zip_layout(self, names: list[str]) -> None:
        self.assertIn("doc-extract/SKILL.md", names)
        self.assertFalse(any("doc-extract-skill/doc-extract/" in name for name in names))
        self.assertFalse(any(name == "README.md" or name.startswith("README.md/") for name in names))
        for name in names:
            parts = Path(name).parts
            self.assertEqual(parts[0], "doc-extract")
            self.assertNotIn("tests", parts)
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

    def test_pack_real_source_layout_and_frontmatter(self) -> None:
        output = self.workdir / "doc-extract-skill.zip"
        result = subprocess.run(
            ["bash", str(PACK), "--output", str(output)],
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertTrue(output.is_file())
        self.assertIn(str(output), result.stdout)
        names = self._zip_names(output)
        self._assert_zip_layout(names)
        self.assertFalse(any(name.startswith("doc-extract/scripts/") for name in names))
        with zipfile.ZipFile(output) as zf:
            text = zf.read("doc-extract/SKILL.md").decode("utf-8")
        original = (SOURCE / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(text, original)
        self._assert_skill_text(text)

    def test_pack_excludes_junk_beside_skill_entry(self) -> None:
        temp_repo = self.workdir / "repo"
        skill = temp_repo / ".agents" / "skills" / "doc-extract"
        skill.mkdir(parents=True)
        shutil.copy2(SOURCE / "SKILL.md", skill / "SKILL.md")
        (skill / "__pycache__").mkdir()
        (skill / "__pycache__" / "ignored.pyc").write_bytes(b"no")
        (skill / ".env").write_text("SECRET=1\n", encoding="utf-8")
        (skill / "foo.pyc").write_bytes(b"no")
        (skill / "secret.key").write_text("k", encoding="utf-8")
        (skill / "tests").mkdir()
        (skill / "tests" / "test_x.py").write_text("x", encoding="utf-8")
        pack_dir = temp_repo / "scripts"
        pack_dir.mkdir()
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


if __name__ == "__main__":
    unittest.main()
