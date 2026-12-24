"""The hosted MCP-over-HTTP transport and its usage meter.

Exercises the /mcp endpoint through FastAPI's TestClient with a canned snapshot
(no network) and an isolated usage DB (no shared state).
"""

import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from seiche import accounts, api, mcp_server, usage, world_model_delivery


@pytest.fixture()
def client(tmp_path, monkeypatch, fake_snap):
    # no network: every tool reads the canned board (fake_snap from conftest)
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
    # Isolate both mutable stores. Current account rows are authoritative for
    # bearer access, so the signed tier inside a token is never sufficient.
    monkeypatch.setattr(usage, "DB_PATH", tmp_path / "usage.sqlite")
    monkeypatch.setattr(accounts, "DB_PATH", tmp_path / "accounts.sqlite")
    monkeypatch.setattr(
        api, "_mcp_limiter", api._RateLimiter(api.MCP_RATE_LIMIT_PER_MIN)
    )
    # deterministic auth
    monkeypatch.setenv("SEICHE_AUTH_SECRET", "test-secret-not-for-prod")
    # The fully-open default serves everyone the full surface; these tests
    # pin the RE-GATED configuration where anonymous shaping still applies.
    monkeypatch.setenv("SEICHE_BOARD_AUTH", "1")
    accounts.add_user("desk_pro", "correct horse battery", tier="pro")
    accounts.add_user("founder_1", "correct horse battery", tier="founder")
    return TestClient(api.app)


def _pro_token():
    from seiche import accounts

    return accounts.issue_token("desk_pro", "pro")["token"]


def test_india_summary_and_exact_metric_over_http_preserve_rest_contract(client, monkeypatch):
    from datetime import UTC
    from seiche import india_funding
    desk = india_funding.build([], now=datetime(2026, 10, 1, tzinfo=UTC), include_history=False)
    monkeypatch.setattr(india_funding, "read", lambda **kwargs: desk)
    def call(arguments):
        response = client.post("/mcp", json=_rpc("tools/call", {
            "name": "money_market_context", "arguments": arguments,
        }))
        assert response.status_code == 200
        return response.json()["result"]["structuredContent"]
    assert call({"section": "india"}) == call({"section": "india", "view": "full"})
    assert client.get("/api/v2/india-funding").json() == desk
    summary = call({"section": "india", "view": "summary"})["india"]
    assert summary["status"] == "unavailable"
    assert "sections" not in summary and "nodes" not in summary["curve"]
    metric_id = summary["metric_catalog"][0]["metric_ids"][0]
    metric = call({"section": "india", "view": "metric", "metric_id": metric_id})["india"]
    assert metric["metric"] == desk["sections"][0]["metrics"][0]
    assert metric["metric"]["availability"] == "UNAVAILABLE"
    assert client.get("/api/v2/india-funding?view=summary").status_code == 422


def _rpc(method, params=None, msg_id=1):
    m = {"jsonrpc": "2.0", "method": method}
    if msg_id is not None:
        m["id"] = msg_id
    if params is not None:
        m["params"] = params
    return m


def _http_money_market_snapshot(fake_snap):
    sections = [
        {
            "id": section_id,
            "label": section_id.replace("_", " ").title(),
            "status": "available",
            "plain_language": "Synthetic transport fixture.",
            "metrics": [
                {
                    "id": f"{section_id}.metric",
                    "label": "Synthetic metric",
                    "value": 1.5,
                    "unit": "bp",
                    "asof": "2026-08-20",
                    "cadence": "daily",
                    "status": "available",
                    "freshness": "fresh",
                    "source": "Synthetic official source",
                    "explanation": "A transport-only metric.",
                    "formula": "100 x difference",
                }
            ],
        }
        for section_id in mcp_server.MONEY_MARKET_SECTION_IDS
    ]
    engine = {
        "ok": True,
        "schema": mcp_server.MONEY_MARKET_SCHEMA,
        "asof": "2026-08-20",
        "context_only": True,
        "plain_language": "The synthetic USD desk is orderly.",
        "quant_read": "The synthetic worst channel is p61.",
        "strongest_signal": {"metric_id": "repo_segments.metric"},
        "countercase": {"metric_id": "policy_corridor.metric"},
        "regime": {
            "state": "NORMAL",
            "worst_stress_percentile": 61.0,
            "indicators": [
                {
                    "metric_id": "repo_segments.metric",
                    "label": "Synthetic repo metric",
                    "value": 1.5,
                    "unit": "bp",
                    "asof": "2026-08-20",
                    "stress_percentile": 61.0,
                },
                {
                    "metric_id": "policy_corridor.metric",
                    "label": "Synthetic policy metric",
                    "value": 1.5,
                    "unit": "bp",
                    "asof": "2026-08-20",
                    "stress_percentile": 30.0,
                },
            ],
            "excluded_indicators": [],
        },
        "coverage": {"coverage_pct": 100.0},
        "freshness": {
            "desk_asof": "2026-08-20",
            "evaluation_asof": "2026-08-20",
        },
        "sections": sections,
        "charts": {"sentinel": ["NEVER RETURN MCP CHART"]},
        "methodology": {"alignment": "exact observation dates"},
        "formulas": [{"id": "basis_point_conversion"}],
        "caveats": ["Descriptive context only."],
        "source_metadata": [
            {
                "id": "fred_sofr",
                "asof": "2026-08-20",
                "cadence": "daily",
                "freshness": "fresh",
            }
        ],
    }
    return {
        **fake_snap,
        "engines": {**fake_snap["engines"], "money_market": engine},
    }


