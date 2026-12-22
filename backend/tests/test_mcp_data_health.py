"""data_health: a compact, self-consistent default and an explicit full selection.

The 0.16.18 tool returned every provenance row twice (structuredContent and its
JSON text mirror), about 465 KB for the live 164-source board, and an empty
faults list beside stale and dead rows while its reading said a non-empty
faults list is what signals stale data. These tests hold the default summary to
a size bound on a board shaped like the live one, reconcile its counts with its
rows, and keep faults (collection failures) apart from freshness.
"""

from __future__ import annotations

import hashlib
import json

import pytest

from seiche import mcp_server as mcp
from seiche.public_rights import REASON as FRED_REASON

NATIVE_BASIS = "age of latest observation versus this series' native publication cadence"
CP_BASIS = (
    "age of the last qualifying print; the Federal Reserve CP release reports n.a. when "
    "trade data is insufficient, so this age is upstream suppression, not a collector "
    "fault; dead only after 90 days without a print"
)
TABLE_BASIS = "fetch clock only; this table contains heterogeneous observation dates"
# The default response must stay well under this many bytes on the wire.
WIRE_LIMIT_BYTES = 100_000


def _original(index: int, staleness: str, age: int | None, *, basis: str = NATIVE_BASIS) -> dict:
    """An original-publisher row with the live board's metadata (about 1.5 KB)."""
    digest = hashlib.sha256(f"synthetic-capture-{index}".encode()).hexdigest()
    return {
        "mnemonic": f"SYN_ORIGINAL_{index}", "source": "synthetic_original",
        "remote_id": f"SYN.{index}.D", "label": f"Synthetic official daily series {index}",
        "unit": "%", "freq": "D", "asof": "2026-11-28",
        "fetched_at": f"2026-12-01T05:{index % 60:02d}:46+00:00", "staleness": staleness,
        "age_days": age, "freshness_grace_days": 4, "freshness_basis": basis, "n_obs": 1455,
        "publication_frequency": "D", "freshness_policy": "synthetic-direct-daily-v1",
        "publication_schedule": {
            "source_url": "https://publisher.example/releases/", "timezone": "America/New_York",
            "rule": "daily release; a tenor is n.a. when trade data is insufficient",
            "clock_precision": "unknown", "latest_due_at": None, "actual_published_at": None,
            "missed_publication_opportunities": None,
        },
        "source_url": "https://publisher.example/releases/data/SYN_xml.zip",
        "terms_url": "https://publisher.example/disclaimer.htm",
        "attribution": "Source: Synthetic Statistics Office, derived from data supplied by a "
                       "synthetic depository.",
        "redistribution_status": "allowed", "rights_basis": "public_domain_with_attribution",
        "rights_scope": "Only these office-published statistics; no underlying third-party "
                        "transaction data or logos.",
        "terms_reviewed_at": "2026-11-09", "raw_capture_sha256": digest,
        "contract_sha256": digest, "normalized_points_sha256": digest,
        "publisher_dimensions": {"CP_TERM": "90", "CP_TYPE": "NAA", "CURRENCY": "NA",
                                 "FREQ": "9", "SERIES_NAME": f"SYN.{index}.D",
                                 "UNIT": "Percent", "UNIT_MULT": "1"},
        "observation_date_normalization": "publisher_date",
        "knowledge_time": "2026-12-01T05:11:46+00:00", "source_publication_time": None,
        "publication_time_policy": "unknown", "historical_point_in_time": False,
        "vintage": "publisher current vintage acquired at knowledge_time",
        "missing_observations": 0, "collection_ttl_minutes": 720,
        "history_export_allowed": True, "availability": "available",
    }


def _fred(index: int, staleness: str, age: int) -> dict:
    """A rights-restricted FRED row as the live board serves it."""
    return {
        "mnemonic": f"SYN_FRED_{index}", "source": "fred", "remote_id": f"PSYN{index}USDM",
        "label": f"Synthetic IMF benchmark {index}", "unit": "$/metric ton", "freq": "M",
        "asof": "2026-09-01", "fetched_at": "2026-12-01T01:41:00+00:00",
        "staleness": staleness, "age_days": age, "freshness_grace_days": 45,
        "freshness_basis": NATIVE_BASIS, "n_obs": 141, "collection_ttl_minutes": 1440,
        "history_export_allowed": False, "history_export_restriction": FRED_REASON,
        "availability": "available",
    }


def _table(index: int) -> dict:
    """A table envelope: a fetch clock, no observation clock."""
    return {
        "mnemonic": f"syn_table_{index}", "source": "syn", "label": f"Synthetic table {index}",
        "asof": None, "fetched_at": "2026-11-23T05:38:20+00:00" if index == 0
        else "2026-12-01T08:01:57+00:00", "staleness": "unknown", "age_days": None,
        "freshness_grace_days": None, "availability": "available",
        "freshness_basis": TABLE_BASIS,
    }


