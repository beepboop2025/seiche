// The funding drawing an assistant can show beside its answer (backend/seiche/mcp_views/funding.js) says the same as the
// front page's clock about the same day. The sentences are written out here for a short made-up record. Once the front
// page has its own clock, every day of the real record is compared too.
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import vm from "node:vm";
import test from "node:test";

const read = (path) => readFile(new URL(path, import.meta.url), "utf8");
const page = vm.runInThisContext(`(() => {${await read("../../backend/seiche/mcp_views/funding.js")}
return { STRIPS, figure, reach, stopsIn, wordsOn, heights, steps, bars, spans }; })()`);

const x = null;
//               Mon    Tue    Wed    Thu    Fri   Sat Sun  Mon    Tue    Wed    Thu    Fri
const short = {
  rate:         [4.0,   3.99,  4.0,   4.01,  4.05,  x, x,  4.3,   4.25,  4.24,  x,     4.26],
  low:          [3.95,  3.95,  3.95,  3.95,  3.96,  x, x,  4.2,   4.2,   4.2,   x,     4.2],
  high:         [4.1,   4.1,   4.1,   4.1,   4.12,  x, x,  4.5,   4.4,   4.35,  x,     4.35],
  fed:          [4.0,   4.0,   4.0,   4.0,   4.0,   x, x,  4.25,  4.25,  4.25,  4.25,  x],
  gap:          [0,     -1,    0,     1,     5,     x, x,  5.04,  0,     -1.5,  x,     x],
  lent:         [2500,  2400,  2450,  2460,  990,   x, x,  3000,  2900,  2800,  x,     2750],
  backstop:     [0,     0.001, 0,     0,     0.5,   x, x,  12.34, 0,     0,     0,     x],
  parked:       [50,    1.25,  99.96, 100,   250,   x, x,  3,     2,     1,     0.4,   x],
  treasury:     [800,   810,   820,   815,   805,   x, x,  790,   900.4, 880,   870,   x],
  reserves:     [3000,  3000,  3000,  2900,  2900, 2900, 2900, 2900, 2900, 2900, x,    x],
};

test("one day in words, with the reason where a day is marked", () => {
  const stops = page.stopsIn(short), words = (n) => page.wordsOn(short, n, stops);
  assert.deepEqual(stops.map((stop) => [stop.n, stop.label]), [[7, "Fed raises"], [8, "Treasury peak"], [9, "Cheapest cash"]]);
  assert.deepEqual(words(0), ["Overnight cash costs 4.00%, exactly what the Fed pays banks.", "$2.50 trillion is borrowed against US Treasuries. 98 of every 100 dollars cost between 3.95% and 4.10%."]);
  assert.deepEqual(words(1)[0], "Overnight cash costs 3.99%, 1 basis point less than the Fed pays banks.");
  assert.deepEqual(words(4), ["Overnight cash costs 4.05%, 5 basis points more than the Fed pays banks.", "$990 billion is borrowed against US Treasuries. 98 of every 100 dollars cost between 3.96% and 4.12%."]);
  assert.deepEqual(words(5), ["No overnight rate was published for this day.", ""]);
  assert.deepEqual(words(7), ["The Fed raises what it pays banks from 4.00% to 4.25%.", "Overnight cash costs 5 basis points more than the Fed pays banks, the widest gap on this clock."]);
  assert.deepEqual(words(8), ["The Treasury\u2019s account reaches $900 billion, its highest on this clock.", "Bank reserves average $2.90 trillion that week, their lowest."]);
  assert.deepEqual(words(9), ["Overnight cash is at its cheapest against the Fed\u2019s rate on this clock, 1.5 basis points below it.", "$2.80 trillion is borrowed against US Treasuries. 98 of every 100 dollars cost between 4.20% and 4.35%."]);
  assert.deepEqual(words(11), ["Overnight cash costs 4.26%.", "$2.75 trillion is borrowed against US Treasuries. 98 of every 100 dollars cost between 4.20% and 4.35%."]);
});

