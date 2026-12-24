// The Telegram Mini App at /tg/: the one framed route, its page and its readings.
//
// Telegram's web clients show a Mini App inside an iframe, and every other seiche.info path
// refuses all framing. These tests pin the /tg/* rule in public/_headers to the site policy with
// exactly two differences (Telegram's three web origins in frame-ancestors and Telegram's Mini
// App script in script-src), keep every other rule refusing framing, and hold the page to the
// website's own words: Funding Pop with its research-only label, data health and source clocks,
// and nothing withheld filled in. ops/release/frontend_site_proof.py accepts the same block byte
// for byte (backend/tests/test_catalog_publication_gate.py).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";

const FRONTEND = new URL("..", import.meta.url).pathname;
const PUBLIC = join(FRONTEND, "public");
const read = (path) => readFileSync(join(PUBLIC, path), "utf8");
const source = (path) => readFileSync(join(FRONTEND, path), "utf8");
const tg = await import(new URL("../public/tg/tg.js", import.meta.url));

const TELEGRAM_ORIGINS = ["https://web.telegram.org", "https://webk.telegram.org", "https://webz.telegram.org"];
const DASHES = new RegExp(`[${String.fromCharCode(0x2013, 0x2014)}]`);

function rules(text) {
  const out = [];
  for (const line of text.split("\n")) {
    if (!line.trim() || line.trim().startsWith("#")) continue;
    if (/^\s/.test(line)) out.at(-1).lines.push(line.trim());
    else out.push({ path: line.trim(), lines: [] });
  }
  return out;
}
function directives(policy) {
  return new Map(policy.split(";").map((part) => part.trim().split(/\s+/)).filter((part) => part[0])
    .map(([name, ...sources]) => [name.toLowerCase(), sources]));
}
const policies = (rule) => rule.lines.filter((line) => /^content-security-policy\s*:/i.test(line))
  .map((line) => line.slice(line.indexOf(":") + 1).trim());

const headerRules = rules(read("_headers"));
const site = headerRules.find((rule) => rule.path === "/*");
const page = read("tg/index.html");
const main = page.slice(page.indexOf('<main id="main"'), page.indexOf("</main>"));
const script = read("tg/tg.js");
const style = read("tg/tg.css");

test("only /tg/* may be framed, and only by Telegram's three web clients", () => {
  const framed = headerRules.filter((rule) => rule.path === "/tg/*");
  assert.equal(framed.length, 1, "one Telegram rule");
  const [rule] = framed;
  assert.ok(headerRules.indexOf(rule) > headerRules.indexOf(site), "the Telegram rule follows the site rule it replaces");
  assert.deepEqual(rule.lines.slice(0, 2), ["! X-Frame-Options", "! Content-Security-Policy"]);
  assert.equal(rule.lines.length, 3, "the rule detaches two headers and sets one policy, nothing else");
  const want = directives(policies(site)[0]);
  const got = directives(policies(rule)[0]);
  assert.deepEqual(got.get("frame-ancestors"), TELEGRAM_ORIGINS);
  assert.deepEqual(got.get("script-src"), [...want.get("script-src"), "https://telegram.org"]);
  assert.deepEqual([...got.keys()], [...want.keys()], "the same directives in the same order");
  for (const name of want.keys()) {
    if (name !== "frame-ancestors" && name !== "script-src") {
      assert.deepEqual(got.get(name), want.get(name), `${name} is the site's`);
    }
  }
});

test("every other rule refuses framing: DENY and frame-ancestors 'none', nothing detached", () => {
  assert.ok(site.lines.includes("X-Frame-Options: DENY"), "the site rule keeps DENY");
  assert.deepEqual(directives(policies(site)[0]).get("frame-ancestors"), ["'none'"]);
  for (const rule of headerRules.filter((candidate) => candidate.path !== "/tg/*")) {
    for (const line of rule.lines) {
      assert.doesNotMatch(line, /^!\s*(?:x-frame-options|content-security-policy)\s*$/i, `${rule.path} detaches framing`);
      if (/^x-frame-options\s*:/i.test(line)) assert.equal(line, "X-Frame-Options: DENY", rule.path);
    }
    for (const policy of policies(rule)) {
      assert.deepEqual(directives(policy).get("frame-ancestors"), ["'none'"], `${rule.path} frame-ancestors`);
    }
  }
  assert.equal(headerRules.flatMap(policies).length, 2, "the site policy and the Telegram policy, no other");
});

