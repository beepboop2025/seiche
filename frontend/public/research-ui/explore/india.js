// India and the dollar on one clock: what banks in India pay each other for one night, what overnight dollars cost, and
// how many rupees one dollar buys. Two rates in two currencies stand one above the other and are never subtracted. The
// rupee rate is measured against the Reserve Bank's own rates: its repo rate, which stands from one decision to the
// next, and the band between the rate it pays on deposits and the rate it lends at.
import { el, longDate } from "./dom.js";
import { heights, spans, steps } from "./funding-days.js";
import { moves } from "./markets.js";
import { amount } from "./fx.js";
import { again, asSet, ask, credits, percent, points, signedPoints, silent, why } from "./rates.js";
import { brief, daily, dayOf, daysTable, drawStrips, isoOf, standing, termsOf } from "./strips.js";

const ROWS = [["IN.MARKET.CALL_WAR", "Overnight rupees", "average call rate"], ["US.NYFED.SOFR_MEDIAN", "Overnight dollars", "SOFR"]];

export async function drawIndia(holder) {
  const read = el("p", { class: "x-read", "aria-live": "polite", text: "Asking the record for India and the dollar. This takes a few seconds." });
  holder.replaceChildren(el("div", { class: "x-head" }, el("h2", { text: "Rupees, dollars and the price of a night" }), read));
  holder.classList.add("is-drawn");
  silent(holder, false);
  let call, sofr, fx, repo, floor, roof;
  try { [call, sofr, repo, floor, roof, fx] = await Promise.all([...ROWS.map(([id]) => ask(`rates/series/${id}`)), ...["POLICY_REPO_DECISION", "SDF", "MSF"].map((id) => ask(`rates/series/IN.RBI.${id}`)), ask("market-workbench?provider=ecb&base=USD&quote=INR&days=365")]); }
  catch (error) { silent(holder, true); read.replaceChildren(why(error), " ", again(() => drawIndia(holder))); return; }
  // The clock begins where the Indian record begins: a row that starts later than the others would read as a gap.
  const from = call.observations[0][0], end = [call.observations, sofr.observations].map((list) => list.at(-1)[0]).concat(fx.forex.history.at(-1).date).sort().at(-1), days = dayOf(end) - dayOf(from) + 1, at = (n) => isoOf(dayOf(from) + n);
  const night = daily(call.observations, from, days), dollar = daily(sofr.observations, from, days), rupees = daily(fx.forex.history.map((one) => [one.date, one.value]), from, days), set = standing(repo.observations, from, days), low = daily(floor.observations, from, days), high = daily(roof.observations, from, days);
  const open = night.flatMap((value, n) => (value === null && dollar[n] === null && rupees[n] === null ? [] : [n])), y = heights(night, set, low, high);
  const span = (list, say) => { const real = list.filter((value) => value !== null); return `${say(Math.min(...real))} to ${say(Math.max(...real))}`; }, text = (list, n, say) => ({ text: list[n] === null ? "No figure" : say(list[n]), look: list[n] === null ? "none" : "even" });
  const change = (list) => (a, b) => (list[a] === null || list[b] === null ? null : signedPoints((list[b] - list[a]) * 100));
  const real = open.filter((n) => night[n] !== null), top = real.reduce((best, n) => (night[n] > night[best] ? n : best), real[0]), least = real.reduce((best, n) => (night[n] < night[best] ? n : best), real[0]);
  const against = (n) => { const by = (night[n] - set[n]) * 100; return Math.abs(by) < .05 ? "exactly the RBI\u2019s repo rate" : `${points(by)} ${by > 0 ? "above" : "below"} the RBI\u2019s repo rate`; };
  drawStrips(holder, {
    title: "Rupees, dollars and the price of a night", from, days, open, label: "Day of the Indian record",
    lead: `Every published day since ${longDate(from)}, when the Indian record on this site begins. The two rates belong to two currencies, so they stand one above the other and are not subtracted.`,
    stops: [{ n: least, label: "cheapest night" }, ...moves(set, open).map((one) => ({ n: one.n, label: `repo rate ${one.label}` })), { n: top, label: "dearest night" }].sort((a, b) => a.n - b.n).filter((one, i, all) => !all.slice(0, i).some((other) => other.n === one.n)),
    words: (n) => ({ title: night[n] === null ? "The Indian record has no figure for this day." : `Banks in India paid ${percent(night[n])} for one night, ${against(n)}.`, text: [low[n] !== null && high[n] !== null && `The RBI\u2019s own band was ${asSet(low[n])} to ${asSet(high[n])}.`, dollar[n] !== null && `Overnight dollars cost ${percent(dollar[n])}.`, rupees[n] !== null && `One US dollar bought ${amount(rupees[n])} Indian rupees.`].filter(Boolean).join(" ") }),
    rows: [
      { name: ROWS[0][1], code: `${ROWS[0][2]}, ${span(night, percent)}`, tall: 150, marks: [["x-spread", spans(low, high, y)], ["x-set", steps(set, y)], ["x-main", steps(night, y)]], said: (n) => text(night, n, percent), moved: change(night) },
      { name: ROWS[1][1], code: `${ROWS[1][2]}, ${span(dollar, percent)}`, tall: 96, marks: [["x-main", steps(dollar, heights(dollar))]], said: (n) => text(dollar, n, percent), moved: change(dollar) },
      { name: "Rupees for one dollar", code: `ECB reference rate, ${span(rupees, amount)}`, tall: 96, marks: [["x-line", steps(rupees, heights(rupees))]], said: (n) => text(rupees, n, amount), moved: (a, b) => (rupees[a] === null || rupees[b] === null ? null : `${rupees[b] > rupees[a] ? "+" : rupees[b] < rupees[a] ? "\u2212" : ""}${amount(Math.abs(rupees[b] - rupees[a]))}`) },
    ],
    keys: [["x-main", "Overnight rate"], ["x-set", "The RBI\u2019s repo rate, from one decision to the next"], ["x-spread", "The RBI\u2019s own band, from the rate it pays on deposits to the rate it lends at"], ["x-line", "Exchange rate"]],
    foot: "Each row has a scale of its own. A gap is a day without a published figure, weekends included. Nothing is filled in. The exchange rate is a reference rate, not a price to trade at.",
    more: [daysTable("Every day as a table", ["Overnight rupees", "RBI repo rate", "RBI deposit rate", "RBI lending rate", "Overnight dollars", "Rupees for one dollar"], open, (n) => [brief(at(n)), ...[night, set, low, high, dollar].map((list) => text(list, n, percent).text), text(rupees, n, amount).text]), termsOf([...credits(call, repo, floor, roof, sofr), { text: fx.forex.methodology[0] }])],
  });
}
