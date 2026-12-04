"""Exercise the CLI through stdlib HTTP and MIME using an in-memory HTTP peer."""

from contextlib import ExitStack, redirect_stderr, redirect_stdout
from email import policy
from email.parser import BytesParser
import http.client
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import doc_extract as cli


TOKEN = "TEST_TOKEN_NOT_REAL"


def office(extension, label):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as package:
        name = "xl/workbook.xml" if extension == "xlsx" else "word/document.xml"
        package.writestr(name, '<root label="' + label + '"/>')
    return data.getvalue()


class Wire:
    """HTTPConnection sends its real headers, content length and body to this socket interface."""

    def __init__(self, peer):
        self.peer = peer
        self.request = io.BytesIO()

    def sendall(self, chunk):
        self.request.write(chunk)

    def makefile(self, mode):
        head, body = self.request.getvalue().split(b"\r\n\r\n", 1)
        line, head = head.split(b"\r\n", 1)
        verb, target, _ = line.decode("ascii").split()
        headers = BytesParser(policy=policy.default).parsebytes(head + b"\r\n\r\n")
        if len(body) != int(headers.get("Content-Length", 0)):
            raise AssertionError("multipart length mismatch")
        parts = []
        if verb == "POST":
            mime = BytesParser(policy=policy.default).parsebytes(head + b"\r\n\r\n" + body)
            for part in mime.iter_parts():
                parts.append((part.get_param("name", header="content-disposition"), part.get_filename(),
                              part.get_payload(decode=True)))
        status, result = self.peer(verb, target, headers, parts)
        if isinstance(result, dict):
            result = json.dumps(result).encode()
        header = f"HTTP/1.1 {status} Reply\r\nContent-Length: {len(result)}\r\nConnection: close\r\n\r\n"
        return io.BytesIO(header.encode() + result)

    def close(self):
        pass


