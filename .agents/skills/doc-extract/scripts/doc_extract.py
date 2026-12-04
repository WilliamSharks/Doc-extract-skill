"""Select a usable official engine or hand the document to the Codex skill."""

import argparse
from contextlib import contextmanager, ExitStack
import http.client
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import tempfile
import time

from official_http import Client, MIME, OfficialError, extract
from source_cache import (Unavailable, cache_directory, cached_python, outside_private,
                          prepare_cache, python_in, usable_demo)


NOTICE = "本次由助手使用已有模型直接处理文档，不是正在调用官方引擎。"
SCRIPTS = Path(__file__).resolve().parent


def options(argv=None):
    parser = argparse.ArgumentParser(description="选择文档智能提取引擎，按官方流水线提取文档")
    parser.add_argument("files", nargs="*", type=Path, help="源文件 .xlsx / .docx / .pdf")
    parser.add_argument("--demo", type=Path, help="用户已有的产品 checkout 或 demo 目录")
    parser.add_argument("--program-dir", type=Path, help="已运行程序的安装目录")
    parser.add_argument("--fetch", action="store_true", help="允许首次下载固定版本源码和依赖")
    parser.add_argument("--probe", action="store_true", help="仅检查路由和模型就绪状态")
    parser.add_argument("--requirement", default="请按原文逐项提取核心字段及明细，缺失值留空。")
    parser.add_argument("--template", type=Path, help="字段或版式模板")
    parser.add_argument("--export", type=Path, help="新建的 .xlsx 或 .docx 输出文件")
    parser.add_argument("--fill-template", action="store_true", help="按原模板回填并下载")
    parser.add_argument("--timeout", type=int, default=600, help="等待解析完成的秒数")
    return parser.parse_args(argv)


def checkout_candidates(explicit):
    cwd = Path.cwd()
    candidates = [explicit, os.environ.get("DOC_EXTRACT_DEMO"), cwd, cwd / "Doc_extract",
                  cwd.parent / "Doc_extract"]
    seen = set()
    for candidate in filter(None, candidates):
        for demo in (Path(candidate), Path(candidate) / "demo"):
            demo = demo.resolve()
            if demo in seen or not usable_demo(demo):
                continue
            seen.add(demo)
            envs = [root / name for root in (demo, demo.parent) for name in (".venv", "venv")]
            interpreters = [python_in(env) for env in envs] + [Path(sys.executable)]
            for executable in dict.fromkeys(interpreters):
                if executable.is_file() and outside_private(executable):
                    yield demo, executable


def engines(args, reasons):
    for demo, executable in checkout_candidates(args.demo):
        yield "checkout", demo, executable
    try:
        root = cache_directory()
        executable = cached_python(root)
        if executable is None and args.fetch:
            prepare_cache(root)
            executable = cached_python(root)
        if executable:
            yield "cache", root / "demo", executable
    except (Unavailable, OSError, ValueError, KeyError, subprocess.SubprocessError, http.client.HTTPException):
        reasons.append("固定版本缓存不可用")


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


