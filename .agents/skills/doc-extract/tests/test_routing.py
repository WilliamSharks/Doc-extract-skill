import ast
from contextlib import contextmanager, ExitStack
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
import doc_extract as cli
import serve_local
import source_cache as cache


TOKEN = "TEST_TOKEN_NOT_REAL"


def fake_demo(root):
    (root / "backend").mkdir(parents=True)
    (root / "main.py").write_text("raise AssertionError('fixture must never be imported')\n", encoding="ascii")
    return root


class TestRouting(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "TMPDIR") if k in os.environ}
        env.update(HOME=str(self.base), XDG_CACHE_HOME=str(self.base / "cache"), LOCALAPPDATA=str(self.base))
        self.stack.enter_context(patch.dict(os.environ, env, clear=True))
        self.stack.enter_context(patch.object(Path, "cwd", return_value=self.base))
        self.stack.enter_context(patch("socket.socket.connect", side_effect=AssertionError("network disabled")))

    def service(self, ready):
        @contextmanager
        def start(demo, executable):
            yield SimpleNamespace(configured=lambda: ready(demo), token=TOKEN)
        return start

    def test_ready_checkout_precedes_cache_installed_and_assistant(self):
        demo = fake_demo(self.base / "user-product" / "demo")
        with patch.object(cli, "local_service", self.service(lambda path: path == demo)), \
             patch.object(cli, "cache_directory", side_effect=AssertionError("premature cache probe")), \
             patch.object(cli, "Client", side_effect=AssertionError("premature installed probe")):
            result, code = cli.run(cli.options(["--probe", "--fetch", "--demo", str(demo.parent)]))
        self.assertEqual((code, result["mode"], result["source"]), (0, "official", "checkout"))

    def test_existing_usable_cache_needs_no_network_or_private_marker(self):
        root = cache.cache_directory()
        demo = fake_demo(root / "demo")
        executable = cache.python_in(root / ".venv")
        executable.parent.mkdir(parents=True)
        executable.touch()
        with patch.object(cli, "local_service", self.service(lambda path: path == demo)), \
             patch.object(cli, "prepare_cache", side_effect=AssertionError("unnecessary fetch")), \
             patch.object(cli, "Client", side_effect=AssertionError("unnecessary installed probe")):
            result, code = cli.run(cli.options(["--probe", "--fetch"]))
        self.assertEqual((code, result["source"]), (0, "cache"))

    def test_unavailable_checkout_and_failed_fetch_still_try_installed(self):
        demo = fake_demo(self.base / "user-product" / "demo")
        with patch.object(cli, "local_service", self.service(lambda _: False)), \
             patch.object(cli, "prepare_cache", side_effect=OSError("offline")) as fetch, \
             patch.object(cli.Client, "healthy", return_value=True), \
             patch.object(cli.Client, "configured", return_value=True), \
             patch.dict(os.environ, {"A23_API_TOKEN": TOKEN}):
            result, code = cli.run(cli.options(["--demo", str(demo), "--probe", "--fetch"]))
        fetch.assert_called_once()
        self.assertEqual((code, result["mode"], result["source"]), (0, "official", "installed"))

    def test_no_engine_or_inaccessible_tag_hands_back_to_assistant(self):
        with patch.object(cli.Client, "healthy", return_value=False), \
             patch.object(cli, "prepare_cache", side_effect=cache.Unavailable("offline")) as fetch:
            for flags in ([], ["--fetch"]):
                result, code = cli.run(cli.options(["--probe", *flags]))
                self.assertEqual((code, result["mode"]), (0, "assistant"))
                self.assertIn("不是正在调用官方引擎", result["notice"])
            fetch.assert_called_once()

    def test_restricted_checkout_is_rejected_before_product_inspection(self):
        review = self.base / "review-root"
        demo = review / "demo"
        demo.mkdir(parents=True)
        with patch.object(cache, "review_roots", return_value=[review.resolve()]), \
             patch.object(cache, "has_demo", side_effect=AssertionError("review tree inspected")), \
             patch.object(cli.subprocess, "Popen", side_effect=AssertionError("product started")):
            self.assertFalse(cache.usable_demo(demo))
            with self.assertRaises(cache.Unavailable), cli.local_service(demo, Path(sys.executable)):
                self.fail("review tree used")

    def test_default_windows_token_and_explicit_program_are_read_only(self):
        program = self.base / "Programs/文档智能提取"
        (program / "demo").mkdir(parents=True)
        token_file = program / "demo/.a23_token"
        token_file.write_text(TOKEN + "\n", encoding="ascii")
        env = {"LOCALAPPDATA": str(self.base)}
        self.assertTrue(list(cli.installed_tokens(None, env, windows=True)) == [TOKEN], "默认安装目录查找失败")
        self.assertEqual(list(cli.installed_tokens(None, env, windows=False)), [])
        self.assertTrue(list(cli.installed_tokens(program, {}, windows=False)) == [TOKEN], "显式目录查找失败")
        with patch.object(Path, "read_text", side_effect=AssertionError("token file read before environment")):
            self.assertTrue(next(cli.installed_tokens(program, {"A23_API_TOKEN": TOKEN})) == TOKEN)
        self.assertTrue(token_file.read_bytes() == (TOKEN + "\n").encode())

    def test_worker_passes_the_same_ephemeral_loopback_socket_to_uvicorn(self):
        listener = Mock()
        listener.getsockname.return_value = ("127.0.0.1", 49123)
        port_file = self.base / "port"
        fake_uvicorn = SimpleNamespace(Config=Mock(), Server=Mock())
        with patch.dict(sys.modules, {"uvicorn": fake_uvicorn}), \
             patch.object(serve_local.socket, "socket") as create_socket, patch.object(sys, "path", sys.path.copy()):
            create_socket.return_value.__enter__.return_value = listener
            serve_local.serve(port_file)
        listener.bind.assert_called_once_with(("127.0.0.1", 0))
        fake_uvicorn.Config.assert_called_once_with("main:app", host="127.0.0.1", port=0, access_log=False)
        fake_uvicorn.Server.return_value.run.assert_called_once_with(sockets=[listener])
        self.assertEqual(port_file.read_text(), "49123")

    def test_temporary_process_ends_on_success_and_on_failure(self):
        demo = fake_demo(self.base / "checkout/demo")
        real_popen = subprocess.Popen
        children = []
        port_files = []

        def start(command, **kwargs):
            self.assertEqual(kwargs["cwd"], demo)
            self.assertTrue(kwargs["env"]["A23_API_TOKEN"] == TOKEN)
            self.assertTrue(all(TOKEN not in arg for arg in command))
            self.assertEqual((kwargs["stdout"], kwargs["stderr"]), (subprocess.DEVNULL, subprocess.DEVNULL))
            port_files.append(Path(command[-1]))
            child_code = ("from pathlib import Path\nimport sys,time\n"
                          "Path(sys.argv[1]).write_text('49123')\ntime.sleep(25)")
            child = real_popen([sys.executable, "-I", "-B", "-c", child_code, command[-1]], **kwargs)
            children.append(child)
            self.addCleanup(cli.stop, child)
            return child

        with patch.object(cli.subprocess, "Popen", start), patch.object(cli.Client, "healthy", return_value=True), \
             patch.object(cli.secrets, "token_urlsafe", return_value=TOKEN):
            with cli.local_service(demo, Path(sys.executable)) as client:
                self.assertEqual(client.port, 49123)
                self.assertIsNone(children[-1].poll())
            with self.assertRaises(ArithmeticError), cli.local_service(demo, Path(sys.executable)):
                raise ArithmeticError("simulated interruption")
        self.assertTrue(all(p.poll() is not None for p in children))
        self.assertTrue(all(not file.exists() for file in port_files))
        self.assertFalse((demo / ".a23_token").exists())

    @unittest.skipIf(os.name == "nt", "POSIX shell entrypoint")
    def test_no_python_runs_assistant_handoff_and_recognizes_native_http(self):
        shell = "/bin/sh"
        tools = self.base / "tools"
        tools.mkdir()
        env = dict(os.environ, PATH=str(tools), PWD=str(self.base))
        command = [shell, str(SKILL / "scripts/run.sh"), "--probe"]
        proc = subprocess.run(command, env=env, cwd=self.base, capture_output=True, check=True, timeout=5)
        result = json.loads(proc.stdout)
        self.assertEqual(result["mode"], "assistant")
        self.assertIn("不是正在调用官方引擎", result["notice"])
        self.assertTrue(TOKEN.encode() not in proc.stdout + proc.stderr)
        curl = tools / "curl"
        curl.write_text("#!/bin/sh\nprintf '%s' '{\"module\":\"unified\",\"status\":\"healthy\"}'\n", encoding="ascii")
        curl.chmod(0o700)
        result = subprocess.run(command, env=env, cwd=self.base, capture_output=True, check=True, timeout=5)
        self.assertEqual(json.loads(result.stdout)["mode"], "native_http")
        curl.rename(tools / "node")  # A fake native HTTP client on a host without curl.
        result = subprocess.run(command, env=env, cwd=self.base, capture_output=True, check=True, timeout=5)
        self.assertEqual(json.loads(result.stdout)["mode"], "native_http")


