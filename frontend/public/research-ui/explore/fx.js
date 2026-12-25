// One currency against every other the European Central Bank prints a reference rate for: how far each moved over a
// chosen number of published days, and one pair day by day. The crosses are Seiche's division of two of the bank's
// rates of the same day. Nothing here is a price anyone can trade at.
import { choices, el, longDate, onWidth, svg } from "./dom.js";
import { bars, heights, steps } from "./funding-days.js";
import { again, ask, silent, why } from "./rates.js";
import { brief, daily, dayOf, daysTable, drawStrips, isoOf, termsOf } from "./strips.js";

const WINDOWS = [["1", "1 day"], ["5", "5 days"], ["20", "20 days"], ["60", "60 days"]];
// The currencies the European Central Bank prints a reference rate for: code, one of it, several of it.
export const CURRENCIES = [["AUD", "Australian dollar", "Australian dollars"], ["BRL", "Brazilian real", "Brazilian reais"], ["CAD", "Canadian dollar", "Canadian dollars"], ["CHF", "Swiss franc", "Swiss francs"],
  ["CNY", "Chinese yuan", "Chinese yuan"], ["CZK", "Czech koruna", "Czech koruna"], ["DKK", "Danish krone", "Danish kroner"], ["EUR", "euro", "euros"], ["GBP", "British pound", "British pounds"],
  ["HKD", "Hong Kong dollar", "Hong Kong dollars"], ["HUF", "Hungarian forint", "Hungarian forint"], ["IDR", "Indonesian rupiah", "Indonesian rupiah"], ["ILS", "Israeli shekel", "Israeli shekels"], ["INR", "Indian rupee", "Indian rupees"],
  ["ISK", "Icelandic krona", "Icelandic kronur"], ["JPY", "Japanese yen", "Japanese yen"], ["KRW", "South Korean won", "South Korean won"], ["MXN", "Mexican peso", "Mexican pesos"], ["MYR", "Malaysian ringgit", "Malaysian ringgit"],
  ["NOK", "Norwegian krone", "Norwegian kroner"], ["NZD", "New Zealand dollar", "New Zealand dollars"], ["PHP", "Philippine peso", "Philippine pesos"], ["PLN", "Polish zloty", "Polish zloty"], ["RON", "Romanian leu", "Romanian lei"],
  ["SEK", "Swedish krona", "Swedish kronor"], ["SGD", "Singapore dollar", "Singapore dollars"], ["THB", "Thai baht", "Thai baht"], ["TRY", "Turkish lira", "Turkish lira"], ["USD", "US dollar", "US dollars"], ["ZAR", "South African rand", "South African rand"]];
const known = new Map(CURRENCIES.map(([code, one, many]) => [code, { one, many }]));
export const one = (code) => known.get(code)?.one || code;
export const many = (code) => known.get(code)?.many || code;
const wide = (words) => words[0].toUpperCase() + words.slice(1);
export const amount = (value) => value.toLocaleString("en-US", value >= 1000 ? { maximumFractionDigits: 0 } : value >= 100 ? { minimumFractionDigits: 1, maximumFractionDigits: 1 } : value >= 1 ? { minimumFractionDigits: 2, maximumFractionDigits: 2 } : { minimumFractionDigits: 4, maximumFractionDigits: 4 });
const share = (value, digits = 1) => `${Math.abs(value).toFixed(digits)}%`;
const signedShare = (value, digits = 1) => `${value > 0 && +share(value, digits).slice(0, -1) ? "+" : value < 0 && +share(value, digits).slice(0, -1) ? "\u2212" : ""}${share(value, digits)}`;
const path = (base, quote) => `market-workbench?provider=ecb&base=${base}&quote=${quote}&days=365`;