# ---- handshake & surface ----------------------------------------------------


def test_initialize_returns_session_header(client):
    r = client.post("/mcp", json=_rpc("initialize", {"protocolVersion": "2025-06-18"}))
    assert r.status_code == 200
    assert r.json()["result"]["serverInfo"]["name"] == "seiche"
    assert r.headers.get("Mcp-Session-Id")


def test_same_origin_mcp_directory_discovery_is_bounded_and_edge_visible(client):
    response = client.get("/.well-known/mcp.json")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "public, max-age=300"
    assert response.headers["x-content-type-options"] == "nosniff"
    document = response.json()
    assert document["canonicalCatalog"] == (
        "https://seiche.info/.well-known/ai-catalog.json"
    )
    assert len(document["servers"]) == 2
    server = document["servers"][0]
    assert server["name"] == "io.github.beepboop2025/seiche"
    assert server["version"] == api.assemble.VERSION
    assert server["transport"] == "streamable-http"
    assert server["url"] == "https://api.seiche.info/mcp"
    assert server["authentication"] == {
        "type": "none",
        "scope": "eight anonymous public research tools",
    }
    assert "tools" not in server
    corpus = document["servers"][1]
    assert corpus["name"] == "io.github.beepboop2025/seiche-market-corpus"
    assert corpus["url"] == "https://api.seiche.info/api/v2/corpus/mcp"
    assert corpus["authentication"] == {
        "type": "none",
        "scope": "public read-only discovery and rights-approved records",
    }
    assert corpus["availability"] == "declared_endpoint_verify_with_corpus_health"
    assert corpus["health"] == (
        "https://api.seiche.info/api/v2/corpus/healthz?deep=true"
    )
    assert corpus.get("status") not in {"active", "live"}
    assert "repository" not in corpus
    assert "tools" not in corpus

    caddy = (Path(__file__).resolve().parents[2] / "ops" / "Caddyfile").read_text(
        encoding="utf-8"
    )
    public_matcher = caddy.split("@public {", 1)[1].split("\n    }", 1)[0]
    assert "/.well-known/mcp.json" in public_matcher


def test_edge_serves_bounded_dormant_undertow_paypal_response():
    root = Path(__file__).resolve().parents[2]
    caddy = (root / "ops" / "Caddyfile").read_text(encoding="utf-8")
    block = caddy.split("handle /undertow/paypal/* {", 1)[1].split("\n    }", 1)[0]
    assert "reverse_proxy" not in block
    assert "127.0.0.1:8798" not in block
    assert 'header Content-Type "application/json; charset=utf-8"' in block
    assert 'header Cache-Control "no-store"' in block
    assert 'header Retry-After "86400"' in block
    assert '"status":"DORMANT"' in block
    assert "readiness preflight" in block
    readiness = (root / "docs" / "PAYPAL.md").read_text(encoding="utf-8")
    assert "Mandatory readiness preflight" in readiness
    assert "all six checks pass" in readiness


def test_edge_allows_undertow_modern_mcp_headers():
    caddy = (Path(__file__).resolve().parents[2] / "ops" / "Caddyfile").read_text(
        encoding="utf-8"
    )
    undertow = caddy.split("handle /undertow/mcp* {", 1)[1].split("\n    }", 1)[0]
    allow_headers = next(
        line for line in undertow.splitlines() if "Access-Control-Allow-Headers" in line
    )
    expose_headers = next(
        line
        for line in undertow.splitlines()
        if "Access-Control-Expose-Headers" in line
    )
    assert "MCP-Protocol-Version" in allow_headers
    assert "Mcp-Method" in allow_headers
    assert "Mcp-Name" in allow_headers
    assert "X-MCP-Trade-Safety-Usage-Used" in expose_headers
    assert "X-MCP-Trade-Safety-Usage-Limit" in expose_headers
    assert "X-MCP-Trade-Safety-Usage-Remaining" in expose_headers


def test_undertow_curated_discovery_tracks_the_public_tool_count():
    caddy = (Path(__file__).resolve().parents[2] / "ops" / "Caddyfile").read_text(
        encoding="utf-8"
    )
    block = caddy.split("@undertow_index path", 1)[1].split(
        "@undertow_static", 1
    )[0]
    assert '"authentication":"none for ten public tools"' in block
    assert "none for nine public tools" not in block


