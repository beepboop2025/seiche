"""Hosted MCP usage analytics: off by default, the surface unchanged, scrubbed before it leaves.

seiche.mcp_analytics records replied initialize, tools/list and tools/call exchanges on the
hosted /mcp route through posthog.mcp.PostHogMCP. These tests hold four promises: capture
is off unless a project token is configured (and never on in a restore generation); the
advertised surface and every reply are byte for byte the same with capture on and off;
before_send rebuilds each event from an allow-list; and capture can never raise into, or
hold up, the server. The end-to-end tests run the real SDK with send=False: nothing leaves
the machine.
"""

from __future__ import annotations

import copy
import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from seiche import accounts, api, mcp_analytics, mcp_server, standby, usage

# Synthetic and split after the provider prefix, so no scanner reads it as a real token.
TOKEN = "phc_" "SyntheticProjectToken0000000000000000000000"
SENTINEL = "$posthog_cookieless"
ALLOWED_PROPERTIES = {
    "$mcp_interface", "$mcp_source", "$mcp_server_name", "$mcp_server_version", "$mcp_tool_name",
    "$mcp_resource_name", "$mcp_parameters", "$mcp_listed_tool_names", "$mcp_duration_ms",
    "$mcp_is_error", "$mcp_error_type", "$mcp_client_name", "$mcp_client_version",
    "$mcp_protocol_version", "$lib", "$lib_version", "$is_server", "$geoip_disable", "$host",
    "$raw_user_agent", "product", "surface",
}


@pytest.fixture(autouse=True)
def _capture_stopped():
    mcp_analytics.stop(timeout=1.0)
    yield
    mcp_analytics.stop(timeout=1.0)


# ---- off unless configured -----------------------------------------------------------------


