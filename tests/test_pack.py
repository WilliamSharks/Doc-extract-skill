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
FALLBACK = "本次由助手使用已有模型直接处理文档，不是正在调用官方引擎。"
FORBIDDEN_SUFFIXES = {".pyc", ".pyo", ".env", ".key", ".pem", ".exe", ".msi", ".zip", ".db"}
FORBIDDEN_NAMES = {".env", "__pycache__", "runtime", "windows-pack"}


class PackSkillTests(unittest.TestCase):
    def setUp(self) -> None:
        self.workdir = Path(tempfile.mkdtemp(prefix="pack-skill-test-"))
        self.addCleanup(shutil.rmtree, self.workdir, ignore_errors=True)

    def _zip_names(self, archive: Path) -> list[str]:
        with zipfile.ZipFile(archive) as zf:
            return zf.namelist()

    def _assert_zip_layout(self, names: list[str]) -> None:
        self.assertIn("doc-extract/SKILL.md", names)
        self.assertTrue(
            any(name.startswith("doc-extract/scripts/") and not name.endswith("/") for name in names)
        )
        self.assertFalse(any("doc-extract-skill/doc-extract/" in name for name in names))
        self.assertFalse(any(name == "README.md" or name.startswith("README.md/") for name in names))
        for name in names:
            parts = Path(name).parts
            self.assertEqual(parts[0], "doc-extract")
            self.assertNotIn("tests", parts)
            self.assertNotIn("__pycache__", parts)
            if Path(name).name in FORBIDDEN_NAMES or Path(name).suffix.lower() in FORBIDDEN_SUFFIXES:
                self.fail(f"禁入文件出现在 zip 中: {name}")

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
        with zipfile.ZipFile(output) as zf:
            text = zf.read("doc-extract/SKILL.md").decode("utf-8")
        original = (SOURCE / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(text, original)
        self.assertIn("name: doc-extract", text)
        frontmatter = text.split("---", 2)[1]
        descriptions = [
            line.split(":", 1)[1].strip()
            for line in frontmatter.splitlines()
            if line.startswith("description:")
        ]
        self.assertTrue(descriptions and descriptions[0])
        self.assertNotIn("disable-model-invocation: true", text)
        self.assertNotIn("allowed-tools", text)
        self.assertIn(FALLBACK, text)

    def test_pack_excludes_junk_from_temporary_repo(self) -> None:
        temp_repo = self.workdir / "repo"
        skill = temp_repo / ".agents" / "skills" / "doc-extract"
        scripts = skill / "scripts"
        scripts.mkdir(parents=True)
        shutil.copy2(SOURCE / "SKILL.md", skill / "SKILL.md")
        for path in (SOURCE / "scripts").iterdir():
            if path.is_file() and not path.is_symlink():
                shutil.copy2(path, scripts / path.name)
        (scripts / "__pycache__").mkdir()
        (scripts / "__pycache__" / "ignored.pyc").write_bytes(b"no")
        (scripts / ".env").write_text("SECRET=1\n", encoding="utf-8")
        (scripts / "foo.pyc").write_bytes(b"no")
        (scripts / "secret.key").write_text("k", encoding="utf-8")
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

    def test_sync_codebuddy_copies_unique_source(self) -> None:
        destination_parent = self.workdir / "skills"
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
        self.assertTrue((destination / "scripts").is_dir())
        self.assertEqual(
            (destination / "SKILL.md").read_text(encoding="utf-8"),
            (SOURCE / "SKILL.md").read_text(encoding="utf-8"),
        )
        self.assertFalse((destination / "tests").exists())
        for path in destination.rglob("*"):
            self.assertNotIn(path.name, {".env", "__pycache__"})
            self.assertNotIn(path.suffix.lower(), {".pyc", ".pyo", ".key", ".pem"})


if __name__ == "__main__":
    unittest.main()
