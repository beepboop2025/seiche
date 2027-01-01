"""One POST per message to the hosted Model Context Protocol endpoint."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

from . import __version__

HOSTED = "https://api.seiche.info/mcp"
MAX_ANSWER_BYTES = 32 * 1024 * 1024
TIMEOUT_S = 120


class Unreachable(RuntimeError):
    """The hosted service gave no usable answer; the message says why."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def endpoint() -> str:
    """The hosted service, or a test server named in SEICHE_MCP_URL."""
    value = os.environ.get("SEICHE_MCP_URL", "").strip() or HOSTED
    parts = urllib.parse.urlsplit(value)
    local = parts.hostname in {"127.0.0.1", "localhost", "::1"}
    if parts.scheme != "https" and not (parts.scheme == "http" and local):
        raise Unreachable("SEICHE_MCP_URL must be an https address")
    return value


def _messages(body: bytes, content_type: str) -> list:
    """The JSON messages of an answer: plain JSON or a stream of events."""
    if content_type.split(";")[0].strip().lower() != "text/event-stream":
        return [json.loads(body)]
    found, data = [], []
    for line in body.decode("utf-8").splitlines() + [""]:
        if line.startswith("data:"):
            data.append(line[5:].removeprefix(" "))
        elif not line and data:
            found.append(json.loads("\n".join(data)))
            data = []
    return found


class Hosted:
    """A connection: keeps the session and protocol version the server names."""

    def __init__(self, url: str | None = None, timeout: float = TIMEOUT_S):
        self.url = url or endpoint()
        self.timeout = timeout
        self.session = ""
        self.protocol = ""
        self._opener = urllib.request.build_opener(_NoRedirect)

    def send(self, message) -> list:
        """Send one JSON-RPC message; return the messages that came back."""
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": f"seiche-python/{__version__}",
        }
        if self.session:
            headers["Mcp-Session-Id"] = self.session
        if self.protocol:
            headers["MCP-Protocol-Version"] = self.protocol
        request = urllib.request.Request(
            self.url, data=json.dumps(message, ensure_ascii=False).encode(), headers=headers
        )
        try:
            with self._opener.open(request, timeout=self.timeout) as answer:
                status, sent, body = answer.status, answer.headers, answer.read(MAX_ANSWER_BYTES + 1)
        except urllib.error.HTTPError as error:
            status, sent, body = error.code, error.headers, error.read(MAX_ANSWER_BYTES + 1)
        except (OSError, ValueError) as error:
            reason = getattr(error, "reason", None) or error
            raise Unreachable(f"no answer from {self.url}: {reason}") from error
        if len(body) > MAX_ANSWER_BYTES:
            raise Unreachable("the answer is larger than this client accepts")
        try:
            found = _messages(body, sent.get("Content-Type", "")) if body.strip() else []
        except ValueError as error:
            raise Unreachable(f"{self.url} answered with status {status} and no JSON") from error
        if status >= 300 and not all(isinstance(one, dict) and "jsonrpc" in one for one in found or [None]):
            raise Unreachable(f"{self.url} answered with status {status}")
        if isinstance(message, dict) and message.get("method") == "initialize":
            self.session = sent.get("Mcp-Session-Id", "") or self.session
            for one in found:
                if isinstance(one, dict) and isinstance(one.get("result"), dict):
                    self.protocol = str(one["result"].get("protocolVersion", ""))
        return found

    def ask(self, method: str, params: dict | None = None):
        """One request from the command line: its result, or the server's error."""
        found = self.send({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}})
        for one in found:
            if isinstance(one, dict) and one.get("id") == 1:
                if "result" in one:
                    return one["result"]
                raise Unreachable(str((one.get("error") or {}).get("message", "unknown error")))
        raise Unreachable("the answer holds no result")