const span = (key) => { const n = Number(key); return `${n} published day${n === 1 ? "" : "s"}`; };
const read = (hash) => { const found = /^#([a-z]{3})(?:-([a-z]{3}))?$/i.exec(hash), codes = found?.slice(1).filter(Boolean).map((code) => code.toUpperCase()); return codes?.every((code) => known.has(code)) ? codes : null; };

export async function drawCurrencies(holder, { base = "USD", quote = "INR" } = {}) {
  let window = "20", answer = null, turn = 0;
  // An address can name a currency (#jpy) or a pair (#eur-jpy).
  const take = (codes) => { if (!codes) return false; if (codes[1]) base = codes[0]; quote = codes.at(-1); if (quote === base) base = quote === "USD" ? "EUR" : "USD"; return true; };
  take(read(location.hash));
  const title = el("h2", { text: `The ${one(base)} against every currency on file` }), said = el("p", { class: "x-read", "aria-live": "polite" }), plot = el("div", { class: "x-plot x-fx" }), foot = el("p", { class: "x-foot" }), later = el("div", { class: "x-later" }), terms = el("div");
  const pick = el("select", { onchange: () => { base = pick.value; if (quote === base) quote = base === "USD" ? "INR" : "USD"; load(); } }, CURRENCIES.map(([code, name]) => el("option", { value: code, selected: code === base, text: wide(name) })));
  holder.replaceChildren(el("div", { class: "x-head" }, title, said), el("div", { class: "x-bar" }, choices("Over how many published days", WINDOWS, window, (key) => { window = key; draw(); }), el("label", { class: "x-pick" }, "Measured against the ", pick)), plot, foot, later, terms);
  holder.classList.add("is-drawn");
  const moved = (row) => row[`change_${window}obs_pct`];

  async function load() {
    const mine = ++turn;
    // Until the new answer is here nothing is counted from the old one, which belongs to another currency.
    answer = null;
    silent(holder, false);
    said.setAttribute("aria-live", "polite");
    said.textContent = "Asking the record for the reference rates.";
    try { const got = await ask(path(base, quote)); if (mine !== turn) return; answer = got; } catch (error) { if (mine === turn) { silent(holder, true); said.replaceChildren(why(error), " ", again(load)); } return; }
    const rows = answer.forex.rows, last = rows.map((row) => row.as_of).filter(Boolean).sort().at(-1);
    title.textContent = `The ${one(base)} against ${rows.length} currencies`;
    foot.textContent = `Reference rates of ${longDate(last)}. A bar to the right means that one ${one(base)} buys more of that currency than it did, a bar to the left that it buys less. A published day is a day the European Central Bank prints a rate. These are reference rates, not prices to trade at.`;
    terms.replaceChildren(termsOf(answer.forex.methodology.slice(0, 5).map((text) => ({ text })), "Source and method"));
    draw();
    drawPair(later, base, quote, answer.forex.history.map((row) => [row.date, row.value]));
  }
  function draw() {
    if (!answer) return;
    const rows = answer.forex.rows.filter((row) => Number.isFinite(moved(row))), more = rows.filter((row) => moved(row) > 0).length, less = rows.filter((row) => moved(row) < 0).length;
    said.textContent = `Against ${span(window)} before, one ${one(base)} buys more in ${more} of ${rows.length} currencies and less in ${less}. Point at a currency to read it, press it to open its year.`;
    paint(plot.clientWidth);
  }
  function paint(width) {
    if (!answer || width < 80) return;
    const rows = answer.forex.rows.filter((row) => Number.isFinite(moved(row))).sort((a, b) => moved(b) - moved(a)), columns = width >= 900 ? 2 : 1, each = Math.ceil(rows.length / columns), gutter = columns > 1 ? 56 : 0, wide1 = (width - gutter * (columns - 1)) / columns;
    const step = 27, left = width < 480 ? 46 : 158, right = 124, most = Math.max(...rows.map((row) => Math.abs(moved(row)))) || 1, room = wide1 - left - right, scale = room / 2 / most;
    const marks = rows.map((row, i) => {
      const code = row.quote_currency, x0 = Math.floor(i / each) * (wide1 + gutter), y = (i % each) * step, mid = x0 + left + room / 2, value = moved(row), long = Math.max(1, Math.abs(value) * scale);
      const first = `One ${one(base)} buys ${amount(row.value)} ${many(code)}.`, then = `${Math.abs(value) < .05 ? "That is as much as" : `That is ${share(value)} ${value > 0 ? "more" : "less"} than`} ${span(window)} before.`;
      const mark = svg("g", { class: `x-fxrow${code === quote ? " is-on" : ""}`, role: "button", tabindex: "0", "aria-label": `${first} ${then} Press to open its year.` },
        svg("rect", { class: "x-column", x: x0 - 6, y, width: wide1 + 12, height: step }),
        svg("text", { class: "x-name", x: x0, y: y + 18 }, width < 480 ? code : wide(one(code))),
        svg("path", { class: "x-grid", d: `M${mid.toFixed(1)} ${y}v${step}` }),
        svg("rect", { class: value < 0 ? "x-rain is-short" : "x-rain", x: (value < 0 ? mid - long : mid).toFixed(1), y: y + 8, width: long.toFixed(1), height: 11, rx: 1.5 }),
        svg("text", { class: "x-num", x: x0 + wide1 - 66, y: y + 18, "text-anchor": "end" }, signedShare(value)), svg("text", { x: x0 + wide1, y: y + 18, "text-anchor": "end" }, amount(row.value)));
      const tell = () => { said.setAttribute("aria-live", "off"); said.replaceChildren(el("b", { text: first }), ` ${then}`); }, open = () => { quote = code; plot.querySelectorAll(".x-fxrow").forEach((other) => other.classList.toggle("is-on", other === mark)); choose(); };
      mark.addEventListener("pointerenter", tell);
      mark.addEventListener("focus", tell);
      mark.addEventListener("click", open);
      mark.addEventListener("keydown", (event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); open(); } });
      return mark;
    });
    const tall = each * step + 4;
    plot.replaceChildren(svg("svg", { width, height: tall, viewBox: `0 0 ${width} ${tall}`, role: "group", "aria-label": `How far one ${one(base)} moved against each currency` }, marks));
  }
  async function choose() {
    const code = quote, mine = el("p", { class: "x-read", text: `Asking for the ${one(base)} in ${many(code)}, day by day.` });
    later.replaceChildren(mine);
    try { const got = await ask(path(base, code)); if (mine.isConnected) drawPair(later, base, code, got.forex.history.map((row) => [row.date, row.value])); }
    catch (error) { if (mine.isConnected) mine.replaceChildren(why(error), " ", again(choose)); }
  }
  addEventListener("hashchange", () => { if (take(read(location.hash))) { pick.value = base; load(); } });
  onWidth(plot, paint);
  await load();
}

