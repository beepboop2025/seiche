/**
 * Notary: check the record yourself.
 *
 * The board hash chains every reading it publishes, and that is worth nothing
 * if nobody can check it. This card puts the machinery on the page: every
 * sealed reading by its day, the whole chain made again in the reader's own
 * browser, and the exact commands that do the same without this page.
 *
 * Three layers, all public and without a login:
 *   1. the notary chain, /api/notary, sha256(prev|digest|utc|pit_date) from a
 *      fixed genesis. Fingerprints only, never the readings.
 *   2. the signed layer, /api/attest/stream/{stream}, Ed25519 over
 *      domain:stream:day:record_hash plus OpenTimestamps proofs that settle
 *      into Bitcoin blocks.
 *   3. the published numbers, seiche.info/data/book_history.json, one record
 *      per day carrying prev_hash = sha256(canonical(prev record) + its own
 *      prev_hash). The only public surface that carries the NUMBERS. While its
 *      sources' rights are under review the file answers with a restriction,
 *      and this card then shows no number and no command that needs one.
 *
 * Which readings have an outside proof of their date is read from the ledger,
 * never claimed: between 5 September and 25 December 2026 none was handed over.
 *
 * The card re-walks layer 1 in the reader's own browser (all four link inputs
 * are strings, so SHA-256 over them is reproducible anywhere). It does NOT
 * attempt layer 3 in the browser: that hash is taken over Python style
 * canonical JSON, where float and escape formatting differ from JSON
 * stringify, and a checker that can produce a false BROKEN is worse than no
 * checker. The command block does it exactly.
 *
 * Nothing is faked. If an endpoint is unreachable the card says which one and
 * still hands the reader the commands, which run without this page.
 */
import { useEffect, useRef, useState } from "react";
import { API_BASE } from "../apiBase";
import { P } from "../palette";
import { Any, fmt, Method } from "../lib";
import LedgerDays, { handedOver } from "./LedgerDays";

const HISTORY_URL = "https://seiche.info/data/book_history.json";
const NOTARY_URL = `${API_BASE}/api/notary?n=20000`;
const ATTEST_URL = `${API_BASE}/api/attest/stream/stress_readings?n=5`;

type Check =
  | { state: "pending" }
  | { state: "off"; why: string }
  | { state: "ok"; n: number; head: string; fromGenesis: boolean }
  | { state: "broken"; at: number };

async function sha256Hex(s: string): Promise<string> {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return Array.from(new Uint8Array(buf)).map((b) => b.toString(16).padStart(2, "0")).join("");
}

/** Re-walk the notary chain in the reader's browser. Same arithmetic as the
 *  published command: no trust in the server's own ok flag. */
async function walkChain(nt: Any): Promise<Check> {
  if (typeof crypto === "undefined" || !crypto.subtle) {
    return { state: "off", why: "this browser exposes no SubtleCrypto here (needs a secure context)" };
  }
  const rows: Any[] = [...(nt.entries ?? [])].reverse();
  if (!rows.length) return { state: "off", why: "the ledger returned no entries" };
  const fromGenesis = rows.length === nt.chain?.n;
  let prev: string = fromGenesis ? nt.genesis : rows[0].prev_hash;
  for (const r of rows) {
    const link = `${r.prev_hash}|${r.record_sha256}|${r.utc}|${r.pit_date}`;
    const h = await sha256Hex(link);
    if (r.prev_hash !== prev || h !== r.chain_hash) return { state: "broken", at: r.seq };
    prev = h;
  }
  return { state: "ok", n: rows.length, head: prev, fromGenesis };
}

function Copy({ text }: { text: string }) {
  const [state, setState] = useState<"idle" | "ok" | "err">("idle");
  const timer = useRef(0);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  return (
    <button
      type="button"
      className="ledger-copy"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setState("ok");
        } catch {
          setState("err");
        }
        window.clearTimeout(timer.current);
        timer.current = window.setTimeout(() => setState("idle"), 1400);
      }}
    >
      {state === "ok" ? "Copied" : state === "err" ? "Copy failed" : "Copy"}
    </button>
  );
}

