import base64
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import source_cache as cache


class PublicTree:
    def __init__(self):
        self.files = {
            "demo/main.py": b"# mock entrypoint\n", "demo/requirements.txt": b"",
            "demo/backend/__init__.py": b"# mock backend\n",
            "demo/backend/unified/application.py": b"# mock API\n",
        }
        self.blobs = {}
        self.tree = []
        self.requests = []
        for path, data in self.files.items():
            sha = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
            self.blobs["/blobs/" + sha] = data
            self.tree.append(dict(path=path, mode="100644", type="blob", sha=sha))
        denied = ["demo/.env", "demo/A23_data.db", "demo/.a23_token", "demo/A23_llm_config.local.json",
                  "demo/runtime/python.exe", "windows-pack/dist/setup.exe", "releases/product.msi",
                  "demo/backend/local.db", "demo/backend/.env", "demo/backend/runtime/embedded.py",
                  "demo/backend/dist/setup.py", "demo/backend/payload/runtime.py", "demo/backend/cache.whl",
                  "demo/backend/../outside.py", "demo/backend/..\\leak.py", "/demo/backend/absolute.py",
                  "other/demo/main.py", "demo/index.html", "demo/backend/data.json"]
        self.tree.extend(dict(path=p, mode="100644", type="blob", sha="0" * 40) for p in denied)
        self.tree.append(dict(path="demo/backend/link.py", mode="120000", type="blob", sha="0" * 40))
        self.tree.append(dict(path="demo/backend/module.py", mode="160000", type="commit", sha="0" * 40))

    def get(self, path):
        self.requests.append(path)
        if path == "/trees/v1.0.0?recursive=1":
            return {"truncated": False, "tree": self.tree}
        if path not in self.blobs:
            raise AssertionError("请求了白名单以外的对象或版本")
        return {"encoding": "base64", "content": base64.b64encode(self.blobs[path]).decode()}


class TestCache(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = cache.cache_directory({}, windows=False, home=self.home)
        self.tree = PublicTree()
        self.commands = []

    def install(self, command, cwd):
        self.assertEqual(cwd, self.root)
        self.commands.append(command)
        if "venv" in command:
            executable = cache.python_in(Path(command[-1]))
            executable.parent.mkdir(parents=True, exist_ok=True)
            executable.touch()

    def test_platform_paths_and_exclusion(self):
        self.assertEqual(self.root, self.home / ".cache/doc-extract/v1.0.0")
        xdg = self.home / "cache-location"
        self.assertEqual(cache.cache_directory({"XDG_CACHE_HOME": str(xdg)}, False), xdg / "doc-extract/v1.0.0")
        self.assertEqual(cache.cache_directory({"LOCALAPPDATA": str(xdg)}, True), xdg / "doc-extract/cache/v1.0.0")
        review = self.home / "review-root"
        review.mkdir()
        with patch.object(cache, "review_roots", return_value=[review.resolve()]):
            for base in (cache.SKILL, review, self.home / "Doc_extract" / "demo"):
                with self.assertRaises(cache.Unavailable):
                    cache.cache_directory({"XDG_CACHE_HOME": str(base)}, False)
        checkout = self.home / "renamed-product"
        (checkout / "demo/backend").mkdir(parents=True)
        (checkout / "demo/main.py").touch()
        with self.assertRaises(cache.Unavailable):
            cache.cache_directory({"XDG_CACHE_HOME": str(checkout / "subdir")}, False)
        self.assertFalse(self.root.exists())

    def test_fetch_downloads_only_allowed_blobs_and_installs_to_cache_venv(self):
        cache.prepare_cache(self.root, self.tree.get, self.install)
        self.assertEqual(self.tree.requests[0], "/trees/v1.0.0?recursive=1")
        self.assertCountEqual(self.tree.requests[1:], self.tree.blobs)
        actual = {p.relative_to(self.root).as_posix(): p.read_bytes() for p in
                  (self.root / "demo").rglob("*") if p.is_file()}
        self.assertEqual(actual, self.tree.files)
        executable = cache.python_in(self.root / ".venv")
        self.assertEqual(cache.cached_python(self.root), executable)
        self.assertEqual(self.commands[0][-1], str(self.root / ".venv"))
        self.assertEqual(self.commands[1][0], str(executable))
        self.assertEqual(self.commands[1][-2:], ["-r", str(self.root / "demo/requirements.txt")])
        cache.prepare_cache(self.root, lambda _: self.fail("重复下载"), lambda *_: self.fail("重复安装"))

    def test_failed_fetch_never_publishes_partial_source(self):
        def bad_blob(path):
            value = self.tree.get(path)
            return dict(value, content="Yg==") if path.startswith("/blobs/") else value

        with self.assertRaises(cache.Unavailable):
            cache.prepare_cache(self.root, bad_blob, self.install)
        self.assertFalse((self.root / "demo").exists())
        self.assertEqual(self.commands, [])
        cache.prepare_cache(self.root, self.tree.get, self.install)
        self.assertIsNotNone(cache.cached_python(self.root))

    def test_interrupted_dependency_install_is_recoverable(self):
        def broken(command, cwd):
            self.install(command, cwd)
            if "pip" in command:
                raise subprocess.CalledProcessError(1, "fake-installer")

        with self.assertRaises(subprocess.CalledProcessError):
            cache.prepare_cache(self.root, self.tree.get, broken)
        self.assertIsNone(cache.cached_python(self.root))
        cache.prepare_cache(self.root, lambda _: self.fail("已缓存源码"), self.install)
        self.assertIsNotNone(cache.cached_python(self.root))

    def test_truncated_tree_and_symlinked_cache_are_rejected_before_fetch(self):
        with self.assertRaises(cache.Unavailable):
            cache.prepare_cache(self.root, lambda _: {"truncated": True, "tree": []}, self.install)
        target = self.home / "fake-product"
        target.mkdir()
        try:
            (self.root / "demo").symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest("当前用户无创建目录符号链接的权限")
        with self.assertRaises(cache.Unavailable):
            cache.prepare_cache(self.root, lambda _: self.fail("缓存路径应先检查"), self.install)
        self.assertEqual(list(target.iterdir()), [])

    def test_split_git_cache_does_not_use_product_or_skill_directory(self):
        destination = self.home / "standalone"
        skill = destination / ".agents/skills/doc-extract"
        with patch.object(cache, "SKILL", skill):
            with self.assertRaises(cache.Unavailable):
                cache.cache_directory({"XDG_CACHE_HOME": str(destination)}, False)
            self.assertTrue(cache.outside_private(self.root))