test("the page loads Telegram's Mini App script first, without SRI, and stays out of search", () => {
  const scripts = [...page.matchAll(/<script\b[^>]*>/gi)].map((match) => match[0]);
  // Telegram replaces telegram-web-app.js in place, so an integrity hash would break the app.
  assert.equal(scripts[0], '<script src="https://telegram.org/js/telegram-web-app.js">');
  assert.ok(page.indexOf(scripts[0]) < page.indexOf("</head>"), "in the head");
  assert.match(page, /<meta name="robots" content="noindex, follow">/);
  assert.match(page, /<link rel="canonical" href="https:\/\/seiche\.info\/tg\/">/);
  assert.match(page, /<script type="module" src="\/tg\/tg\.js"><\/script>/);
  assert.doesNotMatch(read("sitemap.xml"), /seiche\.info\/tg\//);
  assert.ok(main.includes('href="https://t.me/seiche_desk_bot"'), "the desk bot");
});

test("the Mini App's files carry no dashes and no price or access-tier words", () => {
  for (const text of [page, script, style]) assert.doesNotMatch(text, DASHES);
  for (const text of [main, script, style]) {
    assert.doesNotMatch(text, /\b(?:price|pricing|paid|paywall|subscribe|subscription|premium|invoice|stars?|upgrade|plan)\b/i);
  }
});

test("the page says what the website says, in the same words", () => {
  const rightsText = /title:"What is served, and what is withheld",text:"([^"]+)"/.exec(source("src/Site.tsx"))[1];
  assert.ok(main.includes(rightsText), "the Source rights card");
  const guideLine = "When a spike happens, is it just harmless calendar noise or the start of a real squeeze. "
    + "Served as Funding Pop, research only, with its skill.";
  assert.ok(read("guide.html").includes(guideLine) && main.includes(guideLine), "the guide's Funding Pop line");
  const description = /<meta name="description" content="([^"]+)"/.exec(source("index.html"))[1];
  assert.ok(main.includes(description), "the desk's own description");
  const preview = source("src/FundingPreview.tsx");
  for (const phrase of ["Source-health status unavailable.", "No source faults reported in this snapshot.",
    "The snapshot could not be loaded. Try again or open the funding desk."]) {
    assert.ok(preview.includes(phrase) && script.includes(phrase), phrase);
  }
  assert.ok(source("src/boardRequest.ts").replace(/"\s*\+\s*"/g, "").includes(tg.WITHHELD_BOARD), "the withheld board");
  assert.ok(source("src/tabs/Today.tsx").includes("of dated active sources fresh"), "the data contract");
});

test("the research-only label is the engine's, character for character", () => {
  // Each expected string is backend/seiche/engines/funding_pop.py research_label for the same block.
  const cases = [
    [{ validation: { sticky: { skill: -0.031 }, escalates: { skill: -0.054 } } },
      "research only, not validated: sticky skill -0.031, escalates skill -0.054 vs the base rate"],
    [{ validation: { sticky: { skill: 0.012 } } }, "research only, not validated: sticky skill +0.012 vs the base rate"],
    [{ validation: { escalates: { skill: 0 } } }, "research only, not validated: escalates skill +0.000 vs the base rate"],
    [{ validation: { sticky: { skill: -0 } } }, "research only, not validated: sticky skill -0.000 vs the base rate"],
    [{ validation: { sticky: { skill: true }, escalates: { skill: "0.2" } } }, "research only, not validated: skill not yet scored"],
    [{ validation: [] }, "research only, not validated: skill not yet scored"],
    [{}, "research only, not validated: skill not yet scored"],
    [null, "research only, not validated: skill not yet scored"],
  ];
  for (const [block, label] of cases) assert.equal(tg.researchLabel(block), label);
});

