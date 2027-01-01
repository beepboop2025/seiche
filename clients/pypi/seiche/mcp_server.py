"""Seiche's tools for an agent on this computer, over standard input and output.

Every line is one JSON-RPC message. It goes to the hosted service as it is and
the answer comes back as it is. When the service cannot be reached the agent
gets an error that says so, never a number.
"""

from __future__ import annotations

import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from .client import Hosted, Unreachable

WORKERS = 8


def _requests(message) -> list:
    """The ids that wait for an answer: one for a request, none for a notice."""
    every = message if isinstance(message, list) else [message]
    return [one["id"] for one in every
            if isinstance(one, dict) and "method" in one and one.get("id") is not None]


def _failure(ident, code: int, text: str) -> dict:
    return {"jsonrpc": "2.0", "id": ident, "error": {"code": code, "message": text}}


def serve(source, sink, hosted: Hosted) -> None:
    lock = threading.Lock()

    def write(message) -> None:
        line = json.dumps(message, ensure_ascii=False, separators=(",", ":"))
        with lock:
            sink.write(line + "\n")
            sink.flush()

    def handle(message) -> None:
        try:
            for answer in hosted.send(message):
                write(answer)
        except Unreachable as error:
            for ident in _requests(message):
                write(_failure(ident, -32000, f"Seiche could not be reached: {error}"))

    with ThreadPoolExecutor(WORKERS) as pool:
        for line in source:
            if not line.strip():
                continue
            try:
                message = json.loads(line)
            except ValueError:
                write(_failure(None, -32700, "this line is not JSON"))
                continue
            if isinstance(message, dict) and message.get("method") == "initialize":
                handle(message)  # the session it opens belongs to every later message
            else:
                pool.submit(handle, message)


def main() -> int:
    for stream in (sys.stdin, sys.stdout):
        stream.reconfigure(encoding="utf-8")
    try:
        hosted = Hosted()
    except Unreachable as error:
        print(f"seiche-mcp: {error}", file=sys.stderr)
        return 1
    print(f"seiche-mcp: passing messages to {hosted.url}", file=sys.stderr)
    try:
        serve(sys.stdin, sys.stdout, hosted)
    except (KeyboardInterrupt, BrokenPipeError):
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
