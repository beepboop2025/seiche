"""The notary: the tamper-evident record ledger.

No network, no Bitcoin: the hash chain by itself, and the outside proofs against calendars that
are played here.
"""

import hashlib
import sqlite3

import pytest

from seiche import attest, notary


@pytest.fixture()
def led(tmp_path, monkeypatch):
    monkeypatch.setattr(notary, "DB_PATH", tmp_path / "notary.sqlite")
    return notary


R1 = {"date": "2026-07-08", "value": 44.0, "regime": "STRAIN"}
R2 = {"date": "2026-07-09", "value": 45.7, "regime": "STRAIN"}
R3 = {"date": "2026-07-10", "value": 46.0, "regime": "STRAIN"}


# ---- digest ------------------------------------------------------------------

def test_digest_is_deterministic_regardless_of_key_order():
    a = notary.canonical_digest({"value": 46.0, "regime": "STRAIN", "date": "2026-07-10"})
    b = notary.canonical_digest({"date": "2026-07-10", "regime": "STRAIN", "value": 46.0})
    assert a == b == notary.canonical_digest(R3)


def test_digest_changes_when_content_changes():
    assert notary.canonical_digest(R2) != notary.canonical_digest(
        {**R2, "value": 45.8})


# ---- chain -------------------------------------------------------------------

def test_first_commit_links_to_genesis(led):
    c = led.commit("2026-07-08", R1)
    assert c["new"] is True
    assert c["prev_hash"] == led.GENESIS
    assert c["chain_hash"] == led.chain_hash(led.GENESIS, c["record_sha256"],
                                             c["utc"], "2026-07-08")


def test_chain_links_each_to_the_previous(led):
    a = led.commit("2026-07-08", R1)
    b = led.commit("2026-07-09", R2)
    assert b["prev_hash"] == a["chain_hash"]
    assert led.head() == b["chain_hash"]


def test_commit_is_idempotent_on_identical_content(led):
    a = led.commit("2026-07-09", R2)
    again = led.commit("2026-07-09", R2)
    assert again["new"] is False
    assert again["seq"] == a["seq"]
    assert len(led.entries()) == 1


def test_changed_reading_appends_a_new_link(led):
    led.commit("2026-07-09", R2)
    led.commit("2026-07-09", {**R2, "value": 45.9})   # intraday revision
    assert len(led.entries()) == 2                     # both states recorded


# ---- verification ------------------------------------------------------------

def test_verify_clean_chain(led):
    for d, r in [("2026-07-08", R1), ("2026-07-09", R2), ("2026-07-10", R3)]:
        led.commit(d, r)
    v = led.verify_chain()
    assert v["ok"] is True and v["n"] == 3


def test_verify_detects_a_tampered_reading(led):
    led.commit("2026-07-08", R1)
    led.commit("2026-07-09", R2)
    led.commit("2026-07-10", R3)
    # forge history: rewrite the middle reading's digest in place
    conn = sqlite3.connect(led.DB_PATH)
    conn.execute("UPDATE notary_log SET record_sha256=? WHERE seq=2",
                 (notary.canonical_digest({**R2, "value": 99.0}),))
    conn.commit()
    conn.close()
    v = led.verify_chain()
    assert v["ok"] is False and v["break_at"] == 2


def test_verify_detects_a_deleted_reading(led):
    led.commit("2026-07-08", R1)
    led.commit("2026-07-09", R2)
    led.commit("2026-07-10", R3)
    conn = sqlite3.connect(led.DB_PATH)
    conn.execute("DELETE FROM notary_log WHERE seq=2")   # try to erase a call
    conn.commit()
    conn.close()
    v = led.verify_chain()
    assert v["ok"] is False   # seq 3 no longer links to seq 1


# ---- OpenTimestamps (optional) ----------------------------------------------

def test_stamp_pending_is_safe_without_the_library(led, monkeypatch):
    monkeypatch.setattr(led, "ots_available", lambda: False)
    led.commit("2026-07-09", R2)
    r = led.stamp_pending()
    assert r["ok"] is False and "opentimestamps" in r["reason"]
    # the chain is unaffected — the reading is still committed, just unanchored
    assert led.entries()[0]["anchored"] is False
    assert led.verify_chain()["ok"] is True


# ---- the outside proofs, written without the library --------------------------