def test_public_api_discovery_is_curated(client):
    r = client.get("/api")
    assert r.status_code == 200
    payload = r.json()
    assert payload["mcp"]["first_tool"] == "source_rights_status"
    assert payload["mcp"]["authentication"] == "none for the available public research tools"
    assert payload["delivery"]["url"].endswith("?start=agent_api")
    assert "11:30 UTC" not in payload["delivery"]["outcome"]
    assert "material funding-state alerts" in payload["delivery"]["outcome"]
    assert payload["rest"]["small_gauge"] == "/api/gauge"
    assert payload["rest"]["usd_money_markets"] == "/api/money-markets"
    assert payload["rest"]["global_money_markets_v2"] == "/api/v2/money-markets"
    assert payload["rest"]["world_markets_v2"] == "/api/v2/world-markets"
    assert payload["rest"]["oil_funding"] == "/api/oil-funding"
    assert payload["rest"]["fx_materials"] == "/api/estuary"
    assert payload["rest"]["openapi"] == "/api/openapi.json"
    assert payload["rest"]["realtime_venue"] == "/undertow/live/quotes.json"
    assert "official macro" in payload["conventions"]["clocks"]


def test_public_openapi_is_curated_and_importable(client):
    r = client.get("/api/openapi.json")
    assert r.status_code == 200
    spec = r.json()
    assert spec["openapi"] == "3.1.0"
    assert spec["servers"] == [{"url": "https://api.seiche.info"}]
    assert "/api/gauge" in spec["paths"]
    assert "/api/health" in spec["paths"]
    assert "/api/public" in spec["paths"]
    assert "/api/money-markets" in spec["paths"]
    assert "/api/v2/money-markets" in spec["paths"]
    assert "/api/v2/world-markets" in spec["paths"]
    assert "/api/oil-funding" in spec["paths"]
    assert "/api/estuary" in spec["paths"]
    money_schema = spec["paths"]["/api/money-markets"]["get"]["responses"]["200"]
    money_schema = money_schema["content"]["application/json"]["schema"]
    assert money_schema["required"] == ["schema"]
    assert (
        money_schema["properties"]["schema"]["const"] == "seiche.money-market-desk.v1"
    )
    health = spec["paths"]["/api/health"]["get"]
    assert set(health["responses"]) == {"200", "503"}
    assert any(p["name"] == "require_rebuilt" for p in health["parameters"])
    unavailable = health["responses"]["503"]["content"]["application/json"]["schema"]
    assert unavailable["required"] == ["status", "version"]
    assert unavailable["properties"]["status"]["enum"] == [
        "agent_room_not_ready",
        "warming_or_unavailable",
        "rebuilding_from_last_known_good",
        "rebuilt_without_market_evidence",
    ]
    assert unavailable["additionalProperties"] is False
    assert set(health["responses"]["503"]["headers"]) == {
        "Cache-Control",
        "Retry-After",
    }
    assert "never starts or waits" in health["description"]
    for path in ("/api/oil-funding", "/api/estuary", "/api/public"):
        operation = spec["paths"][path]["get"]
        assert operation["deprecated"] is True
        assert set(operation["responses"]) == {"403"}
    # The gauge is served from the per-engine projection: withheld fields are
    # null there, so the route itself is no longer refused.
    assert spec["paths"]["/api/gauge"]["get"].get("deprecated") is not True
    assert "/undertow/live/quotes.json" in spec["paths"]
    assert "/api/auth/login" not in spec["paths"]
    assert "/api/deep" not in spec["paths"]
    assert world_model_delivery.DELIVERY_ROUTE not in spec["paths"]
    assert "public" in r.headers["cache-control"]


def test_successful_tool_call_emits_privacy_safe_activation_log(
    client, caplog, monkeypatch
):
    monkeypatch.setattr(api._mcp_activation_log, "handlers", [caplog.handler])
    with caplog.at_level(logging.INFO, logger=api._mcp_activation_log.name):
        r = client.post(
            "/mcp",
            json=_rpc("tools/call", {"name": "data_health", "arguments": {}}),
            headers={
                "Authorization": "Bearer private-token-marker",
                "X-Forwarded-For": "198.51.100.24",
            },
        )
    assert r.status_code == 200
    record = next(
        record for record in caplog.records if "mcp_activation" in record.getMessage()
    )
    assert record.levelno == logging.INFO
    assert record.getMessage() == (
        "mcp_activation product=seiche surface=public "
        "tool=data_health outcome=success origin=edge response_class=result"
    )


def test_tool_notifications_do_not_emit_completion_events(client, monkeypatch, caplog):
    monkeypatch.setattr(api._mcp_activation_log, "handlers", [caplog.handler])
    tool_calls = []
    monkeypatch.setitem(
        mcp_server.TOOLS, "data_health", lambda **kwargs: tool_calls.append(kwargs)
    )
    with caplog.at_level(logging.INFO, logger=api._mcp_activation_log.name):
        response = client.post(
            "/mcp",
            json=_rpc(
                "tools/call", {"name": "data_health", "arguments": {}}, msg_id=None
            ),
        )
    assert response.status_code == 202
    assert tool_calls == []
    assert not any("mcp_activation" in record.getMessage() for record in caplog.records)