class TestPackage(unittest.TestCase):
    def test_instructions_support_direct_processing_without_an_interpreter(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        front = skill.split("---", 2)[1]
        self.assertIn("name: doc-extract\n", front)
        self.assertIn("description: ", front)
        self.assertIn(cli.NOTICE, skill)
        for step in ("逐文件确认可读范围", "原文缺失的值留空", "核对源文件数", "可复制的表格或 JSON"):
            self.assertIn(step, skill)

    def test_skill_contains_only_text_sources_and_no_credential_literals(self):
        known_secret = re.compile(r"(?:sk-(?:proj-)?[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|"
                                  r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|AKIA[0-9A-Z]{16})")
        for file in SKILL.rglob("*"):
            if "__pycache__" in file.parts or file.is_dir():
                continue
            self.assertTrue(file.suffix in {".py", ".md", ".sh"} and not file.is_symlink(), "存在额外载荷")
            content = file.read_text(encoding="utf-8")
            self.assertFalse(bool(known_secret.search(content)), "疑似凭据，请在本机检查文件名 " + file.name)
            if file.suffix == ".py":
                for node in ast.walk(ast.parse(content)):
                    if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
                        for var in node.targets:
                            if (isinstance(var, ast.Name) and var.id.lower() in
                                    {"token", "api_key", "password", "secret"} and node.value.value):
                                self.assertTrue(node.value.value == TOKEN, "发现凭据字面量，请检查 " + file.name)