def _live_shaped_rows() -> list[dict]:
    """164 rows in the live board's mix of states and row shapes (1 December 2026):
    115 fresh, 25 aging, 7 stale, 2 dead and 15 unknown."""
    rows = [_original(index, "fresh", 1) for index in range(107)]
    rows += [_fred(index, "fresh", 30) for index in range(8)]
    rows += [_original(100 + index, "aging", 6) for index in range(18)]
    rows += [_original(130 + index, "aging", 7, basis=CP_BASIS) for index in range(2)]
    rows += [_fred(20 + index, "aging", 60) for index in range(5)]
    rows += [_fred(40 + index, "stale", 91) for index in range(7)]
    rows += [_original(150, "dead", 1952), _fred(60, "dead", 1775)]
    rows += [_table(index) for index in range(15)]
    return rows


def _board(rows: list[dict], faults: list[dict] | None = None) -> dict:
    return {"generated_at": "2026-12-01T08:58:30+00:00", "version": "0.16.18 estuary",
            "faults": faults or [], "provenance": rows}


@pytest.fixture()
def serve(monkeypatch):
    def install(board: dict) -> None:
        monkeypatch.setattr(mcp, "_get_snapshot", lambda force=False: board)

    return install


def _call(arguments: dict | None = None) -> dict:
    return mcp.dispatch(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
         "params": {"name": "data_health", "arguments": arguments or {}}},
        public=True,
    )