function snapshot() {
  const block = () => ({
    ok: true, asof: "2026-12-04", n_resolved: 92, flat_water: false,
    sticky_base: { rate: 0.424, ci95: [0.328, 0.526] },
    live: { date: "2026-11-27", age_bd: 5, pop_bp: 5.0, bucket: "plain", rrp_cosigned: false,
      p_sticky: 0.521, p_escalates: 0.309, verdict: "CURRENT: this pop reads as genuine scarcity" },
    receipts: [
      { date: "2026-06-30", pop_bp: 6.0, bucket: "quarter_turn", stuck: false, escalated: false },
      { date: "2026-11-27", pop_bp: 5.0, bucket: "plain", stuck: true, escalated: null },
    ],
    validation: { sticky: { auroc: 0.631, brier: 0.2534, brier_base: 0.2458, skill: -0.031 }, escalates: { skill: -0.054 } },
    historical_evidence: { status: "FINAL_VINTAGE_CONSTRUCTION_PIT", reason: "final/current-vintage history" },
    validated_backtest: false, real_money_eligible: false,
  });
  return {
    generated_at: "2026-12-07T21:19:40+00:00", version: "0.16.19 estuary", faults: [],
    deep: { funding_pop: block(), riptide: block(), history: { current: { value: 54.5, pctl: 98, regime: "STRAIN" } } },
    rights_projection: {
      policy: "seiche.public-source-rights.2026-11-09", withheld_sections: ["editorial", "navigator"],
      rule: "A withheld reading is not a calm, zero or last-known reading.",
      deep: { funding_pop: { status: "public" }, riptide: { status: "public" }, history: { status: "public" } },
    },
    data_quality: {
      source_count: 164, fresh_share_pct: 63.9, unclassified_source_count: 15,
      status_counts: { fresh: 94, aging: 52, stale: 1, dead: 2, unknown: 15 },
      headline_ages: [{ series: "sofr_pct", asof: "2026-12-04", age_days: 3 }, { series: "rrp_b", asof: "2026-12-07", age_days: 1 }],
      publication_note: "Official macro series update on their publishers' clocks.",
      oldest_fetch_at: "2026-11-23T05:38:20+00:00", last_fetch_at: "2026-12-07T21:01:32+00:00",
    },
  };
}

test("Funding Pop shows its label, live reading, skill and receipts, and no other reading", () => {
  const view = tg.fundingPopView(snapshot());
  assert.equal(view.state, "research");
  assert.equal(view.label, "research only, not validated: sticky skill -0.031, escalates skill -0.054 vs the base rate");
  assert.deepEqual(view.reading, {
    figure: "52%",
    verdict: "CURRENT: this pop reads as genuine scarcity",
    coverage: "5bp pop on 2026-11-27 (plain, 5bd ago) · P(escalates to ≥10bp) 31% · RRP co-sign ABSENT (scarcity)",
  });
  assert.equal(view.skill, "sticky base rate 42% (CI 33 to 53%) over 92 resolved pops · "
    + "walk-forward: AUROC 0.63 · Brier 0.2534 vs base 0.2458");
  assert.deepEqual(view.receipts.map((row) => [row.size, row.bucket, row.stuck, row.escalated]),
    [["6.0bp", "quarter-turn", "no", "no"], ["5.0bp", "plain", "yes", "Unavailable"]]);
  assert.deepEqual(view.evidence, [
    "Historical evidence: FINAL_VINTAGE_CONSTRUCTION_PIT (final/current-vintage history).",
    "Validated backtest: no. Real-money eligible: no.",
  ]);
  // The legacy stress score in deep.history never reaches this page.
  const shown = JSON.stringify([view, tg.healthView(snapshot()), tg.rightsView(snapshot())]);
  assert.doesNotMatch(shown, /54\.5|STRAIN|\b98\b/);
});