def test_capture_is_off_without_a_project_token():
    assert mcp_analytics.start({}) is False
    assert not mcp_analytics.enabled()
    # A no-op that never touches the classifier when off.
    mcp_analytics.observe({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, {"result": {}},
                          time.monotonic(), "x/1", lambda _response: pytest.fail("classified while off"))


@pytest.mark.parametrize("value", [
    "phx_" "SyntheticPersonalKey00000000000000000000",
    "phs_" "SyntheticSecretKey0000000000000000000000",
    "phc_short",
    "not a token",
])
def test_only_a_project_token_can_start_capture(value):
    assert mcp_analytics.start({"POSTHOG_PROJECT_TOKEN": value}) is False
    assert not mcp_analytics.enabled()


def test_an_unreadable_token_file_leaves_capture_off(tmp_path):
    assert mcp_analytics.start({"POSTHOG_PROJECT_TOKEN_FILE": str(tmp_path / "missing")}) is False
    binary = tmp_path / "binary"
    binary.write_bytes(b"\xff\xfe\x00phc_")
    assert mcp_analytics.start({"POSTHOG_PROJECT_TOKEN_FILE": str(binary)}) is False


def test_a_token_file_starts_capture(tmp_path):
    pytest.importorskip("posthog.mcp", reason="posthog>=8 is a declared dependency")
    token_file = tmp_path / "token"
    token_file.write_text(TOKEN + "\n", encoding="utf-8")
    assert mcp_analytics.start({"POSTHOG_PROJECT_TOKEN_FILE": str(token_file)}, send=False) is True
    assert mcp_analytics.enabled()
    mcp_analytics.stop(timeout=1.0)
    assert not mcp_analytics.enabled()


@pytest.mark.parametrize("environ", [
    {"SEICHE_STANDBY_RECEIPT": "/x"},
    {"SEICHE_RAILWAY_STATEFUL_MODE": "shadow"},
    {"SEICHE_RAILWAY_STATEFUL_MODE": " cutover_candidate "},
])
def test_restore_generations_never_start_capture(environ):
    assert mcp_analytics.start({"POSTHOG_PROJECT_TOKEN": TOKEN, **environ}) is False


def test_the_restore_rule_matches_the_standby_switch(monkeypatch):
    monkeypatch.setenv("SEICHE_STANDBY_EXAMPLE", "1")
    assert standby.enabled() and mcp_analytics._restore_generation(os.environ)


def test_the_local_stdio_server_is_never_instrumented():
    source = Path(mcp_server.__file__).read_text(encoding="utf-8")
    assert "mcp_analytics" not in source and "posthog" not in source


# ---- what leaves the server ----------------------------------------------------------------


def test_arguments_keep_declared_names_and_only_identifier_values():
    reduce = mcp_analytics.reduce_arguments
    assert reduce("money_market_context", {
        "section": "summary", "view": "metric", "country": "JP", "markets": "US-USD,EA-EUR",
        "date": "2026-11-27", "compare": "2026-02-30", "curve": "EA_AAA_SPOT", "spread": "10.0.0.1",
        "instrument": "CN.CFETS.SHIBOR_ON", "metric_id": "someone@example.com", "window_days": 1095,
        "an undeclared name chosen by the caller": "free text",
    }) == {
        "compare": "withheld", "country": "JP", "curve": "EA_AAA_SPOT", "date": "2026-11-27",
        "instrument": "CN.CFETS.SHIBOR_ON", "markets": "US-USD,EA-EUR", "metric_id": "withheld",
        "section": "summary", "spread": "withheld", "view": "metric", "window_days": "withheld",
    }
    assert reduce("market_workbench", {
        "provider": "ecb", "base": "USD", "quote": "CNY", "days": 365, "china_series": "cn.wdi.NY.GDP.MKTP.CD",
    }) == {"base": "USD", "china_series": "cn.wdi.NY.GDP.MKTP.CD", "days": "withheld", "provider": "ecb", "quote": "CNY"}
    # Key-, account- and address-shaped codes are withheld even in an identifier argument.
    for value in ("AKIAIOSFODNN7EXAMPLE", "a1b2c3d4e5f6a7b8", "12345678", "192.168.0.1", "sk-" "proj-" + "x" * 40,
                  "two words", "https://example.com/?q=1", ""):
        assert reduce("money_market_context", {"instrument": value}) == {"instrument": "withheld"}, value
    assert reduce("ask_desk", {"question": "is my account someone@example.com safe?"}) == {"question": "withheld"}
    assert reduce("agent_room_append_event", {"room_id": "r", "event": {"a": 1}, "client_signature_hex": "0" * 128}) == {
        "client_signature_hex": "withheld", "event": "withheld", "room_id": "withheld"}
    # An enum keeps its own type: True is not the integer 1, and 360 is a listed choice.
    assert reduce("gold_inventory_carry", {"day_count": 360, "days": 30, "price_usd_per_oz": "2650.5"}) == {
        "day_count": 360, "days": "withheld", "price_usd_per_oz": "withheld"}
    assert reduce("gold_inventory_carry", {"day_count": True}) == {"day_count": "withheld"}
    assert reduce("no_such_tool", {"q": "x"}) == {} and reduce("data_health", ["not", "an", "object"]) == {}
    reduced = reduce("money_market_context", {"section": "summary", "metric_id": "x y"})
    assert reduce("money_market_context", reduced) == reduced, "reduction is idempotent"


def test_client_labels_and_user_agents_are_bounded():
    assert mcp_analytics.product_token("python-httpx/0.28.1") == "python-httpx/0.28.1"
    assert mcp_analytics.product_token("Mozilla/5.0 (compatible; Bot/1.0; +mailto:someone@example.com)") == "Mozilla/5.0"
    for value in (None, "", "1.2.3.4", "@@@", 7, "a1b2c3d4e5f6a7b8c9d0/1"):
        assert mcp_analytics.product_token(value) == "unknown", value
    assert mcp_analytics.label("Claude Desktop") == "Claude Desktop"
    assert mcp_analytics.label("@modelcontextprotocol/inspector") == "@modelcontextprotocol/inspector"
    for value in ("someone@example.com", "x" * 80, "line\nbreak", 12, "build 1234567890"):
        assert mcp_analytics.label(value) is None, value
    assert mcp_analytics.protocol_version("2025-11-25") == "2025-11-25"
    assert mcp_analytics.protocol_version("latest") is None


def _sdk_shaped(event: str, **extra) -> dict:
    return {
        "event": event,
        "distinct_id": "mcp-session-1234",
        "uuid": "0193a8f2-0000-7000-8000-000000000000",
        "timestamp": "2026-11-30T00:00:00+00:00",
        "options": {"process_person_profile": True},
        "properties": {
            "$mcp_interface": "mcp", "$mcp_source": "posthog_mcp_analytics", "$session_id": "s-1",
            "$mcp_tool_name": "money_market_context", "$mcp_resource_name": "money_market_context",
            "$mcp_parameters": {"section": "summary", "metric_id": "someone@example.com"},
            "$mcp_response": {"content": [{"type": "text", "text": "the whole result"}]},
            "$mcp_error_message": "Tool failed for someone@example.com", "$exception_list": [{"value": "x"}],
            "$mcp_intent": "free text", "$mcp_conversation_id": "c-1", "$mcp_client_user_agent": "UA",
            "$mcp_duration_ms": 12.5, "$mcp_is_error": True, "$mcp_error_type": "tool_error",
            "$mcp_server_version": "0.16.18", "$raw_user_agent": "python-httpx/0.28.1 extra words",
            "$ip": "203.0.113.7", "$os": "Linux", "$python_version": "3.12.12", "$lib": "posthog-python-mcp",
            "$lib_version": "8.4.3", "$set": {"email": "someone@example.com"}, "product": "seiche", "surface": "mcp",
            **extra,
        },
        "$set": {"email": "someone@example.com"},
    }


def test_before_send_rebuilds_each_event_from_the_allow_list():
    sent = mcp_analytics.before_send(_sdk_shaped("$mcp_tool_call"))
    assert set(sent) == {"event", "uuid", "timestamp", "distinct_id", "properties", "options"}
    assert sent["distinct_id"] == SENTINEL
    assert sent["options"] == {"process_person_profile": False, "cookieless_mode": True}
    properties = sent["properties"]
    assert set(properties) <= ALLOWED_PROPERTIES
    assert properties["$mcp_parameters"] == {"metric_id": "withheld", "section": "summary"}
    assert properties["$raw_user_agent"] == "python-httpx/0.28.1"
    assert properties["$host"] == "api.seiche.info" and properties["$geoip_disable"] is True
    assert (properties["product"], properties["surface"]) == ("seiche", "mcp")
    assert "someone@example.com" not in json.dumps(sent) and "203.0.113.7" not in json.dumps(sent)
    for event in ("$exception", "$identify", "$create_alias", "$set", "$mcp_custom", "$pageview", None):
        assert mcp_analytics.before_send(_sdk_shaped(event)) is None, event
    assert mcp_analytics.before_send("not an event") is None
    forged = _sdk_shaped("$mcp_tool_call", **{"$mcp_tool_name": "someone@example.com",
                                              "$mcp_listed_tool_names": ["data_health", "made_up"]})
    properties = mcp_analytics.before_send(forged)["properties"]
    assert properties["$mcp_tool_name"] == "unknown" and properties["$mcp_parameters"] == {}
    assert properties["$mcp_listed_tool_names"] == ["data_health"]


# ---- never in the way ------------------------------------------------------------------------


class _Raising:
    def __getattr__(self, _name):
        def fail(*_args, **_kwargs):
            raise RuntimeError("SDK failure")

        return fail


def test_observe_swallows_sdk_errors_and_never_changes_the_reply(monkeypatch):
    monkeypatch.setattr(mcp_analytics, "_client", _Raising())
    message = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "data_health", "arguments": {}}}
    reply = {"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": "ok"}]}}
    before = copy.deepcopy((message, reply))
    mcp_analytics.observe(message, reply, time.monotonic(), "x/1", api._mcp_response_class)
    mcp_analytics.observe(message, reply, time.monotonic(), "x/1", lambda _r: 1 / 0)
    assert (message, reply) == before


