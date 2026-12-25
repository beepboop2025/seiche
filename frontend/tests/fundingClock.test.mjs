// The front page's instrument draws what the public board publishes and nothing else: each figure on its own day, a
// missing day left open, and the whole record refused when its rights or its columns do not hold. The record here is the
// real public answer of 24 December 2026, trimmed. Tests that need an older or a changed record remove or move its rows.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import vm from "node:vm";
import test from "node:test";
import ts from "typescript";
import * as React from "react";
import * as jsxRuntime from "react/jsx-runtime";
import { renderToStaticMarkup } from "react-dom/server";

const read = (path) => readFile(new URL(path, import.meta.url), "utf8");
const load = async (path, modules = {}) => {
  const compilerOptions = { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true };
  const exports = {};
  const need = (name) => ({ react: React, "react/jsx-runtime": jsxRuntime, ...modules })[name] ?? {};
  vm.runInThisContext(`(function(exports,require){${ts.transpileModule(await read(path), { compilerOptions }).outputText}\n})`)(exports, need);
  return exports;
};
const days = await load("../src/fundingDays.ts");
const { board: published } = JSON.parse(await read("fundingBoard.live.json"));
const copy = (change = () => {}) => { const board = structuredClone(published); change(board, board.engines.money_market.charts); return board; };
/** The record as it stood on an earlier day: the later rows taken away. */
const until = (date) => copy((_, charts) => { for (const chart of Object.values(charts)) chart.rows = chart.rows.filter(([day]) => day <= date); });
const clock = days.readClock(published);
const day = (iso) => days.between(clock.from, iso);
const column = (chart, name) => { const { columns, rows } = published.engines.money_market.charts[chart]; return new Map(rows.map((row) => [row[0], row[columns.indexOf(name)]])); };

test("every drawn figure is the published one, on its own day, and a day without one stays empty", () => {
  const drawn = { rate: ["sofr_distribution", "rate_pct"], low: ["sofr_distribution", "p01_pct"], high: ["sofr_distribution", "p99_pct"], lent: ["sofr_distribution", "volume_b"],
    fed: ["policy", "iorb_pct"], gap: ["policy", "sofr_minus_iorb_bp"], treasury: ["liquidity", "tga_b"], parked: ["liquidity", "on_rrp_b"], backstop: ["liquidity", "srf_b"] };
  for (const [name, [chart, from]] of Object.entries(drawn)) {
    const source = column(chart, from);
    assert.equal(clock[name].length, clock.days);
    clock[name].forEach((value, n) => assert.equal(value, source.get(days.at(clock.from, n)) ?? null, `${name} on ${days.at(clock.from, n)}`));
  }
  assert.equal(clock.from, "2026-06-26");
  assert.equal(days.at(clock.from, clock.days - 1), "2026-12-22");
  assert.deepEqual(clock.open, clock.rate.flatMap((value, n) => (value === null ? [] : [n])));
  assert.equal(clock.rate[day("2026-12-19")], null, "a Saturday has no overnight rate");
});

test("bank reserves cover the seven days their average covers, and no other", () => {
  const weeks = [...column("liquidity", "reserves_b")].filter(([, value]) => value !== null);
  clock.reserves.forEach((value, n) => {
    const week = weeks.find(([date]) => { const ahead = day(date) - n; return ahead >= 0 && ahead < 7; });
    assert.equal(value, week?.[1] ?? null, days.at(clock.from, n));
  });
  assert.equal(days.said(clock, "reserves", clock.days - 1).text, "Not out yet");
  assert.equal(days.said(clock, "rate", day("2026-12-19")).text, "No figure");
});

test("a missing day breaks the line, and a bar starts from nought", () => {
  const y = days.heights([0, 10]);
  assert.equal(days.steps([0, 10, null, 5], y), "M0 94h1V6h1M3 50h1");
  assert.equal(days.bars([null, 0, 10], y), "M2 94h1V6h-1z");
  assert.equal(days.bars([-5, 5], y, (value) => value > 0), "M1 94h1V50h-1z");
  assert.equal(days.spans([0, null], [10, 10], y), "M0 94h1V6h-1z");
  const runs = clock.rate.filter((value, n) => value !== null && (n === 0 || clock.rate[n - 1] === null)).length;
  assert.equal(days.steps(clock.rate, days.heights(clock.rate)).match(/M/g).length, runs);
});

