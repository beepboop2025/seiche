// The drawings on the pages that load no app (public/research-ui/explore): what they may draw, in which words and from
// which address, and that every copied part still says what its source says.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import test from "node:test";

const FRONTEND = new URL("..", import.meta.url).pathname;
const PUBLIC = join(FRONTEND, "public");
const HERE = join(PUBLIC, "research-ui/explore");
const read = (path) => readFileSync(join(FRONTEND, path), "utf8");
const load = (name) => import(join(HERE, `${name}.js`));
const parts = Object.fromEntries(readdirSync(HERE).map((name) => [name, readFileSync(join(HERE, name), "utf8")]));
const shared = JSON.parse(read("../scripts/explore_shared.json"));
const walk = (dir) => readdirSync(dir).flatMap((name) => {
  const path = join(dir, name);
  return statSync(path).isDirectory() ? walk(path) : [path];
});
// The committed pages by address. Articles, letters, weekly notes and the method pages are written at publish time.
const pages = new Map(walk(PUBLIC).filter((path) => path.endsWith(".html") && !/\/(?:research-ui|articles|dispatches|weekly|tg)\/|\/(?:404|methodology|skeptic|ampleness|referee)\.html$/.test(path))
  .map((path) => [`/${relative(PUBLIC, path).replace(/index\.html$/, "").replace(/\.html$/, "")}`, readFileSync(path, "utf8")]));
const GENERATED = ["/methodology", "/skeptic", "/ampleness", "/referee", "/articles/", "/dispatches/"];

test("the shared tools are the family's own, byte for byte", () => {
  for (const [name, digest] of Object.entries(shared)) {
    assert.equal(createHash("sha256").update(parts[name]).digest("hex"), digest, `${name} was edited here: change it in liquilens-site, then run scripts/sync_explore.py`);
  }
});

test("the static pages read the board with the front page's own rules", () => {
  execFileSync(process.execPath, [join(FRONTEND, "scripts/explore-days.mjs"), "--check"]);
});