// One pair on one clock: the rate, and how far it moved since the published day before.
export function drawPair(holder, base, quote, history) {
  if (history.length < 10) { holder.replaceChildren(el("p", { class: "x-read", text: `The record holds ${history.length} days for this pair, too few to draw.` })); return; }
  const from = history[0][0], days = dayOf(history.at(-1)[0]) - dayOf(from) + 1, line = daily(history, from, days), open = line.flatMap((value, n) => (value === null ? [] : [n])), at = (n) => isoOf(dayOf(from) + n);
  const step = Array(days).fill(null);
  open.forEach((n, i) => { if (i) step[n] = (line[n] / line[open[i - 1]] - 1) * 100; });
  const real = open.map((n) => line[n]), low = Math.min(...real), high = Math.max(...real), y = heights(line), z = heights(step, [0]), jump = open.slice(1).reduce((best, n) => (Math.abs(step[n]) > Math.abs(step[best]) ? n : best), open[1]);
  const stops = [{ n: open[real.indexOf(low)], label: "the least" }, { n: open[real.indexOf(high)], label: "the most" }, { n: jump, label: "the largest move in a day" }].filter((stop, i, all) => all.findIndex((other) => other.n === stop.n) === i).sort((a, b) => a.n - b.n);
  drawStrips(holder, {
    title: `What one ${one(base)} buys in ${many(quote)}`, level: "h3", from, days, open, stops, label: `Day of the ${base} ${quote} record`,
    lead: `${open.length} published days from ${longDate(from)}, between ${amount(low)} and ${amount(high)}.`,
    words: (n) => ({ title: `One ${one(base)} buys ${amount(line[n])} ${many(quote)}.`, text: step[n] === null ? "The first day of this record." : Math.abs(step[n]) < .005 ? "The same as on the published day before." : `${share(step[n], 2)} ${step[n] > 0 ? "more" : "less"} than on the published day before.` }),
    rows: [
      { name: wide(many(quote)), code: `for one ${one(base)}`, tall: 150, marks: [["x-main", steps(line, y)]], said: (n) => ({ text: line[n] === null ? "No figure" : amount(line[n]), look: line[n] === null ? "none" : "even" }), moved: (a, b) => (line[a] === null || line[b] === null ? null : signedShare((line[b] / line[a] - 1) * 100)) },
      { name: "Move on the day", code: "against the published day before", tall: 84, marks: [["x-up", bars(step, z, (value) => value > 0)], ["x-down", bars(step, z, (value) => value < 0)], ["x-nought", `M0 ${z(0)}h${days}`]], said: (n) => ({ text: step[n] === null ? "No figure" : signedShare(step[n], 2), look: step[n] === null ? "none" : "even" }) },
    ],
    foot: "A gap is a day without a published rate, weekends included. Nothing is filled in.",
    more: [daysTable("Every day as a table", [wide(many(quote)), "Move on the day"], open, (n) => [brief(at(n)), amount(line[n]), step[n] === null ? "No figure" : signedShare(step[n], 2)])],
  });
}