def test_batch_logs_only_replied_tool_call(client, monkeypatch, caplog):
    monkeypatch.setattr(api._mcp_activation_log, "handlers", [caplog.handler])
    calls = [
        _rpc("tools/call", {"name": "data_health", "arguments": {}}, msg_id=None),
        _rpc("tools/call", {"name": "data_health", "arguments": {}}, msg_id=0),
        _rpc("ping", msg_id=2),
    ]
    with caplog.at_level(logging.INFO, logger=api._mcp_activation_log.name):
        response = client.post("/mcp", json=calls)
    assert response.status_code == 200
    assert [row["id"] for row in response.json()] == [0, 2]
    assert response.headers["X-MCP-Usage-Used"] == "1"
    events = [
        record.getMessage()
        for record in caplog.records
        if "mcp_activation" in record.getMessage()
    ]
    assert events == [
        "mcp_activation product=seiche surface=public tool=data_health "
        "outcome=success origin=direct response_class=result"
    ]


@pytest.mark.parametrize(
    ("response", "classification"),
    [
        (
            {
                "result": {
                    "content": [{"type": "text", "text": "HOLD private-result-marker"}]
                }
            },
            "result",
        ),
        (
            {
                "result": {
                    "isError": True,
                    "content": [{"text": "private-result-marker"}],
                }
            },
            "tool_error",
        ),
        (
            {"error": {"code": -32600, "message": "private-error-marker"}},
            "invalid_request",
        ),
        (
            {"error": {"code": -32601, "message": "private-error-marker"}},
            "method_not_found",
        ),
        (
            {"error": {"code": -32602, "message": "private-error-marker"}},
            "invalid_params",
        ),
        (
            {"error": {"code": -32603, "message": "private-error-marker"}},
            "internal_error",
        ),
        ({"error": {"code": -32099, "message": "private-error-marker"}}, "rpc_error"),
        ({"error": {"code": True, "message": "private-error-marker"}}, "rpc_error"),
        ({"error": "private-error-marker"}, "rpc_error"),
        ({"result": "private-result-marker"}, "invalid_response"),
        ({}, "invalid_response"),
    ],
)
def test_completion_classification_is_bounded_and_private(
    response, classification, caplog, monkeypatch
):
    monkeypatch.setattr(api._mcp_activation_log, "handlers", [caplog.handler])
    message = _rpc(
        "tools/call",
        {"name": "private-tool-marker", "arguments": {"secret": "private-arg-marker"}},
    )
    with caplog.at_level(logging.INFO, logger=api._mcp_activation_log.name):
        api._log_mcp_activation(message, response, "public", "direct")
    event = caplog.records[-1].getMessage()
    outcome = "success" if classification == "result" else "error"
    assert event == (
        "mcp_activation product=seiche surface=public tool=unknown "
        f"outcome={outcome} origin=direct response_class={classification}"
    )
    assert "private-" not in event


def test_no_response_is_not_a_completion(caplog, monkeypatch):
    monkeypatch.setattr(api._mcp_activation_log, "handlers", [caplog.handler])
    with caplog.at_level(logging.INFO, logger=api._mcp_activation_log.name):
        api._log_mcp_activation(
            _rpc("tools/call", {"name": "data_health"}), None, "public", "direct"
        )
    assert caplog.records == []


def test_activation_logger_emits_info_without_root_configuration(monkeypatch):
    """The production event has a local sink; root can stay quiet."""
    records = []

    class Capture(logging.Handler):
        def emit(self, record):
            records.append(record)

    activation_log = api._mcp_activation_log
    root_log = logging.getLogger()
    assert any(
        isinstance(handler, logging.StreamHandler)
        for handler in activation_log.handlers
    )
    monkeypatch.setattr(root_log, "handlers", [])
    monkeypatch.setattr(root_log, "level", logging.WARNING)
    monkeypatch.setattr(activation_log, "handlers", [Capture()])

    api._log_mcp_activation(
        _rpc("tools/call", {"name": "data_health", "arguments": {}}),
        {"jsonrpc": "2.0", "id": 1, "result": {"content": [], "isError": False}},
        "public",
        "direct",
    )

    assert activation_log.name == "seiche.mcp.activation"
    assert activation_log.level == logging.INFO
    assert activation_log.propagate is False
    assert len(records) == 1
    assert records[0].levelno == logging.INFO
    assert records[0].getMessage().startswith("mcp_activation product=seiche ")