test("a strip says a figure, that a day has none, or that it is not out yet", () => {
  const says = (id, n) => page.figure(short, id, n);
  assert.deepEqual([says("rate", 0), says("rate", 5), says("rate", 10), says("gap", 7), says("gap", 9), says("gap", 0), says("gap", 11)],
    [["4.00%", "even"], ["No figure", "none"], ["No figure", "none"], ["+5 bp", "tight"], ["\u22121.5 bp", "even"], ["0 bp", "even"], ["Not out yet", "none"]]);
  assert.deepEqual([says("backstop", 7), says("backstop", 4), says("backstop", 1), says("backstop", 0), says("reserves", 10)],
    [["$12.3 bn", "tight"], ["$500 mn", "even"], ["$1 mn", "even"], ["None", "even"], ["Not out yet", "none"]]);
  assert.deepEqual(page.STRIPS.map(([id]) => page.reach(short, id)),
    ["3.99% to 4.30%", "\u22121.5 to +5 bp", "$990 to $3,000 bn", "up to $12.3 bn", "up to $250 bn", "$790 to $900 bn", "$2,900 to $3,000 bn"]);
  assert.equal(page.reach({ ...short, reserves: short.reserves.map(() => null) }, "reserves"), "no figure");
});

test("a missing day is never joined over", () => {
  const y = page.heights(short.rate);
  assert.equal((page.steps(short.rate, y).match(/M/g) ?? []).length, 3);
  assert.match(page.steps(short.rate, y), /^M0 /);
  assert.equal((page.bars(short.gap, page.heights(short.gap, [0])).match(/M/g) ?? []).length, 5);
  assert.equal((page.spans(short.low, short.high, page.heights(short.low, short.high)).match(/M/g) ?? []).length, 9);
});

const FRONT = new URL("../src/fundingDays.ts", import.meta.url);
test("the front page's clock says the same on every day of the real record", { skip: !existsSync(FRONT) && "the front page has no clock yet" }, async () => {
  const { default: ts } = await import("typescript");
  const front = {};
  vm.runInThisContext(`(function(exports){${ts.transpileModule(await readFile(FRONT, "utf8"), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText}\n})`)(front);
  const { board } = JSON.parse(await read("fundingBoard.live.json"));
  for (const until of ["9999", "2026-12-04", "2026-10-30", "2026-09-18", "2026-08-14"]) {
    const older = structuredClone(board);
    for (const chart of Object.values(older.engines.money_market.charts)) chart.rows = chart.rows.filter(([day]) => day <= until);
    const clock = front.readClock(older), marked = front.stops(clock), stops = page.stopsIn(clock);
    assert.deepEqual(stops, marked.map(({ n, label, title, text }) => ({ n, label, title, text })), until);
    assert.deepEqual(page.STRIPS.map(([id, name, code]) => ({ id, name, code })), front.STRIPS.map((strip) => ({ ...strip })));
    for (let n = 0; n < clock.days; n += 1) {
      const { title, text } = front.wordsOn(clock, n, marked);
      assert.deepEqual(page.wordsOn(clock, n, stops), [title, text], `${until} ${n}`);
      for (const [id] of page.STRIPS) { const { text: words, look } = front.said(clock, id, n); assert.deepEqual(page.figure(clock, id, n), [words, look], `${until} ${id} ${n}`); }
    }
    for (const [id] of page.STRIPS) {
      assert.equal(page.reach(clock, id), front.reach(clock, id));
      const mine = page.heights(clock[id], [0]), theirs = front.heights(clock[id], [0]);
      assert.equal(page.steps(clock[id], mine), front.steps(clock[id], theirs));
      assert.equal(page.bars(clock[id], mine, (value) => value > 0), front.bars(clock[id], theirs, (value) => value > 0));
    }
    assert.equal(page.spans(clock.low, clock.high, page.heights(clock.low, clock.high)), front.spans(clock.low, clock.high, front.heights(clock.low, clock.high)));
  }
});