test("withheld, missing or failed Funding Pop is said, never filled in or shown as calm", () => {
  const cases = [
    [(s) => { s.deep.funding_pop = { availability: "withheld" }; }, "withheld", tg.POP_WITHHELD],
    [(s) => { s.rights_projection.deep.funding_pop.status = "withheld"; }, "withheld", tg.POP_WITHHELD],
    [(s) => { s.deep.funding_pop = { ok: false, reason: "too few pops to learn the grammar (12)" }; }, "unavailable",
      "Funding Pop is unavailable in this snapshot: too few pops to learn the grammar (12). Nothing is filled in."],
    [(s) => { s.deep.funding_pop = { ok: false }; }, "unavailable", "Funding Pop is unavailable in this snapshot. Nothing is filled in."],
    [(s) => { delete s.deep; }, "unavailable", tg.NO_POP],
    [(s) => { delete s.deep.funding_pop; delete s.deep.riptide; }, "unavailable", tg.NO_POP],
  ];
  for (const [change, state, line] of cases) {
    const s = snapshot();
    change(s);
    const view = tg.fundingPopView(s);
    assert.equal(view.state, state);
    assert.deepEqual(view.lines, [line]);
    assert.ok(!("label" in view) && !("reading" in view), "nothing filled in");
  }
  const alias = snapshot();
  delete alias.deep.funding_pop;
  assert.equal(tg.fundingPopView(alias).state, "research", "the riptide alias still reads");
  const flat = snapshot();
  flat.deep.funding_pop.live = null;
  flat.deep.funding_pop.flat_water = true;
  assert.equal(tg.fundingPopView(flat).quiet, tg.FLAT_WATER);
  assert.equal(tg.fundingPopView(flat).reading, null);
  const silent = snapshot();
  silent.deep.funding_pop.live = null;
  assert.equal(tg.fundingPopView(silent).quiet, tg.NO_LIVE, "no live pop is not flat water unless the engine says so");
  const unsigned = snapshot();
  delete unsigned.deep.funding_pop.live.rrp_cosigned;
  delete unsigned.deep.funding_pop.live.p_escalates;
  assert.match(tg.fundingPopView(unsigned).reading.coverage, /P\(escalates to ≥10bp\) Unavailable · RRP co-sign Unavailable$/);
});

test("data health and source clocks keep every absence visible", () => {
  const view = tg.healthView(snapshot());
  assert.equal(view.assembled, "2026-12-07T21:19:40+00:00");
  assert.equal(view.release, "0.16.19 estuary");
  assert.equal(view.faultLine, "No source faults reported in this snapshot.");
  assert.deepEqual(view.contract.facts, ["164 source series", "63.9% of dated active sources fresh",
    "15 table feeds carry fetch clocks only"]);
  assert.equal(view.contract.states, "Source clocks by state: fresh 94 · aging 52 · stale 1 · dead 2 · unknown 15");
  assert.deepEqual(view.contract.clocks, [
    { series: "sofr_pct", observed: "2026-12-04", age: "3 days" },
    { series: "rrp_b", observed: "2026-12-07", age: "1 day" },
  ]);
  const one = snapshot();
  one.faults = ["nyfed_rates unreachable"];
  assert.equal(tg.healthView(one).faultLine, "1 source issue reported in this snapshot.");
  assert.deepEqual(tg.healthView(one).faults, ["nyfed_rates unreachable"]);
  const two = snapshot();
  two.faults = ["a", { source: "b" }];
  assert.equal(tg.healthView(two).faultLine, "2 source issues reported in this snapshot.");
  const unknown = snapshot();
  delete unknown.faults;
  delete unknown.data_quality;
  unknown.generated_at = "yesterday";
  const blank = tg.healthView(unknown);
  assert.equal(blank.faultLine, "Source-health status unavailable.");
  assert.equal(blank.contract, null);
  assert.equal(blank.assembled, "time unavailable");
  const lagged = snapshot();
  delete lagged.data_quality.fresh_share_pct;
  assert.ok(tg.healthView(lagged).contract.facts.includes("native lags shown"));
  assert.deepEqual(tg.rightsView(snapshot()).map((line) => line.kind), ["policy", "rule", "withheld"]);
});

function response(status, body) {
  return { ok: status >= 200 && status < 300, status, text: async () => body };
}

