// Dollar funding on one clock, for the pages that explain it. It reads the board the site publishes
// (/data/overview.json, the file the front page starts from) with the front page's own rules (funding-days.js), so a
// question page and the front page cannot say different things about a day.
import { el, file } from "./dom.js";
import { STRIPS, at, bars, dayText, dollars, heights, isPublic, readClock, reach, said, spans, steps, stops, wordsOn } from "./funding-days.js";
import { daysTable, drawStrips, termsOf } from "./strips.js";

export const BOARD = "/data/overview.json";
const TALL = { rate: 132, gap: 74, backstop: 48, treasury: 48 };

export function shapes(clock, id) {
  if (id === "rate") { const y = heights(clock.low, clock.high, clock.fed); return [["x-spread", spans(clock.low, clock.high, y)], ["x-set", steps(clock.fed, y)], ["x-main", steps(clock.rate, y)]]; }
  if (id === "gap" || id === "backstop" || id === "parked") {
    const y = heights(clock[id], [0]), nought = ["x-nought", `M0 ${y(0)}h${clock.days}`];
    return id === "gap" ? [["x-low", bars(clock.gap, y, (value) => value < 0)], ["x-high", bars(clock.gap, y, (value) => value > 0)], nought] : [[id === "backstop" ? "x-high" : "x-low", bars(clock[id], y)], nought];
  }
  return [["x-line", steps(clock[id], heights(clock[id]))]];
}

// How far a row moved between two days, in its own unit, or null when one of the two has no figure.
export function moved(clock, id, a, b) {
  const from = clock[id][a], to = clock[id][b];
  if (from === null || to === null) return null;
  const by = to - from, sign = by > 0 ? "+" : by < 0 ? "\u2212" : "";
  if (id === "rate" || id === "gap") { const points = +(Math.abs(by) * (id === "rate" ? 100 : 1)).toFixed(1); return points ? `${sign}${points} bp` : "unchanged"; }
  return Math.abs(by) < .0005 ? "unchanged" : `${sign}${dollars(Math.abs(by)).replace(" billion", " bn").replace(" million", " mn").replace(" trillion", " tn")}`;
}

const COLUMNS = { rate: "Overnight cash (SOFR)", span: "98 of every 100 dollars", fed: "The Fed pays banks (IORB)", gap: "Gap", lent: "Borrowed overnight (SOFR volume)", backstop: "Borrowed from the Fed (Standing Repo Facility)", parked: "Parked at the Fed (overnight reverse repo)", treasury: "The Treasury\u2019s account (TGA), start of day", reserves: "Bank reserves, week\u2019s average" };
const rate = (value) => (value === null ? "No figure" : `${value.toFixed(2)}%`);

const NONE = {
  withheld: ["The funding desk is withheld today.", "Its sources are waiting for a review of reuse rights. A withheld reading is not a calm, zero or last-known reading."],
  failed: ["The published record did not load.", "Nothing is drawn in its place. Reload the page to try again."],
};
function refuse(holder, why) {
  holder.replaceChildren(el("div", { class: "x-head" }, el("h2", { text: NONE[why][0] }), el("p", { class: "x-read", text: NONE[why][1] })));
  holder.classList.add("is-drawn", "is-empty");
  return null;
}

// ids: the rows to draw, in the front page's order. day: an ISO date to start on; a day outside the record draws nothing.
export async function drawDollars(holder, { title, lead, ids = STRIPS.map((one) => one.id), day = null, foot = "" }) {
  const board = await file(BOARD).catch(() => null), clock = board && readClock(board);
  if (!clock) return day ? null : refuse(holder, board && !isPublic(board) ? "withheld" : "failed");
  const start = day === null ? null : Math.round((Date.parse(day) - Date.parse(clock.from)) / 864e5);
  if (start !== null && (start < clock.open[0] || start > clock.open.at(-1) + 6)) return null;
  const marked = stops(clock), rows = STRIPS.filter((one) => ids.includes(one.id));
  const cells = (n) => rows.flatMap(({ id }) => (id === "rate" ? [rate(clock.rate[n]), clock.low[n] === null || clock.high[n] === null ? "No figure" : `${rate(clock.low[n])} to ${rate(clock.high[n])}`, rate(clock.fed[n])] : [said(clock, id, n).text]));
  const published = new Date(clock.published).toISOString();
  return drawStrips(holder, {
    title, lead, from: clock.from, days: clock.days, open: clock.open, start, stops: marked.map(({ n, label }) => ({ n, label })),
    words: (n) => wordsOn(clock, n, marked),
    rows: rows.map(({ id, name, code }) => ({ name, code: `${code}, ${reach(clock, id)}`, tall: TALL[id], marks: shapes(clock, id), said: (n) => said(clock, id, n), moved: (a, b) => moved(clock, id, a, b) })),
    keys: [ids.includes("rate") && ["x-main", "What overnight cash costs"], ids.includes("rate") && ["x-spread", "98 of every 100 dollars"], ids.includes("rate") && ["x-set", "What the Fed pays banks"], ["x-high", "Cash costs more than that, or comes from the Fed"]].filter(Boolean),
    foot: `${foot ? `${foot} ` : ""}A gap is a day without a published figure, weekends included. Nothing is filled in. The board of ${dayText(published.slice(0, 10))}, ${published.slice(11, 16)} UTC. Sources: Federal Reserve Bank of New York, Federal Reserve Board and US Treasury. Seiche is independent of them.`,
    more: [daysTable("Every day as a table", rows.flatMap(({ id }) => (id === "rate" ? [COLUMNS.rate, COLUMNS.span, COLUMNS.fed] : [COLUMNS[id]])), clock.open, (n) => [dayText(at(clock.from, n)), ...cells(n)]), termsOf(clock.notices)],
  });
}