def test_board_gate_never_decides_mcp_entitlements(client, monkeypatch):
    """SEICHE_BOARD_AUTH is about the BROWSER board, not the MCP surface.

    `public = ident is None and _board_gate_enabled()` meant that with the
    gate off — the shipped default — the conjunction was false for everyone,
    so anonymous callers received the FULL surface and the positioning book,
    the desk brief and the flows engine were readable by plain curl.

    Seiche stays free: the conclusion, the analogs, the PROOF scoreboard and
    data health are anonymous either way. What must not move with a browser
    setting is who may read the proprietary engines. Asserted as a FAMILY,
    not as the specific names that happened to leak.
    """
    engines = (
        "positioning_book",
        "desk_brief",
        "replay_asof",
        "funding_stress_forecast",
        "ask_desk",
    )
    public_good = ("source_rights_status", "data_health", "money_market_context", "world_markets_context")

    for gate in ("1", None):
        if gate is None:
            monkeypatch.delenv("SEICHE_BOARD_AUTH", raising=False)
        else:
            monkeypatch.setenv("SEICHE_BOARD_AUTH", gate)
        names = {
            t["name"]
            for t in client.post("/mcp", json=_rpc("tools/list")).json()["result"][
                "tools"
            ]
        }
        for engine in engines:
            assert (
                engine not in names
            ), f"{engine} anonymous with SEICHE_BOARD_AUTH={gate!r}"
        for free in public_good:
            assert (
                free in names
            ), f"{free} must stay free with SEICHE_BOARD_AUTH={gate!r}"


def test_flows_are_withheld_for_anonymous_and_authenticated_clients(client, monkeypatch):
    from seiche import wakeflows
    def forbidden(*args, **kwargs):
        pytest.fail("restricted flows must not load")
    monkeypatch.setattr(wakeflows, "load", forbidden)
    for headers in ({}, {"Authorization": f"Bearer {_pro_token()}"}):
        result = client.post("/mcp", json=_rpc("tools/call", {"name": "institutional_flows", "arguments": {}}), headers=headers).json()["result"]
        assert result["isError"] is True
        assert result["structuredContent"]["availability"] == "unavailable"



def test_anonymous_sees_only_available_public_tools(client):
    response = client.post("/mcp", json=_rpc("tools/list"))
    names = {t["name"] for t in response.json()["result"]["tools"]}
    assert names == {"source_rights_status", "gift_city_context", "gold_inventory_carry", "market_workbench", "research_network", "data_health", "money_market_context", "world_markets_context"}



def test_anonymous_tool_descriptors_are_openai_plugin_ready(client):
    response = client.post("/mcp", json=_rpc("tools/list"))
    tools = response.json()["result"]["tools"]

    assert response.status_code == 200
    assert len(tools) == 8
    for tool in tools:
        assert tool["outputSchema"]["type"] == "object"
        assert tool["annotations"] == {
            "title": tool["title"],
            "readOnlyHint": True,
            "idempotentHint": True,
            "destructiveHint": False,
            "openWorldHint": False,
        }

    world = next(tool for tool in tools if tool["name"] == "world_markets_context")
    world_schema = world["outputSchema"]
    success_required = set(world_schema["anyOf"][0]["required"])
    assert {
        "schema",
        "clocks",
        "citation",
        "scope",
        "coverage",
        "status_definitions",
        "disclaimer",
    } <= success_required
    assert world_schema["anyOf"][0]["properties"]["schema"]["const"] == (
        mcp_server.WORLD_MARKETS_SCHEMA
    )
    assert world_schema["anyOf"][-1]["properties"]["status"]["const"] == "FAILED"


def test_anonymous_money_market_tool_is_bounded_granular_and_chartless(
    client, monkeypatch, fake_snap
):
    snap = _http_money_market_snapshot(fake_snap)
    monkeypatch.setattr(mcp_server, "_get_completed_snapshot", lambda: snap)

    summary_response = client.post(
        "/mcp",
        json=_rpc(
            "tools/call",
            {
                "name": "money_market_context",
                "arguments": {},
            },
        ),
    )
    assert summary_response.status_code == 200
    summary = summary_response.json()["result"]["structuredContent"]
    assert summary["schema"] == mcp_server.MONEY_MARKET_SCHEMA
    assert summary["selection"] == "summary"
    assert summary["plain_language"].startswith(
        "Public redistribution permission"
    )
    assert summary["regime"]["state"] == "CANNOT_ASSESS"
    assert summary["chart_history_included"] is False
    assert all(item["title"] for item in summary["section_catalog"])
    assert "charts" not in summary

    section_response = client.post(
        "/mcp",
        json=_rpc(
            "tools/call",
            {
                "name": "money_market_context",
                "arguments": {"section": "repo_segments"},
            },
            msg_id=2,
        ),
    )
    section = section_response.json()["result"]["structuredContent"]
    assert [item["id"] for item in section["sections"]] == ["repo_segments"]
    assert section["sections"][0]["metrics"][0]["source"] == (
        "Synthetic official source"
    )
    assert "NEVER RETURN MCP CHART" not in json.dumps(section)

    invalid_response = client.post(
        "/mcp",
        json=_rpc(
            "tools/call",
            {
                "name": "money_market_context",
                "arguments": {"section": "charts"},
            },
            msg_id=3,
        ),
    )
    invalid = invalid_response.json()
    assert invalid["error"]["code"] == mcp_server.INVALID_PARAMS
    assert "arguments.section must be one of" in invalid["error"]["message"]


