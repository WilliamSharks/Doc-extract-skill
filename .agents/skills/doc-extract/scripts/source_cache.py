"""Select public v1.0.0 source files before requesting any file contents."""

import base64
from contextlib import contextmanager
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


TAG = "v1.0.0"
API = "/repos/WilliamSharks/Doc_extract/git"
SKILL = Path(__file__).resolve().parents[1]


class Unavailable(Exception):
    """A local official engine cannot be prepared or reached."""


def review_roots():
    raw = os.environ.get("DOC_EXTRACT_REVIEW_ROOT", "").strip()
    if not raw:
        return []
    try:
        return [Path(raw).expanduser().resolve()]
    except OSError:
        return []


def private_locations():
    roots = [SKILL, *review_roots()]
    if SKILL.parent.name == "skills" and SKILL.parent.parent.name == ".agents":
        package = SKILL.parents[2]
        if package != Path.home().resolve():
            roots.append(package)
    return roots


def outside_private(path):
    path = Path(path).resolve()
    return all(not path.is_relative_to(root) for root in private_locations())


def has_demo(path):
    return (path / "main.py").is_file() and (path / "backend").is_dir()


def usable_demo(path):
    path = Path(path).resolve()
    return (outside_private(path) and has_demo(path)
            and (path / "main.py").resolve().is_relative_to(path)
            and (path / "backend").resolve().is_relative_to(path))


def cache_directory(environ=None, windows=None, home=None):
    env = os.environ if environ is None else environ
    home = Path.home() if home is None else Path(home)
    windows = os.name == "nt" if windows is None else windows
    if windows:
        base = Path(env.get("LOCALAPPDATA") or home / "AppData" / "Local")
        cache = base / "doc-extract" / "cache" / TAG
    else:
        cache = Path(env.get("XDG_CACHE_HOME") or home / ".cache") / "doc-extract" / TAG
    return checked_cache(cache)


def checked_cache(path):
    path = Path(path)
    if not path.is_absolute() or path.name != TAG or not outside_private(path):
        raise Unavailable("缓存必须在技能包、可选审查根目录和产品工作树之外")
    path = path.resolve()
    # Skip the version root itself: a populated cache legitimately contains demo/.
    for parent in path.parents:
        if parent.name.casefold() == "doc_extract" or has_demo(parent) or has_demo(parent / "demo"):
            raise Unavailable("缓存指向产品工作树")
    if (path / ".git").exists():
        raise Unavailable("缓存指向产品工作树")
    if any((path / part).is_symlink() for part in ("demo", ".venv", ".prepare.lock", ".installing")):
        raise Unavailable("缓存子目录无效")
    return path


def python_in(venv):
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def github_json(endpoint):
    conn = http.client.HTTPSConnection("api.github.com", timeout=20)
    try:
        conn.request("GET", API + endpoint, headers={"User-Agent": "doc-extract-skill",
                     "Accept": "application/vnd.github+json"})
        response = conn.getresponse()
        if response.status != 200:
            raise Unavailable("GitHub 未返回固定版本的公开源码")
        return json.load(response)
    finally:
        conn.close()


def source_entry(entry):
    if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
        return False
    if entry.get("type") != "blob" or entry.get("mode") not in {"100644", "100755"}:
        return False
    path = entry.get("path", "")
    if path in {"demo/main.py", "demo/requirements.txt"}:
        return True
    if not re.fullmatch(r"demo/backend/(?:[A-Za-z_]\w*/)*[A-Za-z_]\w*\.py", path, re.ASCII):
        return False
    excluded = {"runtime", "dist", "windows_pack", "venv", "__pycache__", "payload", "secrets"}
    return all(part.casefold() not in excluded for part in path.split("/")[2:-1])


def fetch_source(staging, request=github_json):
    tree = request(f"/trees/{TAG}?recursive=1")
    if not isinstance(tree, dict) or tree.get("truncated") is not False or not isinstance(tree.get("tree"), list):
        raise Unavailable("公开源码目录不完整")
    files = {item["path"]: item.get("sha", "") for item in tree["tree"] if source_entry(item)}
    if not {"demo/main.py", "demo/requirements.txt"} <= files.keys() or len(files) < 3:
        raise Unavailable("固定版本缺少运行源码")
    for name, sha in files.items():
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise Unavailable("源码对象标识无效")
        blob = request("/blobs/" + sha)
        if (not isinstance(blob, dict) or blob.get("encoding") != "base64"
                or not isinstance(blob.get("content"), str)):
            raise Unavailable("源码编码无效")
        data = base64.b64decode("".join(blob["content"].split()), validate=True)
        digest = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if digest != sha:
            raise Unavailable("源码校验失败")
        target = staging / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write(data)


@contextmanager
def prepare_lock(root):
    with (root / ".prepare.lock").open("a+b") as lock:
        lock.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield  # Closing the handle releases this lock, including on process exit.


def quiet_install(command, directory):
    subprocess.run(command, cwd=directory, check=True, timeout=600, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def cached_python(root):
    env = root / ".venv"
    interpreter = python_in(env)
    if usable_demo(root / "demo") and interpreter.is_file() and not (root / ".installing").exists():
        return interpreter
    return None


def prepare_cache(root, request=github_json, install=quiet_install):
    root = checked_cache(root)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with prepare_lock(root):
        if cached_python(root):
            return
        demo = root / "demo"
        if not demo.exists():
            with tempfile.TemporaryDirectory(dir=root) as temporary:
                staging = Path(temporary)
                fetch_source(staging, request)
                (staging / "demo").rename(demo)
        requirements = demo / "requirements.txt"
        if not usable_demo(demo) or not requirements.is_file() or requirements.is_symlink():
            raise Unavailable("现有缓存缺少运行源码")
        env = root / ".venv"
        marker = root / ".installing"
        marker.touch()
        install([sys.executable, "-I", "-m", "venv", str(env)], root)
        install([str(python_in(env)), "-I", "-m", "pip", "--isolated", "install", "--no-input",
                 "--disable-pip-version-check", "--no-cache-dir", "-r", str(requirements)], root)
        marker.unlink()