test("the record is refused whole when its rights or a column do not hold", () => {
  const changed = {
    "the rights record withholds the desk": (board) => { board.rights_projection.engines.money_market.status = "withheld"; },
    "the desk itself is not published": (board) => { board.engines.money_market.publication_projection.status = "restricted"; },
    "the rights record is missing": (board) => { delete board.rights_projection; },
    "the engine reports a fault": (board) => { board.engines.money_market.ok = false; },
    "a chart is missing": (_, charts) => { delete charts.liquidity; },
    "a column is missing": (_, charts) => { charts.sofr_distribution.columns[1] = "p05_pct"; },
    "the dates run backwards": (_, charts) => { charts.policy.rows.reverse(); },
    "a value is not a number": (_, charts) => { charts.liquidity.rows.at(-1)[2] = "916.21"; },
    "two charts disagree on the same rate": (_, charts) => { charts.policy.rows.at(-1)[1] += 0.05; },
    "there is no publication time": (board) => { delete board.generated_at; },
  };
  for (const [why, change] of Object.entries(changed)) assert.equal(days.readClock(copy(change)), null, why);
  for (const nothing of [null, undefined, {}, [], "board"]) assert.equal(days.readClock(nothing), null);
  assert.equal(days.isPublic(published), true);
});

test("the marked days are found in the record, so a different record marks different days", () => {
  const marks = (one) => days.stops(one).map((stop) => [days.at(one.from, stop.n), stop.kind]);
  assert.deepEqual(marks(clock), [["2026-07-09", "cheap"], ["2026-09-17", "fed"], ["2026-10-28", "treasury"], ["2026-11-30", "wide"], ["2026-12-10", "fed"]]);
  assert.deepEqual(marks(days.readClock(until("2026-11-20"))).map(([, kind]) => kind).filter((kind) => kind === "fed").length, 1);
  const moved = days.readClock(copy((_, { policy }) => { policy.rows.find(([date]) => date === "2026-08-12")[policy.columns.indexOf("sofr_minus_iorb_bp")] = 21; }));
  const widest = days.stops(moved).find((stop) => stop.kind === "wide");
  assert.equal(days.at(moved.from, widest.n), "2026-08-12");
  assert.match(widest.title, /^Overnight cash costs 21 basis points more than the Fed pays banks, the widest gap on this clock\.$/);
  assert.match(days.stops(clock).find((stop) => stop.kind === "wide").text, /^Firms borrow \$41\.7 billion from the Fed\u2019s repo facility, the most on this clock\.$/);
});

test("one day reads the same in the sentence and beside the strip", () => {
  const newest = days.wordsOn(clock, clock.open.at(-1));
  assert.deepEqual([newest.date, newest.title], ["22 Dec 2026", "Overnight cash costs 4.17%, 2 basis points more than the Fed pays banks."]);
  assert.equal(newest.text, "$3.26 trillion is borrowed against US Treasuries. 98 of every 100 dollars cost between 4.12% and 4.25%.");
  assert.deepEqual(days.STRIPS.map(({ id }) => days.said(clock, id, clock.open.at(-1)).text), ["4.17%", "+2 bp", "$3,255 bn", "None", "$260 mn", "$916 bn", "Not out yet"]);
  const words = (gap) => { const one = structuredClone(clock); one.gap[100] = gap; one.rate[100] = 4; return days.wordsOn(one, 100, []).title; };
  assert.equal(words(0), "Overnight cash costs 4.00%, exactly what the Fed pays banks.");
  assert.equal(words(-1), "Overnight cash costs 4.00%, 1 basis point less than the Fed pays banks.");
  assert.equal(words(null), "Overnight cash costs 4.00%.");
  assert.deepEqual(days.above(clock), { days: clock.gap.filter((value) => value > 0).length, of: clock.gap.filter((value) => value !== null).length });
});

const page = async (state, board = null) => {
  const feed = await load("../src/boardFeed.ts");
  feed.announceBoard(state, board);
  const { default: FundingClock } = await load("../src/FundingClock.tsx", { "./boardFeed": feed, "./fundingDays": days });
  return renderToStaticMarkup(React.createElement(FundingClock));
};

