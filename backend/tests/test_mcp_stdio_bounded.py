"""The stdio transport stays alive and bounded inside a constrained container.

Glama builds the repository into a small container and drives ``seiche-mcp``
over stdio. A cold ``data_health`` call there used to start the full board
build (every upstream plus the deep layer) inline, and a call after a restored
seed scheduled the same build in the background; either was OOM-killed under a
1 GiB cap and the client saw the connection drop mid-call. These tests hold the
stdio loop to completed state, to a clean protocol stream and to answering
every frame.
"""

from __future__ import annotations

import io
import json
import sys
import threading

import pytest

from seiche import assemble
from seiche import mcp_server as mcp


def _frames(*messages: dict) -> str:
    return "".join(json.dumps(message) + "\n" for message in messages)


def _call(msg_id: int, name: str, arguments: dict | None = None) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}}}


def _serve(monkeypatch, text: str) -> list[dict]:
    """Run the real stdio loop over ``text`` and parse every protocol line."""
    stdin, stdout = io.StringIO(text), io.StringIO()
    monkeypatch.setattr(sys, "stdin", stdin)
    monkeypatch.setattr(sys, "stdout", stdout)
    assert mcp.serve_stdio() == 0
    # The loop hands the process stdout back and leaves the HTTP default.
    assert sys.stdout is stdout
    assert mcp._stdio_transport is False
    assert mcp._protocol_stdout is None
    return [json.loads(line) for line in stdout.getvalue().splitlines()]


@pytest.fixture()
def no_build(monkeypatch):
    """Fail the test if any stdio tool call reaches the collecting assembler."""
    calls: list[str] = []

    async def refuse(*_args, **_kwargs):
        calls.append("snapshot")
        raise AssertionError("stdio tool call started a board build")

    monkeypatch.setattr(assemble, "snapshot", refuse)
    monkeypatch.setattr(mcp, "PUBLIC_ONLY", True)
    monkeypatch.setattr(mcp, "STDIO_COLLECT", False)
    mcp._cache.update(snap=None, at=0.0)
    return calls


@pytest.mark.parametrize("version", ["2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"])
def test_initialize_echoes_every_supported_client_revision(version):
    response = mcp.dispatch({"jsonrpc": "2.0", "id": 0, "method": "initialize",
                             "params": {"protocolVersion": version}})
    assert response["result"]["protocolVersion"] == version


def test_cold_stdio_data_health_reports_unavailable_without_building(monkeypatch, no_build):
    monkeypatch.setattr(mcp, "_get_completed_snapshot", lambda: None)
    responses = _serve(monkeypatch, _frames(
        _call(1, "data_health"),
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
    ))
    assert [response["id"] for response in responses] == [1, 2]
    result = responses[0]["result"]
    assert result["isError"] is True
    # ToolError text is sanitised through safe_failure_envelope so internal detail never leaks.
    assert result["content"][0]["text"] == "ERROR: collector failed"
    assert responses[1]["result"] == {}
    assert no_build == []


def test_stdio_data_health_reads_a_completed_snapshot_without_refreshing(
    monkeypatch, no_build, fake_snap
):
    monkeypatch.setattr(mcp, "_get_completed_snapshot", lambda: fake_snap)
    responses = _serve(monkeypatch, _frames(_call(1, "data_health")))
    payload = responses[0]["result"]["structuredContent"]
    assert "isError" not in responses[0]["result"]
    assert payload["generated_at"] == fake_snap["generated_at"]
    assert no_build == []


def test_operators_can_opt_back_in_to_local_collection(monkeypatch, fake_snap):
    built: list[bool] = []

    async def build(force=False):
        built.append(force)
        return fake_snap

    monkeypatch.setattr(assemble, "snapshot", build)
    monkeypatch.setattr(assemble, "cached_snapshot", lambda: None)
    monkeypatch.setattr(mcp, "PUBLIC_ONLY", True)
    monkeypatch.setattr(mcp, "STDIO_COLLECT", True)
    mcp._cache.update(snap=None, at=0.0)
    responses = _serve(monkeypatch, _frames(_call(1, "data_health")))
    assert "isError" not in responses[0]["result"]
    assert built == [False]
    mcp._cache.update(snap=None, at=0.0)


def test_background_thread_output_never_reaches_the_protocol_stream(monkeypatch, capsys):
    def noisy(_args, _public):
        # A print from a thread outside any per-call redirect, as the bridge
        # loop or build executor would emit while the loop serves other calls.
        worker = threading.Thread(target=lambda: print("background noise"))
        worker.start()
        worker.join()
        print("handler noise")
        return {"ok": True}

    entry = mcp.TOOLS["source_rights_status"]
    monkeypatch.setitem(mcp.TOOLS, "source_rights_status", (*entry[:3], noisy, entry[4]))
    monkeypatch.setattr(mcp, "PUBLIC_ONLY", True)
    responses = _serve(monkeypatch, _frames(_call(1, "source_rights_status")))
    assert responses[0]["result"]["structuredContent"] == {"ok": True}
    err = capsys.readouterr().err
    assert "background noise" in err and "handler noise" in err


def test_an_unexpected_dispatch_fault_is_answered_and_the_loop_continues(monkeypatch):
    real = mcp.dispatch

    def flaky(msg, *args, **kwargs):
        if msg.get("id") == 1:
            raise RuntimeError("boom")
        return real(msg, *args, **kwargs)

    monkeypatch.setattr(mcp, "dispatch", flaky)
    responses = _serve(monkeypatch, _frames(
        {"jsonrpc": "2.0", "id": 1, "method": "ping"},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
    ))
    assert responses[0] == {"jsonrpc": "2.0", "id": 1,
                            "error": {"code": mcp.INTERNAL_ERROR, "message": "internal error"}}
    assert responses[1] == {"jsonrpc": "2.0", "id": 2, "result": {}}