def _wire_bytes(response: dict) -> int:
    """The JSON-RPC body as the HTTP transport serializes it."""
    return len(json.dumps(response, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def test_the_default_is_a_compact_summary_well_under_the_wire_limit(serve):
    rows = _live_shaped_rows()
    serve(_board(rows))
    summary = _call()
    full = _call({"detail": "full"})
    result = summary["result"]
    payload = result["structuredContent"]

    assert payload["selection"] == "summary" and "provenance" not in payload
    assert _wire_bytes(summary) < WIRE_LIMIT_BYTES * 0.6
    # The full selection still serves every row, and it is the large one.
    assert full["result"]["structuredContent"]["provenance"] == rows
    assert _wire_bytes(full) > 4 * _wire_bytes(summary)
    # One envelope for every Seiche tool: the JSON block mirrors structuredContent
    # and the presentation block follows it.
    assert result["content"][0]["text"] == json.dumps(payload, indent=2, default=str)
    assert len(result["content"]) == 2


def test_counts_clocks_and_rows_reconcile(serve):
    rows = _live_shaped_rows()
    serve(_board(rows))
    payload = _call()["result"]["structuredContent"]

    assert payload["generated_at"] == "2026-12-01T08:58:30+00:00"
    assert payload["version"] == "0.16.18 estuary"
    assert payload["source_count"] == len(rows) == 164
    assert payload["staleness_counts"] == {"aging": 25, "dead": 2, "fresh": 115,
                                           "stale": 7, "unknown": 15}
    assert sum(payload["staleness_counts"].values()) == payload["source_count"]
    assert payload["availability_counts"] == {"available": 164}
    assert payload["fetch_clocks"] == {"oldest_fetch_at": "2026-11-23T05:38:20+00:00",
                                       "last_fetch_at": "2026-12-01T08:01:57+00:00"}
    listed = payload["not_fresh"]
    assert payload["not_fresh_truncated"] is False
    assert payload["not_fresh_count"] == len(listed) == 164 - 115
    # Every listed row is not fresh, every not-fresh row is listed, and the
    # most severe come first.
    assert all(row["staleness"] != "fresh" for row in listed)
    assert {row["mnemonic"] for row in listed} == {
        row["mnemonic"] for row in rows if row["staleness"] != "fresh"
    }
    assert [row["staleness"] for row in listed] == (
        ["dead"] * 2 + ["stale"] * 7 + ["unknown"] * 15 + ["aging"] * 25
    )
    for word, count in payload["staleness_counts"].items():
        if word != "fresh":
            assert sum(row["staleness"] == word for row in listed) == count
    # Each listed row keeps its source, clocks, state, reason and restriction.
    served = {row["mnemonic"]: row for row in rows}
    for row in listed:
        original = served[row["mnemonic"]]
        for key in ("source", "label", "availability", "asof", "fetched_at", "age_days",
                    "freshness_grace_days", "freshness_basis", "history_export_allowed",
                    "history_export_restriction"):
            assert (key in row) is (key in original), (row["mnemonic"], key)
            assert row.get(key) == original.get(key), (row["mnemonic"], key)
        # Hashes, dimensions, URLs and terms stay in the full selection.
        assert not {"raw_capture_sha256", "publisher_dimensions", "source_url",
                    "terms_url"} & set(row)
    # Rights: every restricted source is named, whether or not it is fresh.
    assert payload["history_export_withheld"] == [
        f"{row['source']}:{row['mnemonic']}" for row in rows
        if row.get("history_export_allowed") is False
    ]
    assert len(payload["history_export_withheld"]) == 21


def test_faults_stay_collection_failures_and_the_reading_says_so(serve):
    rows = _live_shaped_rows()
    serve(_board(rows))
    calm_transport = _call()["result"]["structuredContent"]
    # The live case: no collection fault, yet stale and dead sources. The
    # reading must not claim an empty faults list means current data.
    assert calm_transport["faults"] == [] and calm_transport["fault_count"] == 0
    assert calm_transport["staleness_counts"]["stale"] == 7
    reading = calm_transport["reading"]
    assert "stale or unreachable" not in reading
    assert "faults lists collection failures only" in reading
    assert "An empty faults list means collection completed, not that the data are fresh" in reading
    assert "detail full adds every provenance row" in reading
    assert not any(dash in reading for dash in (chr(0x2013), chr(0x2014)))

    fault = {"source": "synthetic_source", "status": "FAILED",
             "category": "upstream_unavailable", "detail": "Synthetic: the upstream failed."}
    serve(_board(rows, faults=[fault]))
    faulted = _call()["result"]["structuredContent"]
    assert faulted["fault_count"] == len(faulted["faults"]) == 1
    # A fault does not change any source's freshness.
    assert faulted["staleness_counts"] == calm_transport["staleness_counts"]
    assert faulted["not_fresh"] == calm_transport["not_fresh"]


def test_gaps_never_read_as_fresh(serve):
    fresh = _original(1, "fresh", 1)
    no_word = {**_original(2, "fresh", 1), "staleness": None}
    unavailable = {**_original(3, "fresh", None), "availability": "unavailable",
                   "unavailable_reason": "not_in_completed_source_snapshot"}
    refused = {**_original(4, "stale", 9), "stale_reason": "official source refuses "
               "automated access (HTTP 403 challenge); last good observation retained",
               "access_refusal": {"status": 403, "challenge": True,
                                  "refused_at": "2026-12-01T05:00:00+00:00"}}
    serve(_board([fresh, no_word, unavailable, refused]))
    payload = _call()["result"]["structuredContent"]

    assert payload["staleness_counts"] == {"fresh": 2, "stale": 1, "unknown": 1}
    assert payload["availability_counts"] == {"available": 3, "unavailable": 1}
    listed = {row["mnemonic"]: row for row in payload["not_fresh"]}
    assert set(listed) == {"SYN_ORIGINAL_2", "SYN_ORIGINAL_3", "SYN_ORIGINAL_4"}
    assert listed["SYN_ORIGINAL_2"]["staleness"] == "unknown"
    assert listed["SYN_ORIGINAL_3"]["unavailable_reason"] == "not_in_completed_source_snapshot"
    assert listed["SYN_ORIGINAL_4"]["access_refusal"]["status"] == 403
    assert payload["not_fresh"][0]["mnemonic"] == "SYN_ORIGINAL_3"  # no observation first


def test_a_wide_outage_stays_bounded_and_fully_counted(serve):
    rows = [_original(index, "stale", 30, basis=CP_BASIS) for index in range(140)]
    rows += [_fred(index, "dead", 400) for index in range(24)]
    serve(_board(rows))
    response = _call()
    payload = response["result"]["structuredContent"]

    assert _wire_bytes(response) < WIRE_LIMIT_BYTES
    assert payload["not_fresh_truncated"] is True
    assert payload["not_fresh_count"] == payload["source_count"] == 164
    assert payload["staleness_counts"] == {"dead": 24, "stale": 140}
    listed = payload["not_fresh"]
    assert 0 < len(listed) < 164
    assert [row["staleness"] for row in listed[:24]] == ["dead"] * 24
    assert _call({"detail": "full"})["result"]["structuredContent"]["provenance"] == rows


@pytest.mark.parametrize("detail", ["everything", "", 7, None, ["full"]])
def test_detail_is_a_bounded_selector(serve, detail):
    serve(_board(_live_shaped_rows()))
    response = _call({"detail": detail})
    assert response["error"]["code"] == mcp.INVALID_PARAMS
    assert "result" not in response


def test_the_descriptor_offers_the_selector_with_summary_as_default():
    tool = next(tool for tool in mcp.dispatch(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, public=True)["result"]["tools"]
        if tool["name"] == "data_health")
    detail = tool["inputSchema"]["properties"]["detail"]
    assert detail["enum"] == ["summary", "full"] and detail["default"] == "summary"
    assert tool["inputSchema"]["additionalProperties"] is False
    assert tool["inputSchema"].get("required", []) == []