test("the API first, then the static copy, and a failed read fills nothing in", async () => {
  const good = JSON.stringify(snapshot());
  const restricted = JSON.stringify({ schema: "seiche.source-rights-restriction.v1", category: "source_rights_restricted" });
  const run = (api, copy) => tg.loadSnapshot(async (url) => {
    const answer = url === tg.API_URL ? api : copy;
    if (answer instanceof Error) throw answer;
    return answer;
  });
  const fromApi = await run(response(200, good), response(500, ""));
  assert.equal(fromApi.state, "ready");
  assert.equal(fromApi.origin, "api");
  assert.equal((await run(new Error("offline"), response(200, good))).origin, "static");
  assert.equal((await run(response(200, "x".repeat(4_000_001)), response(200, good))).origin, "static");
  assert.equal((await run(response(200, '{"generated_at":"yesterday"}'), response(200, good))).origin, "static");
  assert.equal((await run(response(503, ""), response(404, ""))).state, "unreadable");
  assert.equal((await run(response(403, restricted), response(403, restricted))).state, "withheld");
});

test("inside Telegram every outbound link leaves through Telegram; outside it nothing is wired", () => {
  assert.equal(tg.insideTelegram({ ready() {}, initData: "", platform: "unknown" }), false);
  assert.equal(tg.insideTelegram({ ready() {}, initData: "", platform: "ios" }), true);
  assert.equal(tg.insideTelegram({ ready() {}, initData: "query_id=1", platform: "unknown" }), true);
  assert.equal(tg.insideTelegram(undefined), false);
  const here = "https://seiche.info/tg/";
  assert.equal(tg.linkAction("#health", here), null);
  assert.equal(tg.linkAction("https://seiche.info/tg/#desk", here), null);
  assert.equal(tg.linkAction("mailto:desk@example.invalid", here), null);
  assert.equal(tg.linkAction("http://seiche.info/", here), null);
  assert.equal(tg.linkAction("https://t.me/seiche_desk_bot", here), "telegram");
  assert.equal(tg.linkAction("/guide", here), "external");
  assert.equal(tg.linkAction("https://liquilens.in/", here), "external");
  assert.equal(tg.startSection({ initDataUnsafe: { start_param: "health" } }), "health");
  assert.equal(tg.startSection({ initDataUnsafe: { start_param: "funding_pop" } }), "funding-pop");
  for (const param of ["__proto__", "constructor", "main", 7]) {
    assert.equal(tg.startSection({ initDataUnsafe: { start_param: param } }), null);
  }

  const calls = [];
  let onClick = null;
  const documentElement = { dataset: {} };
  const fake = (version) => ({
    location: { href: here },
    document: { documentElement, addEventListener: (type, handler) => { if (type === "click") onClick = handler; } },
    Telegram: { WebApp: {
      initData: "query_id=1", platform: "android",
      ready: () => calls.push("ready"), expand: () => calls.push("expand"),
      isVersionAtLeast: (wanted) => Number(wanted) <= version,
      openLink: (url) => calls.push(["openLink", url]),
      openTelegramLink: (url) => calls.push(["openTelegramLink", url]),
      HapticFeedback: { impactOccurred: () => calls.push("haptic") },
    } },
  });
  assert.ok(tg.wireTelegram(fake(7.0)));
  assert.deepEqual(calls.splice(0), ["ready", "expand"]);
  assert.equal(documentElement.dataset.telegram, "android");
  const click = (href, extra = {}) => {
    let prevented = false;
    onClick({ defaultPrevented: false, button: 0, target: { closest: () => ({ href }) },
      preventDefault: () => { prevented = true; }, ...extra });
    return prevented;
  };
  assert.equal(click("https://seiche.info/guide"), true);
  assert.equal(click("https://t.me/seiche_desk_bot"), true);
  assert.equal(click("https://seiche.info/tg/#health"), false);
  assert.equal(click("https://seiche.info/guide", { metaKey: true }), false);
  assert.deepEqual(calls.splice(0), [["openLink", "https://seiche.info/guide"], "haptic",
    ["openTelegramLink", "https://t.me/seiche_desk_bot"]]);

  onClick = null;
  assert.ok(tg.wireTelegram(fake(6.0)));
  assert.equal(onClick, null, "a client older than Bot API 6.1 keeps its own link handling");
  calls.splice(0);
  const outside = fake(7.0);
  outside.Telegram.WebApp.initData = "";
  outside.Telegram.WebApp.platform = "unknown";
  assert.equal(tg.wireTelegram(outside), null);
  assert.deepEqual(calls, [], "outside Telegram nothing is called");
});