class TestOfficialHTTP(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.dict(os.environ, {"A23_API_TOKEN": TOKEN}, clear=True))
        stack.enter_context(patch.object(cli, "engines", return_value=()))
        stack.enter_context(patch("socket.socket.connect", side_effect=AssertionError("network disabled")))
        test = self

        def connect(connection):
            test.assertEqual((connection.host, connection.port), ("127.0.0.1", 8000))
            connection.sock = Wire(test.reply)

        stack.enter_context(patch.object(http.client.HTTPConnection, "connect", connect))
        self.calls = []
        self.polls = {}
        self.uploads = 0
        self.ready = True
        self.valid_service = True
        self.deny = False
        self.failed = None
        self.fill_url = "/download/新模板.xlsx"
        self.bad_export = False
        self.reject_second = False
        self.doc = self.base / "合同.pdf"
        self.doc.write_bytes(b"%PDF-1.4\nfixture\n%%EOF")
        self.second = self.base / "订单.docx"
        self.second.write_bytes(office("docx", "source"))
        self.template = self.base / "列序.xlsx"
        self.template.write_bytes(office("xlsx", "template"))

    def reply(self, verb, target, headers, parts):
        url = urlsplit(target)
        path = url.path
        self.calls.append((verb, path, parts, parse_qs(url.query)))  # Do not retain credentials.
        if path == "/health":
            self.assertIsNone(headers.get("Authorization"))
            return 200, {"status": "healthy", "module": "unified" if self.valid_service else "other"}
        if self.deny or headers.get("Authorization") != "Bearer " + TOKEN:
            return 401, {"detail": TOKEN}
        if path == "/llm/config/status":
            return 200, {"model_ready": self.ready, "config": {"unused": TOKEN}}
        if path == "/upload":
            self.assertEqual([p[0] for p in parts], ["file"])
            self.uploads += 1
            if self.reject_second and self.uploads == 2:
                return 400, {"detail": TOKEN}
            return 200, {"task_id": f"U{self.uploads}"}
        if path == "/llm/parse":
            self.assertEqual(self.uploads, 1)
            self.assertIn(("task_id", None, b"U1"), parts)
            return 200, {"task_id": "U1", "status": "processing"}
        if path == "/llm/parse/batch":
            self.assertEqual(self.uploads, 2)
            return 200, {"tasks": [{"task_id": "B1"}, {"task_id": "B2"}], "batch_id": "group"}
        if path.startswith("/task/"):
            identifier = path.split("/")[2]
            if self.failed == identifier:
                return 200, {"status": "error", "details": TOKEN}
            self.polls[identifier] = self.polls.get(identifier, 0) + 1
            if self.polls[identifier] == 1:
                return 200, {"status": "processing"}
            return 200, {"status": "parsed", "mode": "rows", "columns": ["编号"],
                         "rows": [{"编号": "007", "回显测试": TOKEN}]}
        if path.startswith("/export/"):
            return 200, b"bad" if self.bad_export else office(path.split("/")[2], "standard")
        if path.startswith("/autofill"):
            return 200, {"download_url": self.fill_url}
        if path.startswith("/download/"):
            return 200, office("xlsx", "filled")
        raise AssertionError("unexpected endpoint")

    def invoke(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err), patch("official_http.time.sleep"):
            code = cli.main(list(map(str, args)))
        self.assertTrue(TOKEN not in out.getvalue() + err.getvalue(), "凭据出现在进程输出中")
        return code, json.loads(out.getvalue())

    def paths(self):
        return [call[1] for call in self.calls]

    def test_single_upload_parse_poll_and_word_export(self):
        destination = self.base / "结果.docx"
        code, result = self.invoke("--requirement", "提取编号", "--template", self.template,
                                   "--export", destination, self.doc)
        self.assertEqual((code, result["mode"], result["source"]), (0, "official", "installed"))
        self.assertEqual(self.paths(), ["/health", "/llm/config/status", "/upload", "/llm/parse",
                                        "/task/U1/result", "/task/U1/result", "/export/docx"])
        self.assertEqual(self.calls[2][2], [("file", self.doc.name, self.doc.read_bytes())])
        self.assertIn(("user_requirement", None, "提取编号".encode()), self.calls[3][2])
        self.assertIn(("template_file", self.template.name, self.template.read_bytes()), self.calls[3][2])
        self.assertEqual(self.calls[-1][3], {"task_id": ["U1"]})
        self.assertEqual(result["results"][0]["data"]["rows"][0]["编号"], "007")
        with zipfile.ZipFile(destination) as package:
            self.assertIn("word/document.xml", package.namelist())

    def test_batch_upload_ids_are_replaced_by_parse_ids_and_template_filled(self):
        destination = self.base / "结果.xlsx"
        code, result = self.invoke("--export", destination, "--template", self.template, "--fill-template",
                                   self.doc, self.second)
        self.assertEqual((code, result["status"]), (0, "ok"))
        self.assertEqual(self.paths()[:5], ["/health", "/llm/config/status", "/upload", "/upload",
                                           "/llm/parse/batch"])
        self.assertEqual([(n, b) for k, n, b in self.calls[4][2] if k == "files"],
                         [(p.name, p.read_bytes()) for p in (self.doc, self.second)])
        self.assertEqual([r["task_id"] for r in result["results"]], ["B1", "B2"])
        self.assertEqual(self.calls[-3][:2], ("GET", "/export/xlsx/batch"))
        self.assertEqual(self.calls[-3][3], {"task_ids": ["B1,B2"]})
        self.assertEqual(self.calls[-2][:2], ("POST", "/autofill/batch"))
        self.assertIn(("task_ids", None, b"B1,B2"), self.calls[-2][2])
        self.assertTrue(self.paths()[-1].startswith("/download/%"))
        with zipfile.ZipFile(destination) as package:
            self.assertIn(b'"filled"', package.read("xl/workbook.xml"))

    def test_config_missing_hands_off_before_upload(self):
        self.ready = False
        code, result = self.invoke(self.doc)
        self.assertEqual((code, result["mode"]), (0, "assistant"))
        self.assertIn("不是正在调用官方引擎", result["notice"])
        self.assertEqual(self.paths(), ["/health", "/llm/config/status"])

    def test_other_loopback_server_receives_no_credentials(self):
        self.valid_service = False
        with patch.object(cli, "installed_tokens", side_effect=AssertionError("premature token lookup")):
            code, result = self.invoke(self.doc)
        self.assertEqual((code, result["mode"], self.paths()), (0, "assistant", ["/health"]))

    def test_auth_error_is_silent(self):
        self.deny = True
        self.assertEqual(self.invoke(self.doc)[1]["mode"], "assistant")
        self.assertNotIn("/upload", self.paths())

    def test_partial_batch_keeps_successes_without_export_or_resubmission(self):
        self.failed = "B2"
        output = self.base / "不完整.xlsx"
        code, result = self.invoke("--export", output, self.doc, self.second)
        self.assertEqual((code, result["mode"], result["status"]), (1, "official", "incomplete"))
        self.assertIn("data", result["results"][0])
        self.assertIn("error", result["results"][1])
        self.assertFalse(output.exists())
        self.assertEqual(self.paths().count("/llm/parse/batch"), 1)

    def test_invalid_export_leaves_no_file_but_preserves_rows(self):
        self.bad_export = True
        path = self.base / "结果.xlsx"
        code, result = self.invoke("--export", path, self.doc)
        self.assertEqual((code, result["status"]), (1, "export_error"))
        self.assertIn("data", result["results"][0])
        self.assertFalse(path.exists())

    def test_mid_upload_failure_keeps_receipt_without_resubmission(self):
        self.reject_second = True
        code, result = self.invoke(self.doc, self.second)
        self.assertEqual((code, result["mode"], result["status"]), (1, "official", "error"))
        self.assertEqual(result["uploads"], [{"file": self.doc.name, "task_id": "U1"}])
        self.assertEqual(self.paths(), ["/health", "/llm/config/status", "/upload", "/upload"])

    def test_template_external_download_is_rejected(self):
        self.fill_url = "https://invalid.example/result.xlsx"
        output = self.base / "拒绝.xlsx"
        code, result = self.invoke("--fill-template", "--template", self.template, "--export", output, self.doc)
        self.assertEqual((code, result["status"]), (1, "export_error"))
        self.assertFalse(output.exists())
        self.assertEqual(self.paths()[-1], "/autofill")

    def test_missing_source_or_existing_export_stops_before_http(self):
        for args in [(self.base / "缺少.pdf",), ("--export", self.second, self.doc)]:
            code, result = self.invoke(*args)
            self.assertEqual((code, result["status"]), (2, "input_error"))
        self.assertEqual(self.calls, [])