@pytest.mark.parametrize(
    "query_name",
    ("api_key", "api-key", "access_token", "token"),
)
def test_query_credential_stays_anonymous_and_warns(client, monkeypatch, query_name):
    monkeypatch.setattr(api, "_MCP_QUERY_CREDENTIAL_REJECT_AT", float("inf"))
    marker = "synthetic-query-credential"

    r = client.post(
        f"/mcp?{query_name}={marker}",
        json=_rpc("tools/list"),
    )

    assert r.status_code == 200
    names = {tool["name"] for tool in r.json()["result"]["tools"]}
    assert "positioning_book" not in names
    assert r.headers["Warning"].startswith("299 Seiche")
    assert r.headers["Deprecation"] == "@1786665600"
    assert r.headers["Sunset"] == "Tue, 15 Sep 2026 00:00:00 GMT"
    assert marker not in r.text


def test_authorization_header_wins_during_query_transition(client, monkeypatch):
    monkeypatch.setattr(api, "_MCP_QUERY_CREDENTIAL_REJECT_AT", float("inf"))

    r = client.post(
        "/mcp?api_key=synthetic-query-credential",
        json=_rpc("tools/list"),
        headers={"Authorization": f"Bearer {_pro_token()}"},
    )

    assert r.status_code == 200
    names = {tool["name"] for tool in r.json()["result"]["tools"]}
    assert "positioning_book" not in names
    assert "source_rights_status" in names
    assert r.headers["Warning"].startswith("299 Seiche")


def test_noncredential_query_does_not_emit_transition_headers(client):
    r = client.post("/mcp?source=catalog", json=_rpc("tools/list"))

    assert r.status_code == 200
    assert "Warning" not in r.headers
    assert "Deprecation" not in r.headers
    assert "Sunset" not in r.headers


def test_anonymous_legacy_call_is_explicitly_unavailable(client):
    result = client.post("/mcp", json=_rpc("tools/call", {"name": "replay_asof", "arguments": {"date": "2019-09-17"}})).json()["result"]
    assert result["isError"] is True
    assert result["structuredContent"]["availability"] == "unavailable"



def test_malformed_params_does_not_500(client):
    # params as an array (valid JSON, wrong shape) must not crash the endpoint
    r = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": [1, 2, 3]},
    )
    assert r.status_code == 200
    assert r.json()["error"]["code"] == mcp_server.INVALID_PARAMS


def test_oversized_batch_is_rejected(client):
    batch = [_rpc("ping", msg_id=i) for i in range(200)]
    r = client.post("/mcp", json=batch)
    assert r.status_code == 413


def test_authenticated_sees_full_surface(client):
    r = client.post(
        "/mcp",
        json=_rpc("tools/list"),
        headers={"Authorization": f"Bearer {_pro_token()}"},
    )
    names = {t["name"] for t in r.json()["result"]["tools"]}
    assert "positioning_book" not in names
    assert "source_rights_status" in names


# ---- tool calls & metering --------------------------------------------------


def test_available_tool_returns_content_and_meters(client):
    response = client.post("/mcp", json=_rpc("tools/call", {"name": "source_rights_status", "arguments": {}}))
    assert response.status_code == 200
    assert response.json()["result"]["structuredContent"]["status"] == "partial_release"
    assert response.headers["X-MCP-Usage-Used"] == "1"
    assert response.headers["X-MCP-Usage-Limit"] == str(usage.MCP_ANON_DAILY)



def test_locked_meter_refuses_tool_and_recovers_without_bypassing_quota(client, monkeypatch):
    call = _rpc("tools/call", {"name": "data_health", "arguments": {}})
    dispatched = []
    dispatch = mcp_server.dispatch

    def track_dispatch(*args, **kwargs):
        dispatched.append(args[0])
        return dispatch(*args, **kwargs)

    monkeypatch.setattr(mcp_server, "dispatch", track_dispatch)
    usage.peek("ip:testclient")
    lock = sqlite3.connect(usage.DB_PATH)
    try:
        lock.execute("BEGIN EXCLUSIVE")
        response = client.post("/mcp", json=call)
        assert response.status_code == 503
        assert response.headers["Retry-After"] == "5"
        assert response.headers["Cache-Control"] == "no-store"
        assert response.json()["id"] == call["id"]
        assert "tool was not executed" in response.json()["error"]["message"]
        assert str(usage.DB_PATH) not in response.text
        assert dispatched == []
    finally:
        lock.rollback()
        lock.close()
    response = client.post("/mcp", json=call)
    assert response.status_code == 200
    assert response.headers["X-MCP-Usage-Used"] == "1"
    assert len(dispatched) == 1