def test_stop_never_holds_shutdown_for_long(monkeypatch):
    released = threading.Event()

    class Slow:
        def flush(self, timeout_seconds=None):
            released.wait(30)

        def shutdown(self):
            pass

    monkeypatch.setattr(mcp_analytics, "_client", Slow())
    started = time.monotonic()
    mcp_analytics.stop(timeout=0.2)
    assert time.monotonic() - started < 3
    assert not mcp_analytics.enabled()
    released.set()


# ---- end to end through the real SDK and the hosted route ------------------------------------


@pytest.fixture()
def client(tmp_path, monkeypatch, fake_snap):
    monkeypatch.setattr(mcp_server, "_get_snapshot", lambda force=False: fake_snap)
    monkeypatch.setattr(mcp_server, "_get_completed_snapshot", lambda: fake_snap)

    async def fake_snapshot(force=False):
        return fake_snap

    monkeypatch.setattr(api.assemble, "snapshot", fake_snapshot)

    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 8, 21, 12, 0, tzinfo=tz)

    monkeypatch.setattr(api, "datetime", FrozenDateTime)
    monkeypatch.setattr(mcp_server, "datetime", FrozenDateTime)
    monkeypatch.setattr(usage, "DB_PATH", tmp_path / "usage.sqlite")
    monkeypatch.setattr(accounts, "DB_PATH", tmp_path / "accounts.sqlite")
    monkeypatch.setattr(api, "_mcp_limiter", api._RateLimiter(api.MCP_RATE_LIMIT_PER_MIN))
    monkeypatch.setenv("SEICHE_AUTH_SECRET", "test-secret-not-for-prod")
    accounts.add_user("desk_pro", "correct horse battery", tier="pro")
    return TestClient(api.app)


