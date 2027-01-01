"""The public client against a server on this computer: it passes messages on, unchanged."""

import contextlib
import http.server
import io
import json
import os
import pathlib
import subprocess
import sys
import threading
import time
import unittest
from unittest.mock import patch

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import seiche  # noqa: E402
from seiche import cli, client  # noqa: E402

FACT = {"content": [{"type": "text", "text": "SOFR 3.66 % on 29 Dec 2026, Seiche ± «source»"}], "isError": False}


class Fake(http.server.BaseHTTPRequestHandler):
    seen, mode = [], "plain"

    def log_message(self, *args):
        pass

    def do_GET(self):
        """Where a redirect points: an answer from here must never reach the agent."""
        body = json.dumps({"jsonrpc": "2.0", "id": 9, "result": FACT}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        message = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).seen.append((message, dict(self.headers)))
        status, sent, body = 200, {"Content-Type": "application/json"}, b""
        method = message.get("method") if isinstance(message, dict) else None
        if self.mode == "down":
            status, body = 502, b"<html>bad gateway</html>"
        elif self.mode == "moved":
            status, sent = 302, {"Location": "/elsewhere"}
        elif self.mode == "refused":
            status, body = 429, json.dumps({"jsonrpc": "2.0", "id": message["id"], "error": {
                "code": -32029, "message": "allowance used up"}}).encode()
        elif isinstance(message, list):
            body = json.dumps([{"jsonrpc": "2.0", "id": one["id"], "result": {}} for one in message]).encode()
        elif "id" not in message:
            status = 202
        else:
            if method == "slow":
                time.sleep(0.6)
            result = {"initialize": {"protocolVersion": "2025-06-18", "serverInfo": {"name": "seiche"}},
                      "tools/list": {"tools": [{"name": "data_health", "title": "Source clocks"}]},
                      "tools/call": FACT}.get(method, {})
            if method == "initialize":
                sent["Mcp-Session-Id"] = "session-1"
            body = json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": result}, ensure_ascii=False).encode()
            if self.mode == "events":
                sent["Content-Type"] = "text/event-stream; charset=utf-8"
                body = b": hello\n\nevent: message\ndata: " + body + b"\n\n"
        self.send_response(status)
        for name, value in sent.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class ClientTests(unittest.TestCase):
    def setUp(self):
        Fake.seen, Fake.mode = [], "plain"
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/mcp"
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def speak(self, *lines, url=None):
        """Start the program as an agent does and hand it these lines."""
        done = subprocess.run([sys.executable, "-m", "seiche.mcp_server"], cwd=HERE, timeout=30,
                              input="\n".join(one if isinstance(one, str) else json.dumps(one) for one in lines) + "\n",
                              capture_output=True, text=True, encoding="utf-8",
                              env={**os.environ, "SEICHE_MCP_URL": url or self.url, "PYTHONDONTWRITEBYTECODE": "1"})
        self.assertEqual(done.returncode, 0, done.stderr)
        return [json.loads(line) for line in done.stdout.splitlines()]

    def test_a_whole_conversation_passes_unchanged(self):
        for mode in ("plain", "events"):
            with self.subTest(mode=mode):
                Fake.seen, Fake.mode = [], mode
                answers = self.speak(
                    {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                    {"jsonrpc": "2.0", "method": "notifications/initialized"},
                    {"jsonrpc": "2.0", "id": "a", "method": "tools/call", "params": {"name": "data_health", "arguments": {}}})
                self.assertEqual([one["id"] for one in answers], [0, "a"])
                self.assertEqual(answers[1]["result"], FACT)
                first, *later = [headers for _, headers in Fake.seen]
                self.assertNotIn("Mcp-Session-Id", first)
                for headers in later:
                    self.assertEqual(headers["Mcp-Session-Id"], "session-1")
                    self.assertEqual(headers["Mcp-Protocol-Version"], "2025-06-18")
                    self.assertEqual(headers["User-Agent"], f"seiche-python/{seiche.__version__}")

    def test_a_slow_answer_does_not_hold_back_a_quick_one(self):
        answers = self.speak({"jsonrpc": "2.0", "id": 1, "method": "slow"}, {"jsonrpc": "2.0", "id": 2, "method": "ping"})
        self.assertEqual([one["id"] for one in answers], [2, 1])

    def test_a_batch_and_a_line_that_is_no_json(self):
        answers = self.speak("{broken", "", [{"jsonrpc": "2.0", "id": 5, "method": "ping"}, {"jsonrpc": "2.0", "id": 6, "method": "ping"}])
        self.assertEqual(answers[0]["error"]["code"], -32700)
        self.assertEqual([one["id"] for one in answers[1]], [5, 6])

    def test_every_failure_becomes_an_error_and_never_an_answer(self):
        ask = {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "data_health"}}
        for mode, url in (("down", None), ("moved", None), ("plain", "http://127.0.0.1:9/mcp")):
            with self.subTest(mode=mode, url=url):
                Fake.mode = mode
                answers = self.speak(ask, {"jsonrpc": "2.0", "method": "notifications/cancelled"}, url=url)
                self.assertEqual(len(answers), 1)
                self.assertEqual((answers[0]["id"], answers[0]["error"]["code"]), (9, -32000))
                self.assertNotIn("result", answers[0])
        Fake.mode = "refused"
        self.assertEqual(self.speak(ask)[0]["error"]["message"], "allowance used up")

    def test_only_https_or_this_computer(self):
        for value, good in (("http://example.org/mcp", False), ("file:///etc/passwd", False),
                            ("https://example.org/mcp", True), ("http://localhost:1/mcp", True), ("", True)):
            with self.subTest(value=value), patch.dict(os.environ, {"SEICHE_MCP_URL": value}):
                if good:
                    self.assertEqual(client.endpoint(), value or "https://api.seiche.info/mcp")
                else:
                    with self.assertRaises(client.Unreachable):
                        client.endpoint()

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, {"SEICHE_MCP_URL": self.url}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = cli.main(list(argv))
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def test_the_command_line(self):
        self.assertIn("data_health", self.run_cli("tools")[1])
        self.assertEqual(self.run_cli("call", "data_health")[:2], (0, FACT["content"][0]["text"] + "\n"))
        self.assertEqual(self.run_cli("research", "--topic", "funding")[0], 0)
        self.assertEqual(Fake.seen[-1][0]["params"], {
            "name": "research_network", "arguments": {"topic": "funding", "offset": 0, "limit": 12}})
        self.assertEqual(self.run_cli("call", "data_health", "[1]")[0], 2)
        Fake.mode = "down"
        code, out, err = self.run_cli("call", "data_health")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("status 502", err)
        self.assertEqual(self.run_cli("--version")[1].strip(), f"seiche {seiche.__version__}")

    def test_an_old_command_explains_itself(self):
        for name in cli.RETIRED:
            code, out, err = self.run_cli(name, "--whatever", "x")
            self.assertEqual((code, out), (2, ""))
            self.assertIn("https://seiche.info, free for everyone", err)
            self.assertIn("seiche tools", err)
            self.assertNotIn("==", err)
        self.assertEqual(Fake.seen, [])

    def test_the_package_is_small_and_names_its_registry_entry(self):
        files = sorted(p.name for p in (HERE / "seiche").rglob("*") if p.is_file() and "__pycache__" not in p.parts)
        self.assertEqual(files, ["__init__.py", "__main__.py", "cli.py", "client.py", "mcp_server.py"])
        project = (HERE / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{seiche.__version__}"', project)
        self.assertIn("dependencies = []", project)
        self.assertIn("mcp-name: io.github.beepboop2025/seiche", (HERE / "README.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