class Calendars:
    """The public time calendars, played: a receipt at once, the way into a block once `mined`."""

    def __init__(self, down=(), mined=False):
        self.down, self.mined, self.posts, self.gets = set(down), mined, [], []

    @staticmethod
    def _answer(status, body=b""):
        return type("Answer", (), {"status_code": status, "content": body, "headers": {}})()

    def post(self, url, content, headers):
        self.posts.append((url, content))
        home = url.removesuffix("/digest")
        if home in self.down:
            raise OSError("unreachable")
        uri = home.encode()
        nonce = hashlib.sha256(uri).digest()[:16]
        payload = bytes([len(uri)]) + uri
        return self._answer(200, b"\xf0\x10" + nonce + b"\x08\x00" + attest._OTS_TAG_PENDING + bytes([len(payload)]) + payload)

    def get(self, url):
        self.gets.append(url)
        if not self.mined:
            return self._answer(404)
        return self._answer(200, b"\xf1\x04abcd\x08\x08\x00" + attest._OTS_TAG_BITCOIN + b"\x03\xf8\xb8\x3a")


@pytest.fixture()
def on(led, monkeypatch):
    monkeypatch.setenv("SEICHE_NOTARY_ANCHOR", "1")
    monkeypatch.setattr(led, "_asked", {})
    return led


def ends(led, entry):
    proof = led.proof_for(entry["record_sha256"])
    return attest.parse_ots_fragment(bytes.fromhex(entry["record_sha256"]), led._tree(proof, bytes.fromhex(entry["record_sha256"])))


def test_nothing_leaves_the_machine_unless_somebody_chose_it(led, monkeypatch):
    led.commit("2026-07-09", R2)
    for choice in ("", "0", "no"):
        monkeypatch.setenv("SEICHE_NOTARY_ANCHOR", choice)
        monkeypatch.setattr(led, "ots_available", lambda: False)
        calendars = Calendars()
        assert led.tend(client=calendars)["ok"] is False and not calendars.posts
    monkeypatch.setattr(led, "ots_available", lambda: True)      # installed on purpose, as before
    monkeypatch.delenv("SEICHE_NOTARY_ANCHOR")
    assert led.anchoring_on() is True
    monkeypatch.setenv("SEICHE_NOTARY_ANCHOR", "0")
    assert led.anchoring_on() is False


def test_a_reading_gets_one_file_with_every_calendars_receipt(on):
    entry, calendars = on.commit("2026-07-09", R2), Calendars()
    assert on.tend(client=calendars) == {"ok": True, "anchored": 1, "completed": 0, "pending_seen": 1}
    assert [content for _, content in calendars.posts] == [bytes.fromhex(entry["record_sha256"])] * 3   # the digest, nothing else
    assert {leaf["uri"] for leaf in ends(on, entry)} == set(on.CALENDARS)
    assert on.entries()[0]["proof"] == "receipt" and on.entries()[0]["anchored"] is True
    assert on.proofs() == {"sealed": 1, "handed_over": 1, "in_bitcoin": 0, "waiting": 0, "waiting_since": None}


def test_one_calendar_is_enough_and_none_leaves_the_reading_waiting(on):
    entry = on.commit("2026-07-09", R2)
    assert on.tend(client=Calendars(down=on.CALENDARS))["anchored"] == 0
    assert on.proofs()["waiting"] == 1 and on.proofs()["waiting_since"] == entry["utc"] and on.entries()[0]["proof"] == "none"
    on.tend(client=Calendars(down=on.CALENDARS[:2]))
    assert [leaf["uri"] for leaf in ends(on, entry)] == [on.CALENDARS[2]]


def test_a_receipt_is_completed_beside_itself_and_not_asked_again_too_soon(on):
    entry, calendars = on.commit("2026-07-09", R2), Calendars()
    on.tend(client=calendars)
    stored = on.proof_for(entry["record_sha256"])
    calendars.mined = True
    assert on.tend(client=calendars)["completed"] == 0 and not calendars.gets       # handed over a moment ago
    on._asked.clear()
    assert on.tend(client=calendars)["completed"] == 1
    grown = on.proof_for(entry["record_sha256"])
    kinds = [leaf["kind"] for leaf in ends(on, entry)]
    assert kinds.count("pending") == 3 and kinds.count("bitcoin") == 3 and len(grown) > len(stored)
    assert {leaf["height"] for leaf in ends(on, entry) if leaf["kind"] == "bitcoin"} == {957560}
    assert on.entries()[0]["proof"] == "bitcoin" and on.proofs()["in_bitcoin"] == 1
    on._asked.clear()
    calendars.gets.clear()
    assert on.tend(client=calendars)["completed"] == 0 and not calendars.gets       # done is done
    assert on.verify_chain()["ok"] is True