function Cmd({ label, note, text }: { label: string; note: string; text: string }) {
  return (
    <div style={{ marginTop: 12 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
        <span style={{ fontSize: 13, color: "var(--text)" }}>{label}</span>
        <Copy text={text} />
      </div>
      <div className="dimsmall" style={{ margin: "3px 0 4px" }}>{note}</div>
      <pre
        style={{
          fontFamily: "var(--mono)", fontSize: 12.5, lineHeight: 1.55, margin: 0,
          padding: "10px 12px", background: "var(--panel-2)",
          border: "1px solid var(--panel-edge)", borderRadius: 8,
          overflowX: "auto", color: "var(--text)", whiteSpace: "pre",
        }}
      >
        {text}
      </pre>
    </div>
  );
}

const CMD_NUMBERS = `curl -s ${HISTORY_URL} -o book_history.json
python3 -c '
import json, hashlib
h = json.load(open("book_history.json")); prev = "0" * 64
for r in h:
    assert r["prev_hash"] == prev, "BROKEN at " + r["date"]
    body = json.dumps({k: v for k, v in r.items() if k not in ("prev_hash", "receipt")},
                      sort_keys=True, separators=(",", ":")) + prev
    prev = hashlib.sha256(body.encode()).hexdigest()
print("chain intact:", len(h), "readings,", h[0]["date"], "to", h[-1]["date"], "| head", prev[:16])
'`;

const CMD_CHAIN = `curl -s "https://api.seiche.info/api/notary?n=20000" | python3 -c '
import sys, json, hashlib
d = json.load(sys.stdin); rows = list(reversed(d["entries"])); prev = d["genesis"]
assert len(rows) == d["chain"]["n"], "window shorter than the chain, raise n"
for r in rows:
    link = "%s|%s|%s|%s" % (r["prev_hash"], r["record_sha256"], r["utc"], r["pit_date"])
    h = hashlib.sha256(link.encode()).hexdigest()
    assert r["prev_hash"] == prev and h == r["chain_hash"], "BROKEN at seq %s" % r["seq"]
    prev = h
print("chain OK:", len(rows), "readings,", rows[0]["pit_date"], "to", rows[-1]["pit_date"], "| head", prev[:16])
'`;

const CMD_SIG = `curl -s "https://api.seiche.info/api/attest/stream/stress_readings?n=5" | python3 -c '
import sys, json
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey as K
d = json.load(sys.stdin)
for x in d["days"]:
    s, a = x["signature"], x["anchor"] or {}
    msg = "seiche-pit-v1:%s:%s:%s" % (d["stream"], x["day"], x["record_hash"])
    K.from_public_bytes(bytes.fromhex(s["public_key"])).verify(bytes.fromhex(s["sig"]), msg.encode())
    print("signature OK", x["day"], x["record_hash"][:16], "bitcoin block", a.get("bitcoin_height"))
'`;

const cmdBitcoin = (digest: string) => `curl -s https://api.seiche.info/api/notary/proof/${digest} -o reading.ots
ots upgrade reading.ots
ots info reading.ots | grep BitcoinBlockHeaderAttestation`;

const day10 = (value: Any) => String(value ?? "").slice(0, 10);

export default function Notary() {
  const [hist, setHist] = useState<Any[] | null>(null);
  const [nt, setNt] = useState<Any | null>(null);
  const [at, setAt] = useState<Any | null>(null);
  const [dead, setDead] = useState<string[]>([]);
  const [check, setCheck] = useState<Check>({ state: "pending" });

  useEffect(() => {
    let gone = false;
    const fail = (what: string) => { if (!gone) setDead((d) => (d.includes(what) ? d : [...d, what])); };
    const get = (url: string) =>
      fetch(url, { cache: "no-store" }).then((r) =>
        r.ok ? r.json() : Promise.reject(new Error(`http ${r.status}`)));

    // A restricted file answers with a document that is no list: then there are no numbers to show.
    get(HISTORY_URL).then((j) => { if (!gone && Array.isArray(j) && j.length) setHist(j); }).catch(() => undefined);
    get(NOTARY_URL)
      .then(async (j) => {
        if (gone) return;
        setNt(j);
        try {
          const c = await walkChain(j);
          if (!gone) setCheck(c);
        } catch {
          if (!gone) setCheck({ state: "off", why: "this browser could not make the fingerprints" });
        }
      })
      .catch(() => { fail("the notary chain"); setCheck({ state: "off", why: "the chain could not be fetched" }); });
    get(ATTEST_URL)
      .then((j) => { if (!gone) setAt(j); })
      .catch(() => fail("the signed stream"));
    return () => { gone = true; };
  }, []);

  const headRow = hist ? hist[hist.length - 1] : null;
  const entries: Any[] = nt?.entries ?? [];
  const complete = entries.length > 0 && entries.length === nt?.chain?.n;
  const topEntry = entries[0] ?? null;
  const provenEntry = entries.find(handedOver) ?? null;
  const ver = at?.verification ?? null;
  const lastDay = at?.days?.length ? at.days[at.days.length - 1] : null;

  return (
    <div className="card span12">
      <h2>Notary: check the record yourself</h2>
      <div className="sub">
        Every reading this board publishes is sealed into a chain: each link carries the fingerprint of
        the one before it, so changing an old reading breaks every link after it. A fingerprint can also
        go to public time calendars, which write it into a Bitcoin block. The drawing shows for which
        days that was done.
      </div>

      {dead.length > 0 && (
        <div className="faults">
          Could not reach {dead.join(" and ")} from this page just now, so that part is not drawn.
          The commands below do not depend on this page.
        </div>
      )}

      {complete && <LedgerDays entries={entries} />}

      <div className="kv">
        <div className="item">
          <div className="k">Links</div>
          <div className="v">{nt?.chain?.n != null ? Number(nt.chain.n).toLocaleString("en-US") : fmt(null)}</div>
        </div>
        <div className="item">
          <div className="k">Checked in your browser</div>
          <div className="v" style={{ color: check.state === "ok" ? P.calm : check.state === "broken" ? P.stress : undefined }}>
            {check.state === "pending" && "At work"}
            {check.state === "off" && "Not run"}
            {check.state === "ok" && `${check.n.toLocaleString("en-US")} links hold`}
            {check.state === "broken" && `Broken at link ${check.at}`}
          </div>
        </div>
        <div className="item">
          <div className="k">Newest reading sealed</div>
          <div className="v">{topEntry ? day10(topEntry.pit_date) : fmt(null)}</div>
        </div>
        <div className="item">
          <div className="k">Newest link</div>
          <div className="v" style={{ fontSize: 12, fontFamily: "var(--mono)" }}>
            {nt?.head ? `${nt.head.slice(0, 16)}…` : fmt(null)}
          </div>
        </div>
      </div>
      <div className="dimsmall">
        {check.state === "ok" && (
          <>
            This browser has just made each fingerprint again{check.fromGenesis ? ", from the first link to the last" : " across the links it was served"},
            and did not take the server's word for it. Neither should you: run the command below on your own machine.
          </>
        )}
        {check.state === "broken" && (
          <>Link {check.at} does not reproduce. Do not take the board's word for anything until that is
            explained: run the command below and publish what you find.</>
        )}
        {check.state === "off" && <>Not checked here: {check.why}. The command below is the real check.</>}
        {check.state === "pending" && <>Making every fingerprint again, from the first link to the last.</>}
      </div>

      {entries.length > 0 && (
        <table className="mini ledger-table">
          <caption className="ledger-caption">The newest six links</caption>
          <thead>
            <tr><th>Link</th><th>Reading of</th><th>Sealed (UTC)</th><th>Fingerprint</th><th>Proof outside</th></tr>
          </thead>
          <tbody>
            {entries.slice(0, 6).map((e: Any) => (
              <tr key={e.seq}>
                <td className="num">{e.seq}</td>
                <td className="num">{e.pit_date}</td>
                <td className="num">{String(e.utc).replace("T", " ").slice(0, 19)}</td>
                <td className="num" style={{ fontFamily: "var(--mono)" }}>{e.record_sha256.slice(0, 24)}</td>
                <td style={{ color: handedOver(e) ? P.calm : P.erosion }}>
                  {e.proof === "bitcoin" ? "In a Bitcoin block" : handedOver(e) ? "Receipt on file" : "None yet"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h3 className="ledger-part">The signed days</h3>
      <div className="sub">
        A chain proves the order, not who wrote it. So a day's record can also be signed with the
        operator's key, over {`{domain}:{stream}:{day}:{record_hash}`}, and handed to the time calendars.
        That was done for the days counted here.
      </div>
      <div className="kv">
        <div className="item">
          <div className="k">Newest signed day</div>
          <div className="v">{lastDay?.day ?? fmt(null)}</div>
        </div>
        <div className="item">
          <div className="k">Signatures that hold</div>
          <div className="v" style={{ color: ver && ver.n_signed_valid === ver.n_records ? P.calm : undefined }}>
            {ver ? `${ver.n_signed_valid} of ${ver.n_records}` : fmt(null)}
          </div>
        </div>
        <div className="item">
          <div className="k">With a Bitcoin entry on file</div>
          <div className="v">{ver ? `${ver.n_anchors_bitcoin_attested ?? ver.n_anchors_bitcoin_confirmed} days` : fmt(null)}</div>
        </div>
        <div className="item">
          <div className="k">Problems reported</div>
          <div className="v" style={{ color: ver && ver.problems?.length ? P.stress : undefined }}>
            {ver ? (ver.problems?.length ? ver.problems.length : "None") : fmt(null)}
          </div>
        </div>
      </div>
      {ver?.problems?.length > 0 && (
        <div className="crunch"><b>The stream reports</b> {ver.problems.join("; ")}</div>
      )}

      <h3 className="ledger-part">Check it without this page</h3>
      <Cmd
        label="Make the whole chain again"
        note="The ledger holds fingerprints only, so this proves order and integrity, not what the numbers were. It is the check the board cannot lie about, because you compute it."
        text={CMD_CHAIN}
      />
      {headRow && (
        <Cmd
          label="Has a published number changed?"
          note={`The only public file that carries the readings themselves, up to ${headRow.date}. Any edit to a past record breaks every link after it.`}
          text={CMD_NUMBERS}
        />
      )}
      {at && (
        <Cmd
          label="Who signed it (needs the cryptography package)"
          note="Checks the newest signed days against the operator's key and prints the Bitcoin block each day's hash landed in."
          text={CMD_SIG}
        />
      )}
      {provenEntry && (
        <Cmd
          label="When did Bitcoin see it (needs the ots client)"
          note={`The stored receipt for link ${provenEntry.seq}, the newest one that was handed over. The second line fetches the way into a Bitcoin block, the third prints the block. A full check needs a Bitcoin node of your own.`}
          text={cmdBitcoin(provenEntry.record_sha256)}
        />
      )}

      <h3 className="ledger-part">What this proves, and what it does not</h3>
      <ul className="ledger-limits">
        <li>The chain proves the order of the readings and that none was changed later. It shows an edit; it cannot prevent one.</li>
        <li>A signature proves who published a day. A proof outside shows that a reading existed by the time of a Bitcoin block. For a reading without one, the date rests on the operator's word.</li>
        <li>None of it proves that the inputs were honest or that a model is any good. A perfectly sealed record of bad calls is still a record of bad calls.</li>
        <li>The ledger stores fingerprints, not readings. To hold us to a number, keep your own copy of what you were shown.</li>
      </ul>

      <div className="ledger-links">
        <a href="/skeptic">The skeptic's page</a>
        <a href="/methodology">Methodology</a>
        <a href={`${API_BASE}/api/notary?n=20000`}>The whole ledger (JSON)</a>
        <a href={`${API_BASE}/api/attest/pubkey`}>The signing key</a>
        {headRow && <a href={HISTORY_URL}>The published numbers</a>}
      </div>

      <Method>
        chain: sha256(prev_hash|record_digest|utc|date) from {nt?.genesis ?? "the published genesis"}. Signatures: Ed25519 over
        seiche-pit-v1:stream:day:record_hash. Outside proofs: OpenTimestamps.
      </Method>
    </div>
  );
}