def _rpc(method, params=None, msg_id=1):
    body = {"jsonrpc": "2.0", "id": msg_id, "method": method}
    if params is not None:
        body["params"] = params
    return body


EXCHANGES = [
    _rpc("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                        "clientInfo": {"name": "Example Client", "version": "1.2.3"}}),
    _rpc("tools/list"),
    _rpc("prompts/list"),
    _rpc("tools/call", {"name": "source_rights_status", "arguments": {}}),
    _rpc("tools/call", {"name": "gold_inventory_carry", "arguments": {
        "quantity_kg": "1", "fineness": "0.995", "price_usd_per_oz": "2650.5", "annual_rate_pct": "5.25",
        "fx_inr_per_usd": "84.1", "fees_usd": "100", "days": 30, "day_count": 365}}),
    _rpc("tools/call", {"name": "money_market_context", "arguments": {
        "section": "summary", "metric_id": "someone@example.com", "window_days": 5}}),
    _rpc("tools/call", {"name": "no_such_tool", "arguments": {"q": "someone@example.com"}}),
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
]


def _replies(client, headers=None):
    return [(m.get("method"), client.post("/mcp", json=m, headers=headers or {}).content) for m in EXCHANGES]


def test_surface_and_replies_are_byte_identical_and_events_are_scrubbed(client, monkeypatch):
    pytest.importorskip("posthog.mcp", reason="posthog>=8 is a declared dependency")
    token = accounts.issue_token("desk_pro", "pro")["token"]
    bearer = {"Authorization": f"Bearer {token}"}
    off = _replies(client) + _replies(client, bearer)

    captured: list[dict] = []
    clean = mcp_analytics.before_send

    def recorded(message):
        out = clean(message)
        if out is not None:
            captured.append(copy.deepcopy(out))
        return out

    monkeypatch.setattr(mcp_analytics, "before_send", recorded)
    assert mcp_analytics.start({"POSTHOG_PROJECT_TOKEN": TOKEN}, send=False) is True
    try:
        on = _replies(client) + _replies(client, bearer)
    finally:
        mcp_analytics.stop(timeout=5.0)

    # The advertised surface (initialize instructions, tools/list, prompts/list) and every
    # reply, anonymous and authenticated, are the same bytes with capture on and off.
    assert on == off
    surfaces = {method for method, _ in off}
    assert {"initialize", "tools/list", "prompts/list", "tools/call"} <= surfaces
    tools = json.loads(dict(off)["tools/list"])["result"]["tools"]
    for tool in tools:
        for injected in ("context", "llm_model", "conversation_id"):
            assert injected not in tool["inputSchema"].get("properties", {}), (tool["name"], injected)
        assert "_mcp_instructions" not in json.dumps(tool.get("outputSchema", {}))
    assert {"get_more_tools", "send_feedback"}.isdisjoint(tool["name"] for tool in tools)

    events = [event["event"] for event in captured]
    assert events.count("$mcp_initialize") == 2 and events.count("$mcp_tools_list") == 2
    assert events.count("$mcp_tool_call") == 8
    for event in captured:
        assert event["distinct_id"] == SENTINEL
        assert event["options"]["cookieless_mode"] is True
        assert event["options"]["process_person_profile"] is False
        assert set(event["properties"]) <= ALLOWED_PROPERTIES
        assert event["properties"]["$raw_user_agent"] == "testclient"
        assert event["properties"]["$host"] == "api.seiche.info"
    serialized = json.dumps(captured)
    for private in ("someone@example.com", token, "2650.5", "partial_release", "correct horse battery"):
        assert private not in serialized, private
    calls = {}
    for event in captured:
        if event["event"] == "$mcp_tool_call":
            calls.setdefault(event["properties"]["$mcp_tool_name"], []).append(event["properties"])
    assert calls["gold_inventory_carry"][0]["$mcp_parameters"]["day_count"] == 365
    assert calls["gold_inventory_carry"][0]["$mcp_parameters"]["price_usd_per_oz"] == "withheld"
    assert calls["gold_inventory_carry"][0]["$mcp_is_error"] is False
    rejected = calls["money_market_context"][0]
    assert rejected["$mcp_is_error"] is True and rejected["$mcp_error_type"] == "invalid_params"
    assert rejected["$mcp_parameters"] == {"metric_id": "withheld", "section": "summary", "window_days": "withheld"}
    assert calls["unknown"][0]["$mcp_parameters"] == {}
    initialize = next(e for e in captured if e["event"] == "$mcp_initialize")["properties"]
    assert (initialize["$mcp_client_name"], initialize["$mcp_client_version"]) == ("Example Client", "1.2.3")
    assert initialize["$mcp_protocol_version"] == "2025-11-25"
