"""seiche.notary — a tamper-evident, Bitcoin-anchorable ledger of the record.

The whole business is "trust in the record". This turns that from a claim into
proof. Every as-published PIT reading is committed here in two layers:

  1. A hash chain (stdlib only). Each reading is canonicalised, SHA-256'd, and
     chained to the one before it, so the ledger is append-only and
     tamper-evident: anyone who kept an old copy can prove no past call was
     altered, reordered, or deleted. This layer always runs, needs no network,
     and is what the pull cycle writes on every snapshot.

  2. A Bitcoin anchor (OpenTimestamps). Each digest is handed to the public
     calendars, which answer with a receipt at once and, some hours later, with
     the rest of the way into a Bitcoin block. With both, even a fresh observer
     with no prior copy can prove a reading existed by a given block time. The
     receipt alone proves it only while the calendars stay online, so `tend()`
     does both and `proofs()` says how far each reaches. No extra library is
     needed. Sending digests out is a choice: SEICHE_NOTARY_ANCHOR=1.

A competitor can clone the code in a weekend. They cannot clone a Bitcoin-
anchored, honest record that started years earlier. Time is the moat; this makes
it provable.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sqlite3
import time
from datetime import datetime, timezone

from seiche.config import DB_PATH

logger = logging.getLogger("seiche.notary")

# The chain's root. Every first commitment links to this constant, so the whole
# chain is anchored to a fixed, published starting point.
GENESIS = "seiche-notary-genesis-v1"

# Public OpenTimestamps calendars (Bitcoin-anchored, free, aggregated).
CALENDARS = (
    "https://alice.btc.calendar.opentimestamps.org",
    "https://bob.btc.calendar.opentimestamps.org",
    "https://finney.calendar.eternitywall.com",
)

# How an .ots file begins: magic, version 1, "the hash is SHA-256". The digest follows, then the
# tree of operations that leads from it to its attestations.
_OTS_HEAD = b"\x00OpenTimestamps\x00\x00Proof\x00\xbf\x89\xe2\xe8\x84\xe8\x92\x94\x01\x08"
_OTS_BITCOIN = bytes.fromhex("0588960d73d71901")   # the mark of an entry in a Bitcoin block
_ASK_AGAIN_S = 3 * 3600                             # calendars need hours to reach a block
_asked: dict[int, float] = {}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def canonical_digest(record: dict) -> str:
    """Deterministic SHA-256 of a reading. Key order and whitespace are fixed so
    the same reading always hashes the same, on any machine, forever."""
    blob = json.dumps(record, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def chain_hash(prev_hash: str, record_sha256: str, utc: str, pit_date: str) -> str:
    """One link. Binding prev_hash in is what makes the past immutable: change
    any earlier link and every later chain_hash no longer reproduces."""
    payload = f"{prev_hash}|{record_sha256}|{utc}|{pit_date}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=5.0)
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute(
        """CREATE TABLE IF NOT EXISTS notary_log (
               seq           INTEGER PRIMARY KEY AUTOINCREMENT,
               utc           TEXT NOT NULL,
               pit_date      TEXT NOT NULL,
               record_sha256 TEXT NOT NULL UNIQUE,
               prev_hash     TEXT NOT NULL,
               chain_hash    TEXT NOT NULL,
               ots           BLOB
           )"""
    )
    return conn


def head(conn: sqlite3.Connection | None = None) -> str:
    """The current tip of the chain (GENESIS if empty). Publish this anywhere
    (a tweet, a commit) and you have externally timestamped the whole prefix."""
    own = conn is None
    conn = conn or _conn()
    try:
        row = conn.execute(
            "SELECT chain_hash FROM notary_log ORDER BY seq DESC LIMIT 1"
        ).fetchone()
    finally:
        if own:
            conn.close()
    return row[0] if row else GENESIS


def commit(pit_date: str, record: dict) -> dict:
    """Append one reading to the chain. Idempotent on content: re-committing an
    identical reading (the pull cycle rewrites intraday) is a no-op, while any
    changed reading appends a new link — so the ledger honestly records every
    distinct state the published record ever held."""
    digest = canonical_digest(record)
    conn = _conn()
    try:
        existing = conn.execute(
            "SELECT seq, utc, prev_hash, chain_hash FROM notary_log WHERE record_sha256=?",
            (digest,),
        ).fetchone()
        if existing:
            return {"seq": existing[0], "utc": existing[1], "pit_date": pit_date,
                    "record_sha256": digest, "prev_hash": existing[2],
                    "chain_hash": existing[3], "new": False}
        prev = head(conn)
        utc = _now_iso()
        ch = chain_hash(prev, digest, utc, pit_date)
        cur = conn.execute(
            "INSERT INTO notary_log (utc, pit_date, record_sha256, prev_hash, chain_hash) "
            "VALUES (?,?,?,?,?)",
            (utc, pit_date, digest, prev, ch),
        )
        conn.commit()
        return {"seq": cur.lastrowid, "utc": utc, "pit_date": pit_date,
                "record_sha256": digest, "prev_hash": prev, "chain_hash": ch, "new": True}
    finally:
        conn.close()


def entries(limit: int = 500) -> list[dict]:
    conn = _conn()
    try:
        rows = conn.execute(
            "SELECT seq, utc, pit_date, record_sha256, prev_hash, chain_hash, "
            "(ots IS NOT NULL), coalesce(instr(ots, ?), 0) FROM notary_log ORDER BY seq DESC LIMIT ?",
            (_OTS_BITCOIN, limit),
        ).fetchall()
    finally:
        conn.close()
    return [
        {"seq": r[0], "utc": r[1], "pit_date": r[2], "record_sha256": r[3],
         "prev_hash": r[4], "chain_hash": r[5], "anchored": bool(r[6]),
         "proof": "bitcoin" if r[7] else "receipt" if r[6] else "none"}
        for r in rows
    ]


def verify_chain() -> dict:
    """Recompute every link from GENESIS. Returns ok=False and the first seq that
    breaks if anyone tampered with a past reading, timestamp, or ordering."""
    conn = _conn()
    try:
        rows = conn.execute(
            "SELECT seq, utc, pit_date, record_sha256, prev_hash, chain_hash "
            "FROM notary_log ORDER BY seq ASC"
        ).fetchall()
    finally:
        conn.close()
    prev = GENESIS
    for seq, utc, pit_date, digest, prev_hash, ch in rows:
        if prev_hash != prev:
            return {"ok": False, "n": len(rows), "break_at": seq, "reason": "prev_hash mismatch"}
        if chain_hash(prev_hash, digest, utc, pit_date) != ch:
            return {"ok": False, "n": len(rows), "break_at": seq, "reason": "chain_hash mismatch"}
        prev = ch
    return {"ok": True, "n": len(rows), "head": prev}


# ---------------------------------------------------------------------------
# Bitcoin anchoring via OpenTimestamps (optional dependency).
# ---------------------------------------------------------------------------


def ots_available() -> bool:
    try:
        import opentimestamps  # noqa: F401
        return True
    except Exception:
        return False


def anchoring_on() -> bool:
    """Whether digests may leave this machine: SEICHE_NOTARY_ANCHOR=1 or 0. Unset, the choice is
    the old one: somebody installed the extra library on purpose."""
    choice = os.getenv("SEICHE_NOTARY_ANCHOR", "").strip()
    return choice == "1" if choice else ots_available()


def _varbytes(body: bytes) -> bytes:
    size, out = len(body), bytearray()
    while size > 0x7F:
        out.append(size & 0x7F | 0x80)
        size >>= 7
    return bytes(out) + bytes([size]) + body


def _tree(proof: bytes, digest: bytes) -> bytes:
    head = _OTS_HEAD + digest
    if not proof.startswith(head):
        raise ValueError("the stored proof is not about this reading")
    return proof[len(head):]


def _hand_over(digest: bytes, client) -> bytes | None:
    """Give one digest to every calendar and write their receipts into one .ots file. None when no
    calendar answers. An answer that does not start at this digest, or that belongs to another
    calendar, is dropped."""
    from seiche import attest

    receipts = []
    for calendar in CALENDARS:
        try:
            status, answer = attest._calendar_request(
                client, "POST", f"{calendar}/digest", content=digest,
                headers={"Accept": "application/vnd.opentimestamps.v1",
                         "Content-Type": "application/x-www-form-urlencoded"})
            if status != 200:
                raise ValueError(f"status {status}")
            found = attest.parse_ots_fragment(digest, answer)
            if answer[0] == attest._OTS_FORK or not any(
                    leaf["kind"] == "pending" and leaf["uri"].rstrip("/") == calendar for leaf in found):
                raise ValueError("not a receipt of this calendar")
            receipts.append(answer)
        except Exception as exc:  # noqa: BLE001 (one calendar is enough, and the next cycle asks again)
            logger.warning("notary: calendar %s gave no receipt: %s", calendar, exc)
    if not receipts:
        return None
    proof = _OTS_HEAD + digest + b"".join(b"\xff" + one for one in receipts[:-1]) + receipts[-1]
    attest.parse_ots_fragment(digest, _tree(proof, digest))
    return proof


def _complete(proof: bytes, digest: bytes, client) -> bytes:
    """Ask each calendar for the way from its receipt into a Bitcoin block and put it beside the
    receipt. Nothing stored is taken away, and the whole file must still read from the reading to
    every end; otherwise it stays as it was."""
    from seiche import attest

    for leaf in attest.parse_ots_fragment(digest, _tree(proof, digest)):
        if leaf["kind"] != "pending" or leaf["uri"].rstrip("/") not in CALENDARS:
            continue
        try:
            receipt = b"\x00" + attest._OTS_TAG_PENDING + _varbytes(_varbytes(leaf["uri"].encode("ascii")))
            if proof.count(receipt) != 1:
                raise ValueError("its receipt does not stand in the file exactly once")
            status, way = attest._calendar_request(
                client, "GET", f"{leaf['uri'].rstrip('/')}/timestamp/{leaf['commitment']}")
            if status != 200:
                continue                                  # not in a block yet
            ends = attest.parse_ots_fragment(bytes.fromhex(leaf["commitment"]), way)
            if not any(end["kind"] == "bitcoin" for end in ends):
                continue
            grown = proof.replace(receipt, b"\xff" + receipt + way)
            before = attest.parse_ots_fragment(digest, _tree(proof, digest))
            after = attest.parse_ots_fragment(digest, _tree(grown, digest))
            if len(after) != len(before) + len(ends) or any(end not in after for end in [*before, *ends]):
                raise ValueError("the longer file does not read as it should")
            proof = grown
        except Exception as exc:  # noqa: BLE001 (the receipt stays and is asked again later)
            logger.warning("notary: %s could not complete a receipt: %s", leaf["uri"], exc)
    return proof


def tend(limit: int = 20, seconds: float = 45.0, client=None) -> dict:
    """Hand over what no calendar has seen, then complete the receipts that are old enough, both
    oldest first and both within `seconds`. Meant for a loop beside the board: commit() stays local
    and instant, the network lives here. A gap closes by itself over the following cycles."""
    if not anchoring_on():
        return {"ok": False, "anchored": 0, "completed": 0, "pending_seen": 0,
                "reason": "handing digests to the calendars is off: set SEICHE_NOTARY_ANCHOR=1 "
                          "(or install opentimestamps, as before)"}
    from seiche import attest

    own = client is None
    client = client if client is not None else attest._default_client()
    stop, handed, completed = time.monotonic() + seconds, 0, 0
    conn = _conn()
    try:
        fresh = conn.execute(
            "SELECT seq, record_sha256 FROM notary_log WHERE ots IS NULL ORDER BY seq LIMIT ?", (limit,)
        ).fetchall()
        for seq, digest in fresh:
            if time.monotonic() > stop:
                break
            proof = _hand_over(bytes.fromhex(digest), client)
            if proof is None:
                break                                      # nobody answers: the next cycle asks again
            with conn:
                conn.execute("UPDATE notary_log SET ots=? WHERE seq=? AND ots IS NULL", (proof, seq))
            _asked[seq] = time.monotonic()
            handed += 1
        due = [seq for (seq,) in conn.execute(
            "SELECT seq FROM notary_log WHERE ots IS NOT NULL AND instr(ots, ?) = 0 ORDER BY seq", (_OTS_BITCOIN,))
            if time.monotonic() - _asked.get(seq, float("-inf")) > _ASK_AGAIN_S]
        for seq in due[:limit]:
            if time.monotonic() > stop:
                break
            digest, proof = conn.execute("SELECT record_sha256, ots FROM notary_log WHERE seq=?", (seq,)).fetchone()
            _asked[seq] = time.monotonic()
            try:
                grown = _complete(proof, bytes.fromhex(digest), client)
            except ValueError as exc:
                logger.warning("notary: the stored proof of entry %s does not read: %s", seq, exc)
                continue
            if grown != proof:
                with conn:
                    conn.execute("UPDATE notary_log SET ots=? WHERE seq=? AND ots=?", (grown, seq, proof))
                completed += 1
    finally:
        conn.close()
        if own:
            client.close()
    return {"ok": True, "anchored": handed, "completed": completed, "pending_seen": len(fresh)}


def stamp_pending(limit: int = 200) -> dict:
    """The same by hand, for the CLI and `seiche pull`."""
    return tend(limit=limit, seconds=600.0)


def proofs() -> dict:
    """How far the outside proofs reach, counted from the stored files: sealed here, handed to a
    calendar, led into a Bitcoin block, and since when readings wait for their first receipt."""
    conn = _conn()
    try:
        sealed, handed, led, since = conn.execute(
            "SELECT count(*), count(ots), coalesce(sum(instr(ots, ?) > 0), 0), "
            "min(CASE WHEN ots IS NULL THEN utc END) FROM notary_log", (_OTS_BITCOIN,)).fetchone()
    finally:
        conn.close()
    return {"sealed": sealed, "handed_over": handed, "in_bitcoin": led,
            "waiting": sealed - handed, "waiting_since": since}


def proof_for(record_sha256: str) -> bytes | None:
    """The raw .ots proof for a digest, for `ots verify`."""
    conn = _conn()
    try:
        row = conn.execute(
            "SELECT ots FROM notary_log WHERE record_sha256=?", (record_sha256,)
        ).fetchone()
    finally:
        conn.close()
    return row[0] if row and row[0] is not None else None