def test_meter_fault_is_bounded_and_isolated_within_batch(client, monkeypatch):
    charges = []

    def unavailable(*args):
        charges.append(args)
        raise sqlite3.OperationalError("private database path")

    monkeypatch.setattr(usage, "charge", unavailable)
    calls = [
        _rpc("tools/call", {"name": "data_health", "arguments": {}}, msg_id=1),
        _rpc("ping", msg_id=2),
        _rpc("tools/call", {"name": "data_health", "arguments": {}}, msg_id=3),
    ]
    response = client.post("/mcp", json=calls)
    assert response.status_code == 200
    results = response.json()
    assert [row["id"] for row in results] == [1, 2, 3]
    assert "error" in results[0] and "error" in results[2]
    assert results[1]["result"] == {}
    assert len(charges) == 1
    assert "private database path" not in response.text


def test_usage_report_storage_fault_does_not_report_zero(client, monkeypatch):
    def unavailable(*args):
        raise sqlite3.OperationalError("private database path")

    monkeypatch.setattr(usage, "peek", unavailable)
    response = client.get("/mcp/usage")
    assert response.status_code == 503
    assert response.headers["Cache-Control"] == "no-store"
    assert "used_today" not in response.json()
    assert "private database path" not in response.text


def test_context_routes_expose_their_current_rights_boundary(client):
    for path in ("/api/oil-funding", "/api/estuary"):
        response = client.get(path)
        assert response.status_code == 403
        assert response.json()["availability"] == "unavailable"
        assert response.headers["cache-control"] == "no-store"
    money = client.get("/api/money-markets")
    assert money.status_code == 200
    assert money.json()["schema"] == "seiche.money-market-desk.v1"
    assert money.json()["regime"]["state"] == "CANNOT_ASSESS"



def test_rest_and_mcp_age_last_known_good_money_market_snapshot(
    client, monkeypatch, fake_snap
):
    snap = _http_money_market_snapshot(fake_snap)
    engine = snap["engines"]["money_market"]
    engine["asof"] = "2026-07-01"
    engine["freshness"]["desk_asof"] = "2026-07-01"
    engine["freshness"]["evaluation_asof"] = "2026-07-01"
    for section in engine["sections"]:
        for metric in section["metrics"]:
            metric["asof"] = "2026-07-01"
    for indicator in engine["regime"]["indicators"]:
        indicator["asof"] = "2026-07-01"
    for source in engine["source_metadata"]:
        source["asof"] = "2026-07-01"

    async def old_snapshot(force=False):
        return snap

    monkeypatch.setattr(api.assemble, "snapshot", old_snapshot)
    monkeypatch.setattr(mcp_server, "_get_completed_snapshot", lambda: snap)

    rest = client.get("/api/money-markets")
    assert rest.status_code == 200
    rest_payload = rest.json()
    assert rest_payload["regime"]["state"] == "CANNOT_ASSESS"
    assert rest_payload["freshness"]["evaluation_asof"] == "2026-08-21"
    assert rest_payload["sections"][0]["metrics"][0]["value"] is None
    assert rest_payload["sections"][0]["metrics"][0]["status"] == "restricted"
    assert rest_payload["sections"][0]["metrics"][0]["freshness"] == "stale"

    mcp_response = client.post(
        "/mcp",
        json=_rpc(
            "tools/call",
            {
                "name": "money_market_context",
                "arguments": {},
            },
        ),
    )
    mcp_payload = mcp_response.json()["result"]["structuredContent"]
    assert mcp_payload["regime"]["state"] == "CANNOT_ASSESS"
    assert mcp_payload["freshness"]["evaluation_asof"] == "2026-08-21"
    assert engine["regime"]["state"] == "NORMAL"


def test_non_billable_methods_are_not_metered(client):
    client.post("/mcp", json=_rpc("tools/list"))
    r = client.get("/mcp/usage")
    assert r.json()["used_today"] == 0  # tools/list is free


def test_quota_exceeded_returns_upgrade_prompt(client, monkeypatch, caplog):
    monkeypatch.setattr(usage, "MCP_ANON_DAILY", 1)
    monkeypatch.setattr(api._mcp_activation_log, "handlers", [caplog.handler])
    call = _rpc("tools/call", {"name": "data_health", "arguments": {}})
    with caplog.at_level(logging.INFO, logger=api._mcp_activation_log.name):
        first = client.post("/mcp", json=call)
        assert first.json()["result"].get("isError") is not True
        caplog.clear()
        second = client.post("/mcp", json=call)
    res = second.json()["result"]
    assert res["isError"] is True
    assert "quota reached" in res["content"][0]["text"]
    assert "seiche.info" in res["content"][0]["text"]
    assert not any("mcp_activation" in record.getMessage() for record in caplog.records)


def test_unlimited_tier_has_no_remaining_header(client):
    from seiche import accounts

    tok = accounts.issue_token("founder_1", "founder")["token"]
    r = client.post(
        "/mcp",
        json=_rpc("tools/call", {"name": "data_health", "arguments": {}}),
        headers={"Authorization": f"Bearer {tok}"},
    )
    assert r.headers["X-MCP-Usage-Used"] == "1"
    assert "X-MCP-Usage-Limit" not in r.headers  # None => unlimited


