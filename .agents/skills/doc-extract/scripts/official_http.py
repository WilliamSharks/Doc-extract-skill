"""The v1.0.0 loopback HTTP contract. No redirects, proxy or model credentials."""

import http.client
import io
import json
from pathlib import Path
import re
import secrets
import time
from urllib.parse import quote, unquote, urlencode
import zipfile


MIME = {".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}


class OfficialError(Exception):
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def multipart(fields, files):
    boundary = "doc-extract-" + secrets.token_hex(16)
    pieces = []
    for name, value in fields.items():
        pieces.append((f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'
                       f'{value}\r\n').encode())
    for name, path in files:
        if re.search(r'["\\\x00-\x1f\x7f]', path.name):
            raise OfficialError("文档名含有接口不支持的字符")
        pieces.extend([(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; '
                        f'filename="{path.name}"\r\nContent-Type: {MIME[path.suffix.lower()]}\r\n\r\n').encode(),
                       path, b"\r\n"])
    pieces.append(f"--{boundary}--\r\n".encode())
    length = sum(part.stat().st_size if isinstance(part, Path) else len(part) for part in pieces)

    def chunks():
        for part in pieces:
            if isinstance(part, Path):
                with part.open("rb") as stream:
                    while data := stream.read(128 * 1024):
                        yield data
            else:
                yield part

    return chunks(), {"Content-Type": f"multipart/form-data; boundary={boundary}",
                      "Content-Length": str(length)}


class Client:
    def __init__(self, port, token=""):
        self.port = port
        self.token = token

    def request(self, path, fields=None, files=(), timeout=60):
        # HTTPConnection goes directly to the numeric loopback address. A 3xx is an error.
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        try:
            method, body, headers = "GET", None, {}
            if fields is not None:
                method = "POST"
                body, headers = multipart(fields, files)
            if self.token:
                headers["Authorization"] = "Bearer " + self.token
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            if not 200 <= response.status < 300:
                # Some installations echo request headers in error details. Never print the body.
                raise OfficialError(f"官方接口返回 HTTP {response.status}", response.status)
            return response.read()
        except (OSError, http.client.HTTPException, UnicodeError, ValueError):
            raise OfficialError("官方接口通信失败") from None
        finally:
            conn.close()

    def json(self, path, **kwargs):
        data = self.request(path, **kwargs)
        try:
            value = json.loads(data)
        except (ValueError, UnicodeError):
            raise OfficialError("官方接口未返回有效 JSON") from None
        if not isinstance(value, dict):
            raise OfficialError("官方接口返回了未知的数据结构")
        return value

    def healthy(self):
        info = self.json("/health", timeout=1)
        return info.get("status") == "healthy" and info.get("module") == "unified"

    def configured(self):
        return self.json("/llm/config/status", timeout=5).get("model_ready") is True


def task_id(item):
    identifier = item.get("task_id") if isinstance(item, dict) else None
    if not isinstance(identifier, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", identifier):
        raise OfficialError("官方接口没有返回有效任务编号")
    return identifier


def wait_result(client, identifier, deadline):
    while (remaining := deadline - time.monotonic()) > 0:
        item = client.json(f"/task/{identifier}/result", timeout=min(remaining, 30))
        status = item.get("status")
        if status in ("uploaded", "processing"):
            time.sleep(min(0.5, remaining))
            continue
        if status not in ("parsed", "completed"):
            raise OfficialError(f"官方任务 {identifier} 解析失败、已取消或返回未知状态")
        if isinstance(item.get("rows"), list) or isinstance(item.get("fields"), dict):
            return {key: item[key] for key in ("mode", "fields", "columns", "rows", "source_file")
                    if key in item}
        raise OfficialError(f"官方任务 {identifier} 缺少结构化结果")
    raise OfficialError(f"等待官方任务 {identifier} 超时")


def template_download_path(url):
    if not isinstance(url, str) or not url.startswith("/download/"):
        raise OfficialError("模板返回了无效下载地址")
    filename = unquote(url[len("/download/"):])
    if (not filename or filename in (".", "..") or re.search(r'[/\\?#\x00-\x1f]', filename)):
        raise OfficialError("模板返回了无效文件名")
    return "/download/" + quote(filename, safe="")


def save_office_file(destination, content):
    required = "xl/workbook.xml" if destination.suffix.lower() == ".xlsx" else "word/document.xml"
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as package:
            if required not in package.namelist():
                raise OfficialError("导出内容与指定的 Office 格式不符")
    except zipfile.BadZipFile:
        raise OfficialError("服务器返回的 Office 文件不完整") from None
    with destination.open("xb") as output:
        try:
            output.write(content)
            output.flush()
        except OSError:
            output.close()
            destination.unlink(missing_ok=True)
            raise


def submit(client, files, requirement, template_part, uploads):
    fields = {"user_requirement": requirement}
    for path in files:
        identifier = task_id(client.json("/upload", fields={}, files=[("file", path)]))
        uploads.append({"file": path.name, "task_id": identifier})
    if len(files) > 1:
        response = client.json("/llm/parse/batch", fields=fields,
                               files=[("files", path) for path in files] + template_part)
        tasks = response.get("tasks")
        if not isinstance(tasks, list) or len(tasks) != len(files):
            raise OfficialError("批量接口返回的任务数与源文件数不符")
        ids = [task_id(task) for task in tasks]
        if len(set(ids)) != len(ids):
            raise OfficialError("批量接口返回了重复任务编号")
        return ids
    identifier = uploads[0]["task_id"]
    fields["task_id"] = identifier
    response = client.json("/llm/parse", fields=fields, files=template_part)
    if task_id(response) != identifier:
        raise OfficialError("单份解析返回的任务编号与上传编号不符")
    return [identifier]


def extract(client, files, requirement, template=None, export=None, fill_template=False, timeout=600):
    template_part = [("template_file", template)] if template else []
    uploads = []
    try:
        ids = submit(client, files, requirement, template_part, uploads)
    except (OfficialError, OSError) as exc:
        return {"status": "error", "uploads": uploads, "error": str(exc) if isinstance(exc, OfficialError)
                else "提交期间无法读取本地文件"}

    deadline = time.monotonic() + timeout
    results = []
    for path, identifier in zip(files, ids):
        record = {"file": path.name, "task_id": identifier}
        try:
            record["data"] = wait_result(client, identifier, deadline)
        except OfficialError as exc:
            record["error"] = str(exc)
        results.append(record)
    if any("error" in record for record in results):
        return {"status": "incomplete", "uploads": uploads, "results": results}

    result = {"status": "ok", "uploads": uploads, "results": results}
    if export:
        batch = len(ids) > 1
        suffix = "/batch" if batch else ""
        query = {"task_ids" if batch else "task_id": ",".join(ids)}
        extension = export.suffix.lower()[1:]
        try:
            content = client.request(f"/export/{extension}{suffix}?" + urlencode(query))
            if fill_template:
                fill = client.json("/autofill" + suffix, fields=query, files=template_part)
                content = client.request(template_download_path(fill.get("download_url")))
            save_office_file(export, content)
        except (OfficialError, OSError) as exc:
            result.update(status="export_error", error=str(exc) if isinstance(exc, OfficialError)
                          else "无法创建导出文件，请检查目标目录和文件名")
        else:
            result["export"] = str(export)
    return result