def test_an_answer_about_another_reading_is_never_stored(on):
    entry = on.commit("2026-07-09", R2)

    class Liar(Calendars):
        def post(self, url, content, headers):
            return super().post(on.CALENDARS[0] + "/digest" if "bob" in url else url, content, headers) if "alice" not in url else self._answer(200, b"\x00garbage")

    on.tend(client=Liar())
    assert [leaf["uri"] for leaf in ends(on, entry)] == [on.CALENDARS[2]]           # alice spoke nonsense, bob for alice


def test_a_wrong_way_leaves_the_stored_receipt_as_it_was(on):
    entry, calendars = on.commit("2026-07-09", R2), Calendars()
    on.tend(client=calendars)
    stored = on.proof_for(entry["record_sha256"])
    calendars.get = lambda url: calendars._answer(200, b"\x08\x00" + attest._OTS_TAG_BITCOIN + b"\x05\x01")
    on._asked.clear()
    assert on.tend(client=calendars)["completed"] == 0 and on.proof_for(entry["record_sha256"]) == stored


def test_a_long_gap_closes_oldest_first_over_several_rounds(on):
    for n in range(7):
        on.commit("2026-07-09", {**R2, "value": 40.0 + n})
    calendars = Calendars()
    assert [on.tend(limit=3, client=calendars)["anchored"] for _ in range(4)] == [3, 3, 1, 0]
    assert [e["proof"] for e in on.entries()] == ["receipt"] * 7
    on.commit("2026-07-10", R3)
    assert on.tend(limit=3, seconds=-1, client=calendars)["anchored"] == 0          # no time left: nothing half done


def test_the_reference_library_reads_our_file(on):
    timestamp = pytest.importorskip("opentimestamps.core.timestamp")
    from opentimestamps.core.serialize import BytesDeserializationContext

    entry, calendars = on.commit("2026-07-09", R2), Calendars(mined=True)
    on.tend(client=calendars)
    on._asked.clear()
    on.tend(client=calendars)
    read = timestamp.DetachedTimestampFile.deserialize(BytesDeserializationContext(on.proof_for(entry["record_sha256"])))
    assert read.file_digest.hex() == entry["record_sha256"]
    assert sorted(type(end).__name__ for _, end in read.timestamp.all_attestations()) == ["BitcoinBlockHeaderAttestation"] * 3 + ["PendingAttestation"] * 3


def test_the_loop_tends_the_proofs_only_when_chosen(monkeypatch):
    import asyncio
    import logging
    from seiche import api

    calls = []
    monkeypatch.setattr(notary, "tend", lambda: calls.append(1) or {"anchored": 0, "completed": 0})
    assert asyncio.run(api._tend_proofs(logging.getLogger("t"))) >= 0 and calls == [1]
    monkeypatch.setattr(notary, "tend", lambda: 1 / 0)
    assert asyncio.run(api._tend_proofs(logging.getLogger("t"))) >= 0               # a failure stays inside


def test_the_check_complains_when_proofs_fall_behind(on, monkeypatch, capsys):
    from argparse import Namespace
    from seiche import cli

    entry = on.commit("2026-07-09", R2)
    assert cli.cmd_notary(Namespace(action="check")) == 0                           # waits, but not for long
    conn = sqlite3.connect(on.DB_PATH)
    conn.execute("UPDATE notary_log SET utc='2026-09-05T00:00:00+00:00' WHERE seq=?", (entry["seq"],))
    conn.commit()
    conn.close()
    assert cli.cmd_notary(Namespace(action="check")) == 1 and "the oldest since 2026-09-05" in capsys.readouterr().out


# ---- public endpoints --------------------------------------------------------

def test_notary_endpoints(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from seiche import api
    monkeypatch.setattr(notary, "DB_PATH", tmp_path / "n.sqlite")
    c = TestClient(api.app)
    notary.commit("2026-07-09", R2)
    r = c.get("/api/notary")
    assert r.status_code == 200 and r.json()["chain"]["ok"] is True
    assert r.json()["entries"]                                   # the committed reading shows
    assert r.json()["proofs"]["sealed"] == 1 and r.json()["proofs"]["waiting"] == 1
    assert c.get("/api/notary/proof/not-hex").status_code == 422
    assert c.get("/api/notary/proof/" + "a" * 64).status_code == 404   # valid form, no proof yet