# ---- protocol edges ---------------------------------------------------------


def test_notification_only_body_returns_202(client):
    r = client.post("/mcp", json=_rpc("notifications/initialized", msg_id=None))
    assert r.status_code == 202


def test_empty_body_is_400(client):
    r = client.post("/mcp")
    assert r.status_code == 400


def test_get_opens_sse_channel(client):
    r = client.get("/mcp")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    # SSE comment line first: the stateless transport never sends messages.
    assert r.text.startswith(":")


def _sse_fields(text):
    """Field lines of an SSE body, parsed as the SSE standard does: comment
    lines start with a colon, and one space after the field colon is dropped."""
    fields = []
    for line in text.split("\n"):
        if not line or line.startswith(":"):
            continue
        name, _, value = line.partition(":")
        fields.append((name, value[1:] if value.startswith(" ") else value))
    return fields


def test_get_sse_channel_asks_clients_to_wait_before_reconnecting(client):
    r = client.get("/mcp")
    assert r.status_code == 200
    fields = _sse_fields(r.text)
    retry = [value for name, value in fields if name == "retry"]
    assert retry == [str(api.MCP_GET_RETRY_MS)]
    # SSE ignores a retry value that is not made of ASCII digits only.
    assert retry[0].isascii() and retry[0].isdigit()
    # Long enough to end the once-a-second reconnect loop of stock clients.
    assert api.MCP_GET_RETRY_MS >= 60_000
    # A blank line ends the block, so parsers apply the field.
    assert r.text.endswith("\n\n")
    # Still no message on this stream, and still the identity the external
    # route smoke check (ops/deploy/external-smoke-routes.txt) looks for.
    assert "data" not in [name for name, _ in fields]
    assert "stateless" in r.text


def test_get_mcp_route_is_unique():
    """Registration order must not silently shadow the SSE contract."""
    routes = [
        route
        for route in api.app.routes
        if getattr(route, "path", None) == "/mcp"
        and "GET" in (getattr(route, "methods", None) or set())
    ]
    assert len(routes) == 1


def test_batch_returns_array(client):
    r = client.post("/mcp", json=[_rpc("ping", msg_id=1), _rpc("ping", msg_id=2)])
    body = r.json()
    assert isinstance(body, list) and len(body) == 2


# ---- usage report -----------------------------------------------------------


def test_usage_report_anonymous(client):
    r = client.get("/mcp/usage")
    j = r.json()
    assert j["tier"] == "anon"
    assert j["daily_limit"] == usage.MCP_ANON_DAILY
    assert "upgrade_url" in j


def test_usage_query_credential_stays_anonymous_and_warns(client, monkeypatch):
    monkeypatch.setattr(api, "_MCP_QUERY_CREDENTIAL_REJECT_AT", float("inf"))

    r = client.get("/mcp/usage?access_token=synthetic-query-credential")

    assert r.status_code == 200
    assert r.json()["tier"] == "anon"
    assert r.headers["Warning"].startswith("299 Seiche")
    assert r.headers["Deprecation"] == "@1786665600"
    assert r.headers["Sunset"] == "Tue, 15 Sep 2026 00:00:00 GMT"


def test_query_credentials_are_rejected_after_sunset(client, monkeypatch):
    monkeypatch.setattr(api, "_MCP_QUERY_CREDENTIAL_REJECT_AT", 0)
    marker = "synthetic-query-credential"

    mcp = client.post(
        f"/mcp?token={marker}",
        json=_rpc("tools/list"),
        headers={"Authorization": f"Bearer {_pro_token()}"},
    )
    usage_report = client.get(f"/mcp/usage?api-key={marker}")

    for response in (mcp, usage_report):
        assert response.status_code == 400
        assert response.headers["WWW-Authenticate"] == 'Bearer realm="seiche"'
        assert response.headers["Sunset"] == "Tue, 15 Sep 2026 00:00:00 GMT"
        assert marker not in response.text


def test_usage_report_reflects_calls(client):
    client.post(
        "/mcp", json=_rpc("tools/call", {"name": "data_health", "arguments": {}})
    )
    r = client.get("/mcp/usage")
    assert r.json()["used_today"] == 1


def test_chat_drawings_are_served_over_http_and_spend_no_call(client):
    def result(method, params=None):
        response = client.post("/mcp", json=_rpc(method, params))
        assert response.status_code == 200
        return response.json()["result"]

    used = client.get("/mcp/usage").json()["used_today"]
    listed = [row["uri"] for row in result("resources/list")["resources"]]
    assert listed == list(mcp_server.mcp_views.VIEWS)
    for uri in listed:
        [page] = result("resources/read", {"uri": uri})["contents"]
        assert page["uri"] == uri and page["text"].startswith("<!doctype html>")
    assert client.get("/mcp/usage").json()["used_today"] == used
