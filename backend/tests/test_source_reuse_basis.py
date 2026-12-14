"""Source-use decisions state their reuse basis in neutral words.

The public rights output once quoted an informal line from the owner as the
basis for reuse. These tests keep that line out of every public surface and
check that each decision says, in plain words, that the reuse basis is
pending a written licence or terms review, without claiming any licence.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from seiche import mcp_server, public_rights, source_decisions
from seiche.sources.substitutes import registry as substitutes

INFORMAL_LINE = "go with them all just make sure everything starts working"
PACKAGE = Path(source_decisions.__file__).resolve().parent
ROOT = PACKAGE.parents[1]


@pytest.fixture
def custom_registry(tmp_path, monkeypatch):
    """Point the registry at a temporary file and reset its cache around the test."""

    def write(rows: list[dict]) -> None:
        path = tmp_path / "source_decisions.json"
        path.write_text(json.dumps({"schema": source_decisions.SCHEMA, "decisions": rows}), encoding="utf-8")
        monkeypatch.setattr(source_decisions, "REGISTRY_PATH", path)
        source_decisions.registry.cache_clear()

    yield write
    source_decisions.registry.cache_clear()


def _row(**overrides) -> dict:
    row = {
        "id": "seiche.source-use.test",
        "decided_on": "2026-11-08",
        "decided_by": "owner",
        "reuse_basis": source_decisions.REUSE_BASIS_PENDING,
        "reuse_basis_status": "pending_written_review",
        "decision": "Test series may be served.",
        "redistribution_status": "allowed",
        "sources": ["test_source"],
        "series": ["TEST"],
        "terms_urls": ["https://example.org/terms"],
    }
    row.update(overrides)
    return {key: value for key, value in row.items() if value is not None}


def test_pending_wording_is_neutral_and_claims_no_licence():
    text = source_decisions.REUSE_BASIS_PENDING
    assert text.startswith("Pending a written licence or terms review.")
    assert "does not claim, a licence" in text
    lowered = text.lower()
    for claim in ("licensed under", "has granted", "grants seiche", "permission was given"):
        assert claim not in lowered
    assert chr(0x2013) not in text and chr(0x2014) not in text


def test_every_shipped_decision_states_the_pending_basis():
    rows = source_decisions.registry()["decisions"]
    assert len(rows) == 4
    for row in rows:
        assert row["reuse_basis"] == source_decisions.REUSE_BASIS_PENDING
        assert row["reuse_basis_status"] == "pending_written_review"
        assert "owner_words" not in row
        summary = source_decisions.summary(row["id"])
        assert summary["reuse_basis"] == source_decisions.REUSE_BASIS_PENDING
        assert summary["reuse_basis_status"] == "pending_written_review"


def test_summary_never_carries_an_informal_quote(custom_registry):
    custom_registry([_row(owner_words=INFORMAL_LINE, approval_text=INFORMAL_LINE)])
    summary = source_decisions.summary("seiche.source-use.test")
    assert summary is not None and source_decisions.allows("seiche.source-use.test")
    assert set(summary) == {
        "id", "decided_on", "decided_by", "decision", "reuse_basis",
        "reuse_basis_status", "redistribution_status", "terms_urls",
    }
    assert INFORMAL_LINE not in json.dumps(summary)


@pytest.mark.parametrize("overrides", [
    {"reuse_basis": None},
    {"reuse_basis": ""},
    {"reuse_basis_status": None},
    {"reuse_basis_status": "licensed"},
])
def test_a_decision_without_a_recognised_reuse_basis_closes(custom_registry, overrides):
    custom_registry([_row(**overrides)])
    assert source_decisions.registry()["decisions"] == []
    assert source_decisions.summary("seiche.source-use.test") is None
    assert not source_decisions.allows("seiche.source-use.test")


def test_source_rights_status_states_the_pending_basis():
    handler = mcp_server.TOOLS["source_rights_status"][3]
    for payload in (public_rights.rights_status(), handler({}, True)):
        text = json.dumps(payload)
        assert INFORMAL_LINE not in text and "owner_words" not in text
        assert payload["decisions"]
        for row in payload["decisions"]:
            assert row["reuse_basis"] == source_decisions.REUSE_BASIS_PENDING
            assert row["reuse_basis_status"] == "pending_written_review"


def test_substitutes_registry_approval_is_neutral():
    approval = substitutes.APPROVAL
    assert "approval_text" not in approval
    assert approval["reuse_basis"] == source_decisions.REUSE_BASIS_PENDING
    assert approval["reuse_basis_status"] == "pending_written_review"
    document = json.loads((ROOT / substitutes.DOCUMENT_PATH).read_text(encoding="utf-8"))
    assert document["approval"] == approval


def test_the_informal_line_is_gone_from_the_package_and_rights_docs():
    paths = [path for path in PACKAGE.rglob("*") if path.suffix in {".py", ".json", ".md", ".txt"}]
    paths += list((ROOT / "docs" / "rights").glob("*"))
    offenders = [
        str(path.relative_to(ROOT)) for path in paths
        if path.is_file() and INFORMAL_LINE in path.read_text(encoding="utf-8", errors="ignore")
    ]
    assert offenders == []