@contextmanager
def local_service(demo, executable):
    demo = demo.resolve()
    if not usable_demo(demo) or not outside_private(executable):
        raise Unavailable("本地产品根不可用于启动")
    for name in (".env", "A23_data.db", "A23_llm_config.local.json", "test_files"):
        if (demo / name).is_symlink():
            raise Unavailable("产品运行文件不能链接到其他目录")
    # The product accepts an environment token. This per-process token never needs a file.
    token = secrets.token_urlsafe(32)
    env = dict(os.environ, A23_API_TOKEN=token, HISTORY_FILE_DIR=str(demo / "test_files"),
               A23_DATABASE_URL="sqlite:///" + (demo / "A23_data.db").as_posix(), WRITE_DEBUG_RAW="0")
    with tempfile.TemporaryDirectory() as tmp:
        port_file = Path(tmp) / "port"
        command = [str(executable), "-I", "-B", str(SCRIPTS / "serve_local.py"), str(port_file)]
        process = subprocess.Popen(command, cwd=demo, env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            deadline = time.monotonic() + 45
            while time.monotonic() < deadline and process.poll() is None:
                if port_file.is_file():
                    port = int(port_file.read_text(encoding="ascii"))
                    if not 0 < port < 65536:
                        raise Unavailable("无效的临时服务端口")
                    try:
                        if Client(port).healthy():
                            break
                    except OfficialError:
                        pass
                time.sleep(0.1)
            else:
                raise Unavailable("本地官方服务未能就绪")
            yield Client(port, token)
        finally:
            stop(process)


def installed_tokens(program_dir, environ=None, windows=None):
    env = os.environ if environ is None else environ
    windows = os.name == "nt" if windows is None else windows
    value = env.get("A23_API_TOKEN", "").strip()
    if value and value.isascii() and value.isprintable():
        yield value
    roots = [program_dir] if program_dir else []
    if windows and env.get("LOCALAPPDATA"):
        roots.append(Path(env["LOCALAPPDATA"]) / "Programs" / "文档智能提取")
    for root in roots:
        root = Path(root).resolve()
        if not outside_private(root):
            continue
        for subdir in ("", "demo", "app", "app/demo"):
            path = root / subdir / ".a23_token"
            if path.is_symlink() or not path.resolve().is_relative_to(root):
                continue
            try:
                value = path.read_text(encoding="utf-8").strip()
            except (OSError, UnicodeError):
                continue
            if value and value.isascii() and value.isprintable():
                yield value


@contextmanager
def select_engine(args, reasons):
    for origin, demo, executable in engines(args, reasons):
        with ExitStack() as lifetime:
            try:
                api = lifetime.enter_context(local_service(demo, executable))
                if not api.configured():
                    reasons.append("官方模块缺少就绪的用户模型配置")
                    continue
            except (OfficialError, Unavailable, OSError, ValueError):
                reasons.append("本地官方服务未就绪")
                continue
            yield origin, api
            return

    try:
        healthy = Client(8000).healthy()
    except OfficialError:
        healthy = False
    if healthy:
        for token in installed_tokens(args.program_dir):
            api = Client(8000, token)
            try:
                ready = api.configured()
            except OfficialError as exc:
                if exc.code in (401, 403):
                    continue
                break
            if ready:
                yield "installed", api
                return
            reasons.append("已启动程序缺少就绪的用户模型配置")
            break
    yield None, None


def validate(args):
    if args.probe:
        return
    if not args.files:
        raise ValueError("请提供可读取的源文档，或使用 --probe 检查引擎")
    if not args.requirement.strip() or args.timeout <= 0:
        raise ValueError("需要有效的提取要求和正数等待时间")
    for path in [*args.files, *([args.template] if args.template else [])]:
        if (not path.is_file() or path.suffix.lower() not in MIME
                or path.resolve().suffix.lower() not in MIME):
            raise ValueError(f"需要可读取的 XLSX、DOCX 或 PDF 文件：{path.name}")
        try:
            with path.open("rb"):
                pass
        except OSError:
            raise ValueError(f"缺少源文件的读取权限：{path.name}") from None
    if args.export:
        path = args.export
        if (path.suffix.lower() not in (".docx", ".xlsx") or path.exists() or path.is_symlink()
                or not path.parent.is_dir() or not outside_private(path)):
            raise ValueError("导出需要技能包和审查目录以外的新 .xlsx 或 .docx 文件路径")
    if args.fill_template and (not args.template or not args.export
                               or args.template.suffix.lower() != args.export.suffix.lower()):
        raise ValueError("回填需要指定模板，且导出扩展名须与模板一致")


def redact(value, token):
    if isinstance(value, dict):
        return {key.replace(token, "[已隐藏]"): redact(item, token) for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item, token) for item in value]
    if isinstance(value, str):
        return value.replace(token, "[已隐藏]")
    return value


def run(args):
    validate(args)
    reasons = []
    with select_engine(args, reasons) as (origin, api):
        if api is None:
            return {"mode": "assistant", "notice": NOTICE,
                    "reason": "；".join(dict.fromkeys(reasons)) or "未发现可用的官方模块",
                    "next": "按 SKILL.md 第四顺位继续处理源文档"}, 0
        result = {"mode": "official", "source": origin, "status": "ready"}
        if not args.probe:
            try:
                result.update(extract(api, args.files, args.requirement, args.template, args.export,
                                      args.fill_template, args.timeout))
            except OfficialError as exc:
                result.update(status="error", error=str(exc))
            except OSError:
                result.update(status="error", error="官方任务的文件读写失败")
        # Redact even if a server incorrectly echoes its bearer inside a document field.
        code = 0 if result["status"] in ("ok", "ready") else 1
        return redact(result, api.token) if api.token else result, code


def main(argv=None):
    try:
        result, code = run(options(argv))
    except (ValueError, OSError) as exc:
        result = {"status": "input_error", "error": str(exc) if isinstance(exc, ValueError)
                  else "无法读取输入或运行目录"}
        code = 2
    print(json.dumps(result, ensure_ascii=False))
    return code


if __name__ == "__main__":
    def terminate(signum, frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, terminate)
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