// The addresses main.js draws on: the pages about dollar funding by name, the others by pattern.
const dollars = [...parts["main.js"].matchAll(/^ {2}"(\/[^"]*)": \{ title:/gm)].map((match) => match[1]);
const patterns = [...parts["main.js"].matchAll(/^ {2}\[\/(\^\\\/.+?)\/, /gm)].map((match) => new RegExp(match[1]));
const drawn = (path) => dollars.includes(path) || patterns.some((pattern) => pattern.test(path));

test("a page keeps room for a drawing exactly when one is drawn there", () => {
  assert.ok(dollars.length >= 6 && patterns.length >= 7, "main.js names its pages");
  let rooms = 0;
  for (const [path, html] of pages) {
    const holders = html.match(/ data-x-(?:stage|graph)>/g) || [];
    assert.equal(holders.length, drawn(path) ? 1 : 0, `${path} has ${holders.length} holder(s)`);
    rooms += holders.length;
  }
  assert.ok(rooms >= 10, `${rooms} committed pages carry a drawing`);
  for (const path of ["/ampleness", "/articles/", "/dispatches/", "/weekly/2026-12-14/"]) assert.ok(drawn(path), `${path} is drawn`);
  for (const name of ["ampleness", "dispatch_pages", "weekly_note"]) assert.match(read(`../backend/seiche/${name}.py`), /family_shell\.room\("(?:dollars|days)/, `${name}.py keeps the room`);
});

test("every kind of drawing has a height of its own, so a page does not jump when it arrives", () => {
  const kinds = new Set([...pages.values()].flatMap((html) => [...html.matchAll(/class="x-(?:stage|graph) is-([a-z]+)/g)].map((match) => match[1])));
  assert.ok(kinds.size >= 7, [...kinds].join(" "));
  // The China page's graph keeps the height every graph has; the others are measured one by one.
  assert.match(parts["explore.css"], /\.x-graph \{ position: relative; min-height: \d+px; \}/);
  for (const kind of [...kinds].filter((one) => one !== "graph")) assert.match(parts["pages.css"], new RegExp(`\\.is-${kind}\\b[^{]*\\{[^}]*--x-room`), `.is-${kind} keeps its height`);
});

test("the search names every page once, and only pages that exist", async () => {
  const { PAGES, hits } = await load("find");
  const listed = PAGES.map(([, href]) => href);
  assert.equal(new Set(listed).size, listed.length, "no address twice");
  for (const href of listed.filter((one) => !one.includes("#") && one !== "/")) assert.ok(pages.has(href) || GENERATED.includes(href), `${href} is a page`);
  for (const path of pages.keys()) assert.ok(listed.includes(path), `${path} can be found`);
  const { default: ts } = await import("typescript");
  const routes = ts.transpileModule(read("src/productRoutes.ts"), { compilerOptions: { module: ts.ModuleKind.ES2022 } }).outputText;
  const { terminalTabFromHash } = await import(`data:text/javascript,${encodeURIComponent(routes)}`);
  for (const href of listed.filter((one) => one.startsWith("/#"))) assert.ok(terminalTabFromHash(href.slice(1)), `${href} opens a desk view`);
  const list = PAGES.map(([name, href, note, other]) => ({ name, href, note, other }));
  assert.equal(hits(list, "sofr iorb")[0].href, "/questions/sofr-iorb-spread/");
  assert.deepEqual(hits(list, "no such page"), []);
});

test("the front page opens the same search as every other page", () => {
  const header = read("src/ResearchHeader.tsx");
  for (const [, href] of header.matchAll(/(?:module|styles):"(\/research-ui\/explore\/[^"]+)"/g)) assert.ok(existsSync(join(PUBLIC, href)), href);
  assert.match(header, /className="research-search" onClick=\{openFind\}/);
  assert.match(parts["find.js"], /export function openFind\(/);
});

test("a drawing asks for published rates, reference currencies and the published board, and for nothing else", () => {
  for (const [name, text] of Object.entries(parts).filter(([one]) => one.endsWith(".js"))) {
    for (const [, path] of text.matchAll(/\bask\(\s*[`"]([^`"]+)/g)) assert.match(path, /^(?:rates\/(?:funding-conditions|series\/|curves\/)|market-workbench\?provider=ecb&)/, `${name} asks for ${path}`);
    if (!["ask.js", "dom.js", "rates.js"].includes(name)) assert.doesNotMatch(text, /\bfetch\(/, `${name} fetches for itself`);
    for (const [url] of text.matchAll(/https?:\/\/[^\s"'`)]+/g)) assert.match(url, /^(?:https:\/\/(?:api\.seiche\.info|seiche\.info|liquilens\.in|liquilens-undertow\.com)\b|http:\/\/www\.w3\.org\/2000\/svg$)/, `${name} names ${url}`);
  }
  // "Ask the API from here" sends only the addresses it lists, each made from its own choices.
  const listed = [...parts["ask.js"].matchAll(/path: \([^)]*\) => `([^`]*)`/g)].map((match) => match[1]);
  assert.ok(listed.length >= 4);
  for (const path of listed) assert.match(path, /^\/api\/v2\/(?:rates\/(?:funding-conditions|series\/|curves\/)|market-workbench\?provider=ecb&)/, `the page can send ${path}`);
  // The retired scores, their labels and the letters' old tags never come back through a drawing.
  for (const name of Object.keys(parts).filter((one) => one.endsWith(".js") && one !== "funding-days.js" && !(one in shared))) {
    assert.doesNotMatch(parts[name], /\b(?:STRAIN|EROSION|countercase|strongest_signal|composite|regime_score)\b|\.tag\b/, name);
  }
});

test("GIFT City's own policy lets the page ask Seiche's API and nobody else", () => {
  const policy = pages.get("/gift-city/").match(/http-equiv="Content-Security-Policy" content="([^"]+)"/)[1];
  assert.equal(policy.match(/connect-src ([^;]+)/)[1].trim(), "'self' https://api.seiche.info");
  assert.match(policy, /script-src 'self'/);
});

test("the ten markets are the API's ten, and each central bank's rate has its own name", async () => {
  const { MARKETS, named, called } = await load("markets");
  const legs = read("../backend/seiche/rates_desk.py").match(/^FUNDING_LEGS[^\n]*\{\n([\s\S]*?)^\}/m)[1];
  assert.deepEqual(MARKETS.map(([id]) => id), [...legs.matchAll(/^ {4}"([A-Z-]+)":/gm)].map((match) => match[1]));
  const anchors = [...legs.matchAll(/"anchor": \(([^)]*)\)/g)].flatMap((match) => [...match[1].matchAll(/"([^"]+)"/g)].map((one) => one[1]));
  assert.ok(anchors.length >= 9);
  for (const id of anchors) {
    assert.doesNotMatch(named({ id, label: "label" }), /its central bank/, `${id} has a name`);
    assert.notEqual(called({ id, label: "label" }), "central bank rate", `${id} has a short name`);
  }
});

const market = (id, night, anchor, more = {}) => ({ market_id: id, currency: id.slice(3), display_name: id, overnight: { id: "N", label: "Overnight", value: night[1], asof: night[0], percentile_3y: 99.7, percentile_window: "4-month", change_20_observations: 12 },
  policy_anchor: anchor && { id: anchor[2], label: anchor[3], value: anchor[1], asof: anchor[0] }, spread_to_policy: null, ...more });

test("an overnight rate is compared with the central bank rate in force that night", async () => {
  const { reading, sentence, lower, spell } = await load("markets");
  const decided = { observations: [["2026-08-05", 5.25], ["2026-10-07", 5.5], ["2026-12-04", 6]] };
  // India's daily policy series stops on 1 October. The decision of 4 December is what stood on 23 December.
  const india = reading(market("IN-INR", ["2026-12-23", 6.15], ["2026-10-01", 5.25, "IN.RBI.POLICY_REPO", "RBI policy repo rate"], { spread_to_policy: { value_bp: 90, asof: "2026-10-01" } }), decided);
  assert.deepEqual(india.gap, { value: 15, on: "2026-12-23" });
  assert.match(sentence(india), /15 basis points above the RBI\u2019s repo rate, 6\.00%, dated 4 December 2026\./);
  // Without the decisions the two dates stay apart, and the words say so.
  const alone = reading(market("IN-INR", ["2026-12-23", 6.15], ["2026-10-01", 5.25, "IN.RBI.POLICY_REPO", "RBI policy repo rate"], { spread_to_policy: { value_bp: -31, asof: "2026-10-01" } }));
  assert.match(sentence(alone), /last on file for 1 October 2026, it stood 31 basis points below on 1 October 2026/);
  // Japan's rate is the one its central bank lends at, so it is the top of the band and is said to be.
  const japan = reading(market("JP-JPY", ["2026-12-22", 1.477], ["2026-12-22", 1.75, "JP.BOJ.BASIC_LOAN", "Bank of Japan basic loan rate"], { policy_ceiling: { id: "JP.BOJ.BASIC_LOAN", value: 1.75, asof: "2026-12-22" }, spread_to_policy: { value_bp: -27.3, asof: "2026-12-22" } }));
  assert.match(sentence(japan), /27\.3 basis points below the Bank of Japan\u2019s basic loan rate, 1\.75%\. That is the rate the central bank lends at, the top of its band\./);
  assert.equal(lower(99.7), "Over 99%");
  assert.equal(lower(.2), "Under 1%");
  assert.equal(spell("4-month"), "4 months");
});

test("a decided rate stands until the next decision; a published rate is never carried to an empty day", async () => {
  const { daily, standing } = await load("strips");
  const from = "2026-10-05", pairs = [["2026-08-05", 5.25], ["2026-10-07", 5.5]];
  assert.deepEqual([...standing(pairs, from, 4)], [5.25, 5.25, 5.5, 5.5]);
  assert.deepEqual([...standing([["2026-10-07", 5.5]], from, 4)].map((value) => value ?? null), [null, null, 5.5, 5.5]);
  assert.deepEqual([...daily(pairs, from, 4)].map((value) => value ?? null), [null, null, 5.5, null]);
});

test("rates are printed as they were published", async () => {
  const { asSet, percent, points, signedPoints } = await load("rates");
  assert.deepEqual([asSet(2.125), asSet(4), asSet(5.25), percent(3.98482)], ["2.125%", "4.00%", "5.25%", "3.98%"]);
  assert.deepEqual([points(1), points(-27.3), signedPoints(-27.3), signedPoints(4), signedPoints(0)], ["1 basis point", "27.3 basis points", "\u221227.3 bp", "+4 bp", "0 bp"]);
});

test("the currencies are the European Central Bank's list and the euro", async () => {
  const { CURRENCIES } = await load("fx");
  const listed = read("../backend/seiche/config.py").match(/ECB_FX_CURRENCIES = \(([\s\S]*?)\n\)/)[1].match(/[A-Z]{3}/g);
  assert.deepEqual(CURRENCIES.map(([code]) => code).sort(), [...listed, "EUR"].sort());
  for (const [code, one, many] of CURRENCIES) assert.ok(one && many && !/\d/.test(one + many), `${code} has its names`);
});

test("the header is the front page's on every page, whatever a page says about its own nav", () => {
  assert.match(parts["pages.css"], /html\[data-explore\] \.research-header \{ font: 400 13px\/normal var\(--research-font\)/);
  for (const [path, html] of pages) {
    if (/^\/use-cases\/./.test(path)) continue; // held to their reviewed bytes
    assert.match(html, /<html\b[^>]* data-explore>/, `${path} carries the layer's attribute`);
    assert.equal(html.split('<link rel="stylesheet" href="/research-ui/explore/pages.css">').length, 2, `${path} links the layer's styles once`);
    assert.equal(html.includes('<script type="module" src="/research-ui/explore/main.js"></script>'), path !== "/money-markets/", `${path} loads the layer unless it carries no script`);
  }
});

test("plain copy: no en or em dash and no arrow in what the drawings say", () => {
  for (const [name, text] of Object.entries(parts)) assert.doesNotMatch(text, /[\u2013\u2014\u2192]|\\u201[34]/, name);
});