test("the frame is there before the record is, and nothing stands in for a figure", async () => {
  const waiting = await page("loading"), ready = await page("ready", published);
  for (const html of [waiting, ready]) for (const { name } of days.STRIPS) assert.ok(html.includes(`<b>${name}<small>`), name);
  assert.doesNotMatch(waiting, /<svg|role="slider"|\d%/);
  assert.equal(ready.match(/<svg/g).length, days.STRIPS.length);
  assert.match(ready, /role="slider" tabindex="0" aria-label="Day of the published record" aria-valuemin="1" aria-valuemax="123" aria-valuenow="123" aria-valuetext="22 Dec 2026\. Overnight cash costs 4\.17%/);
  assert.match(ready, /<dd>24 Dec 2026, 04:06 UTC<\/dd>/);
  assert.doesNotMatch(ready, /<table/, "the table is written only when it is opened");
  assert.match(ready, /Content from the New York Fed subject to the Terms of Use at newyorkfed\.org\./);
});

test("a withheld record and a missing one each say so", async () => {
  for (const html of [await page("withheld"), await page("ready", copy((board) => { board.rights_projection.engines.money_market.status = "withheld"; }))]) {
    assert.match(html, /A withheld reading is not a calm, zero or last-known reading\./);
    assert.doesNotMatch(html, /<svg|\d%/);
  }
  const failed = await page("failed");
  assert.match(failed, /The published record did not load\./);
  assert.equal(failed.match(/<dd>No record<\/dd>/g).length, 4, "the facts say there is no record");
  assert.doesNotMatch(failed, /fc-drawn/, "no day is marked on an empty clock");
  assert.match(await page("ready", copy((_, charts) => { delete charts.policy; })), /The published record did not load\./);
});

test("other currencies keep their own dates and are never set against the dollar", async () => {
  const { markets } = JSON.parse(await read("fundingAbroad.live.json"));
  const model = await load("../src/desk/deskModel.ts");
  const show = async (answer) => {
    const modules = { "./desk/deskApi": { useDesk: () => answer }, "./desk/deskModel": model, "./fundingDays": days };
    return renderToStaticMarkup(React.createElement((await load("../src/FundingAbroad.tsx", modules)).default));
  };
  const html = await show({ data: { markets }, error: null });
  const shown = markets.filter((market) => market.overnight && market.currency !== "USD");
  assert.equal(html.match(/<li>/g).length, shown.length);
  assert.doesNotMatch(html, /US Dollar|SOFR/);
  for (const market of shown) assert.ok(html.includes(`${market.overnight.value}%</strong>`) && html.includes(days.dayText(market.overnight.asof)), market.market_id);
  // Each gap is against the rate the source names. Japan's and Taiwan's are lending rates, so "its policy rate" would be wrong.
  for (const words of ["5.4 bp below the ECB deposit facility rate", "27.3 bp below the Bank of Japan basic loan rate", "2 bp above the Bank of Canada overnight policy target", "Level with the RBA cash rate target",
    "Its central bank steers the exchange rate, not an interest rate"]) assert.ok(html.includes(`<span>${words}</span>`), words);
  assert.match(html, /21 bp below the RBI policy repo rate on 1 Oct 2026</, "a gap measured on another day carries that day");
  assert.match(html, /Hong Kong Dollar: not shown\. The overnight benchmark is not redistributable under its terms;/, "a market without a figure is named, with the reason");
  assert.equal((await show({ data: null, error: null })).match(/<li aria-hidden="true">/g).length, 8, "the places are kept while the answer is on its way");
  assert.match(await show({ data: null, error: "503" }), /These rates did not load just now\./);
});

test("the desk tells the front page about each edition it accepts, and only then", async () => {
  const app = await read("../src/App.tsx");
  assert.match(app, /setSnap\(data\);[^\n]*\n\s*announceBoard\("ready", data\);/);
  assert.match(app, /BoardWithheldError[\s\S]{0,400}announceBoard\("withheld"\);/);
  assert.match(app, /if \(snapshot\.current\) setRefreshError\(message\); else \{ setErr\(message\); announceBoard\("failed"\); \}/);
  assert.equal(app.match(/announceBoard\(/g).length, 3);
});

test("the page says the same before and after the app loads", async () => {
  const words = (html) => html.replace(/<br ?\/>/g, " ").replace(/<[^>]+>/g, "|").replace(/\{[^}]*\}/g, "").split("|").map((part) => part.trim()).filter(Boolean);
  const hero = (source, start) => { const from = source.indexOf(start); return words(source.slice(from, source.indexOf("</div>", source.indexOf("audience-access", from)))); };
  const shell = hero(await read("../index.html"), '<div class="fc-intro">'), app = hero(await read("../src/Site.tsx"), '<div className="fc-intro">');
  assert.ok(shell.length >= 5, shell.join(" / "));
  assert.deepEqual(shell, app);
});
