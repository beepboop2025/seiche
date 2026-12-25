// Overnight money in ten markets, each against its own central bank. A row is a market: what overnight money costs, what
// the central bank sets, and where today stands in that market's own past. Levels in different currencies stand side by
// side and are never ranked, so the rows keep the API's own order. Pressing a row opens that market day by day.
import { el, longDate, onWidth, still, svg } from "./dom.js";
import { bars, heights, spans, steps } from "./funding-days.js";
import { again, asSet, ask, credits, percent, points, signedPoints, silent, why } from "./rates.js";
import { brief, daily, dayOf, daysTable, drawStrips, isoOf, standing, termsOf } from "./strips.js";

export const MARKETS = [["US-USD", "United States", "dollars"], ["EA-EUR", "Euro area", "euros"], ["UK-GBP", "United Kingdom", "pounds"], ["JP-JPY", "Japan", "yen"], ["CA-CAD", "Canada", "Canadian dollars"],
  ["AU-AUD", "Australia", "Australian dollars"], ["SG-SGD", "Singapore", "Singapore dollars"], ["IN-INR", "India", "rupees"], ["TW-TWD", "Taiwan", "Taiwan dollars"], ["HK-HKD", "Hong Kong", "Hong Kong dollars"]];
export const slug = (name) => name.toLowerCase().replace(/ /g, "-");

// The rate each market is measured against, by its own name: these are not all policy targets. Japan's is the rate its
// central bank lends at, which is the top of its band.
const BANK = { "US.FED.IORB_DIRECT": ["what the Fed pays banks on reserves", "interest on reserves"], "EA.ECB.DFR": ["the ECB\u2019s deposit rate", "deposit rate"], "GB.BOE.BANK_RATE": ["Bank Rate", "Bank Rate"], "JP.BOJ.BASIC_LOAN": ["the Bank of Japan\u2019s basic loan rate", "basic loan rate"], "JP.BOJ.POLICY_TARGET": ["the Bank of Japan\u2019s target", "target"],
  "CA.BOC.POLICY_RATE": ["the Bank of Canada\u2019s target", "overnight target"], "AU.RBA.CASH_TARGET": ["the RBA\u2019s cash rate target", "cash rate target"], "IN.RBI.POLICY_REPO": ["the RBI\u2019s repo rate", "repo rate"], "TW.CBC.DISCOUNT_DECISION": ["the central bank\u2019s discount rate", "discount rate"], "HK.HKMA.BASE_RATE": ["the HKMA\u2019s base rate", "base rate"] };
export const named = (bank) => BANK[bank.id]?.[0] || BANK[bank.id?.replace(/_(DECISION|WEEKLY)$/, "")]?.[0] || `its central bank\u2019s rate (${bank.label})`;
export const called = (bank) => BANK[bank.id]?.[1] || BANK[bank.id?.replace(/_(DECISION|WEEKLY)$/, "")]?.[1] || "central bank rate";
// Where the daily series of a market's rate has stopped but the decisions are on file, the decisions are read. A rate
// set by decision is in force until the next one, so it can be compared with every later day.
export const DECIDED = { "IN-INR": "IN.RBI.POLICY_REPO_DECISION" };

// One market of the answer in the drawing's own terms. A central bank rate much older than the overnight rate is kept
// apart: the two are compared only on a day that both have.
export function reading(market, decided = null) {
  const [, name, money] = MARKETS.find(([id]) => id === market.market_id) || [null, market.display_name, market.currency];
  const night = Number.isFinite(market.overnight?.value) ? { value: market.overnight.value, on: market.overnight.asof, id: market.overnight.id, label: market.overnight.label } : null;
  const bank = Number.isFinite(market.policy_anchor?.value) ? { value: market.policy_anchor.value, on: market.policy_anchor.asof, id: market.policy_anchor.id, label: market.policy_anchor.label } : null;
  const gap = Number.isFinite(market.spread_to_policy?.value_bp) ? { value: market.spread_to_policy.value_bp, on: market.spread_to_policy.asof } : null;
  const past = Number.isFinite(market.overnight?.percentile_3y) ? { value: market.overnight.percentile_3y, window: market.overnight.percentile_window || "its history" } : null;
  const low = market.policy_floor, high = market.policy_ceiling, band = Number.isFinite(low?.value) && Number.isFinite(high?.value) && high.value > low.value ? { low: low.value, high: high.value, ids: [low.id, high.id], on: [low.asof, high.asof].sort()[0] } : null;
  const one = { id: market.market_id, name, money, night, bank, gap, past, band, top: Boolean(bank && high?.id === bank.id), move: market.overnight?.change_20_observations, apart: Boolean(night && bank && Math.abs(dayOf(night.on) - dayOf(bank.on)) > 7) };
  const last = one.apart && decided?.observations.findLast(([on]) => on <= night.on);
  if (last && last[0] > bank.on) one.bank = { value: last[1], on: last[0], id: DECIDED[one.id], label: bank.label };
  if (night && /_DECISION$/.test(one.bank?.id) && one.bank.on <= night.on) Object.assign(one, { gap: { value: +((night.value - one.bank.value) * 100).toFixed(2), on: night.on }, apart: false, decided: true });
  return one;
}

const short = (label) => /\(([^)]*)\)/.exec(label || "")?.[1]?.replace(/^uncollateralized /, "") || label;
const NAMES = { "US.NYFED.SOFR_MEDIAN": "SOFR", "EA.ECB.ESTR": "\u20acSTR", "GB.BOE.SONIA": "SONIA", "JP.BOJ.TONA": "TONA", "CA.BOC.CORRA": "CORRA", "AU.RBA.AONIA": "AONIA", "SG.MAS.SORA": "SORA", "IN.MARKET.CALL_WAR": "call money", "TW.CBC.OVERNIGHT_CALL": "call loans" };

// A market in one or two sentences.
export function sentence(one) {
  if (!one.night) return `No overnight rate is on this board: its terms do not let us show it. ${one.bank ? `${one.bank.label} was ${percent(one.bank.value)} on ${longDate(one.bank.on)}.` : ""}`;
  const start = `Overnight ${one.money} cost ${percent(one.night.value)} on ${longDate(one.night.on)}`;
  const how = one.gap && (Math.abs(one.gap.value) < .05 ? "exactly" : `${points(one.gap.value)} ${one.gap.value > 0 ? "above" : "below"}`);
  const against = !one.bank ? `. ${one.name === "Singapore" ? "Its central bank steers the exchange rate and sets no interest rate to compare with" : "There is no central bank rate on file to compare with"}.`
    : one.gap && one.gap.on === one.night.on ? `, ${how} ${named(one.bank)}, ${asSet(one.bank.value)}${one.decided ? `, dated ${longDate(one.bank.on)}` : ""}.`
    : one.gap ? `. Against ${named(one.bank)}, last on file for ${longDate(one.bank.on)}, it stood ${how} on ${longDate(one.gap.on)}.` : ".";
  const band = one.top ? " That is the rate the central bank lends at, the top of its band." : one.band && one.night ? ` The central bank\u2019s own band is ${asSet(one.band.low)} to ${asSet(one.band.high)}${dayOf(one.night.on) - dayOf(one.band.on) > 7 ? `, as published for ${longDate(one.band.on)}` : ""}.` : "";
  const move = Number.isFinite(one.move) ? ` It is ${Math.abs(one.move) < .05 ? "where it was" : `${points(one.move)} ${one.move > 0 ? "higher than" : "lower than"}`} 20 published days before.` : "";
  return `${start}${against}${band}${move}`;
}

// The API's place in a market's own past is a midrank over the dated values it holds, so it is said as a share of days.
export const lower = (value) => (value >= 99.5 ? "Over 99%" : value <= .5 ? "Under 1%" : `${Math.round(value)}%`);
export const spell = (window) => window.replace(/^(\d+)-(\w+)$/, (_, n, unit) => `${n} ${unit}${n === "1" ? "" : "s"}`);

const top = (list) => Math.ceil((Math.max(...list.flatMap((one) => [one.night?.value ?? 0, one.bank?.value ?? 0, one.band?.high ?? 0])) + .15));

export async function drawMarkets(holder) {
  const read = el("p", { class: "x-read", "aria-live": "polite" });
  const list = el("div", { class: "x-markets" }), later = el("div", { class: "x-later" }), foot = el("p", { class: "x-foot" }), terms = el("div");
  const idle = "A dot is what overnight money costs. The mark beside it is the central bank\u2019s rate, and the band behind it is that bank\u2019s own floor and ceiling. Point at a market to read it, press it to open its history.";
  holder.replaceChildren(el("div", { class: "x-head" }, el("h2", { text: "Overnight money in ten markets, each against its own central bank" }), read), list, foot, terms, later);
  holder.classList.add("is-drawn");
  const shells = MARKETS.map(([id, name]) => {
    const plot = el("span", { class: "x-level" }), gap = el("span", { class: "x-gap" }), past = el("span", { class: "x-past" }), when = el("small");
    const row = el("button", { type: "button", class: "x-market", "aria-pressed": "false" }, el("span", { class: "x-who" }, el("b", { text: name }), when), plot, gap, past);
    return { id, row, plot, gap, past, when };
  });
  list.append(el("div", { class: "x-market is-head", "aria-hidden": "true" }, el("span", { text: "Market" }), el("span", { class: "x-level" }), el("span", { text: "Against the central bank" }), el("span", { text: "In its own past" })), ...shells.map(({ row }) => row));
  let answer = null, decided = {};
  async function load() {
    silent(holder, false);
    read.textContent = "Asking the record for ten markets. This takes a few seconds.";
    const sets = Object.entries(DECIDED).map(async ([id, series]) => [id, await ask(`rates/series/${series}`).catch(() => null)]);
    try { answer = await ask("rates/funding-conditions"); decided = Object.fromEntries(await Promise.all(sets)); } catch (error) { silent(holder, true); read.replaceChildren(why(error), " ", again(load)); return; }
    fill();
  }
  function fill() {
    const found = new Map(answer.markets.map((market) => [market.market_id, reading(market, decided[market.market_id])])), all = shells.map(({ id }) => found.get(id)).filter(Boolean), most = top(all);
    const told = (one) => [el("b", { text: `${one.name}. ` }), sentence(one)];
    read.textContent = idle;
    still(read, [idle, ...all.map(told)]);        // the longest sentence keeps its room, so no row moves under a finger
    shells.forEach(({ id, row, plot, gap, past, when }) => {
      const one = found.get(id);
      if (!one) { gap.textContent = "Not in this answer"; row.disabled = true; return; }
      when.textContent = one.night ? `${NAMES[one.night.id] || short(one.night.label)}, ${brief(one.night.on, false)}` : one.bank ? `base rate, ${brief(one.bank.on, false)}` : "";
      gap.replaceChildren(...(one.gap ? [el("b", { class: one.gap.value > .05 ? "is-over" : null, text: signedPoints(one.gap.value) }), el("small", { text: `${called(one.bank)}${one.gap.on === one.night?.on ? "" : `, ${brief(one.gap.on, false)}`}` })] : [el("small", { text: one.night ? "No rate to compare with" : "No overnight rate shown" })]));
      past.replaceChildren(...(one.past ? [meter(one.past.value), el("small", { text: `${lower(one.past.value)} of days in ${spell(one.past.window)} were lower` })] : []));
      row.setAttribute("aria-label", `${one.name}. ${sentence(one)} Press to open its history.`);
      const tell = () => { read.setAttribute("aria-live", "off"); read.replaceChildren(...told(one)); };
      row.addEventListener("pointerenter", tell);
      row.addEventListener("focus", tell);
      row.addEventListener("click", () => { shells.forEach((other) => other.row.setAttribute("aria-pressed", String(other.row === row))); open(one); });
      onWidth(plot, (width) => plot.replaceChildren(level(one, most, width)));
    });
    onWidth(list.querySelector(".is-head .x-level"), (width) => list.querySelector(".is-head .x-level").replaceChildren(axis(most, width)));
    foot.textContent = `Levels in different currencies stand side by side and are never ranked.${all.some((one) => one.apart) ? " A hollow mark is a central bank rate of an older day than the overnight rate." : ""} The place in its own past is a count of days, not a forecast.`;
    terms.replaceChildren(termsOf(credits(answer)));
    wanted();
  }
  // An address can name a market (#japan).
  function wanted() { const found = MARKETS.find(([, name]) => `#${slug(name)}` === location.hash); if (found) shells.find(({ id }) => id === found[0]).row.click(); }
  addEventListener("hashchange", wanted);
  async function open(one) {
    later.replaceChildren(el("p", { class: "x-read", text: `Asking for ${one.name}, day by day.` }));
    const mine = later.firstChild;
    try {
      // A band that is published day by day is drawn; one that is only dated at its changes is named in the words.
      const each = one.night && one.band && Math.abs(dayOf(one.night.on) - dayOf(one.band.on)) <= 7 ? one.band.ids : [];
      const [night, bank, ...band] = await Promise.all([one.night?.id, one.bank?.id, ...each].map((id) => (id ? ask(`rates/series/${id}`) : null)));
      if (later.firstChild === mine) drawHistory(later, one, night, bank, band);
    } catch (error) { if (later.firstChild === mine) later.replaceChildren(el("p", { class: "x-read" }, why(error), " ", again(() => open(one)))); }
  }
  await load();
}

const meter = (value) => { const dot = el("i"); dot.style.setProperty("left", `${value}%`); return el("span", { class: "x-meter", "aria-hidden": "true" }, dot); };
const PAD = 8;
function axis(most, width) {
  const step = most > 3 ? 1 : .5, x = (value) => PAD + value / most * (width - 2 * PAD), names = [];
  const each = width < 260 ? step * 2 : step;
  // The first and the last name stand inside the edge, so neither is cut.
  for (let value = 0; value <= most + 1e-9; value += each) { const ends = value === 0 ? "start" : value + each > most + 1e-9 && x(value) > width - 16 ? "end" : "middle"; names.push(svg("text", { x: ends === "start" ? 0 : ends === "end" ? width : x(value).toFixed(1), y: 13, "text-anchor": ends }, `${value}%`)); }
  return svg("svg", { width, height: 18, viewBox: `0 0 ${width} 18`, "aria-hidden": "true" }, names);
}
function level(one, most, width) {
  const x = (value) => PAD + value / most * (width - 2 * PAD), tall = 34, mid = tall / 2, lines = [];
  for (let value = 0; value <= most; value += 1) lines.push(svg("path", { class: "x-grid", d: `M${x(value).toFixed(1)} 0V${tall}` }));
  // The figure stands at the first free place: right of its dot, left of it, or past the central bank's marks.
  const shown = one.night?.value ?? one.bank?.value ?? 0, words = percent(shown), long = words.length * 7, dot = x(shown), marks = [dot, ...(one.bank ? [x(one.bank.value)] : []), ...(one.band ? [x(one.band.low), x(one.band.high)] : [])], ends = [Math.min(...marks) - 5, Math.max(...marks) + 5];
  const place = [dot + 14, dot - 14 - long, ends[1] + 7, ends[0] - 7 - long].find((from) => from >= 0 && from + long <= width && (from > ends[1] || from + long < ends[0])) ?? Math.min(dot + 14, width - long);
  return svg("svg", { width, height: tall, viewBox: `0 0 ${width} ${tall}`, "aria-hidden": "true" }, lines,
    one.band ? svg("rect", { class: "x-band", x: x(one.band.low).toFixed(1), y: mid - 6, width: Math.max(2, x(one.band.high) - x(one.band.low)).toFixed(1), height: 12, rx: 1.5 }) : null,
    one.night && one.bank && !one.apart ? svg("path", { class: "x-tie", d: `M${x(one.bank.value).toFixed(1)} ${mid}H${x(one.night.value).toFixed(1)}` }) : null,
    one.bank ? svg("rect", { class: `x-policy${one.apart ? " is-older" : ""}`, x: (x(one.bank.value) - 2).toFixed(1), y: mid - 10, width: 4, height: 20 }) : null,
    one.night ? svg("circle", { class: "x-point", cx: x(one.night.value).toFixed(1), cy: mid, r: 5.5 }) : null,
    svg("text", { x: place.toFixed(1), y: mid + 4.5 }, words));
}

// One market on one clock: its overnight rate inside the central bank's band, with the rate it is measured against, and
// the gap between the two on the days that have both.
export function drawHistory(holder, one, night, bank, band = []) {
  const main = (night || bank).observations, from = main[0][0], days = dayOf(main.at(-1)[0]) - dayOf(from) + 1, rate = one.bank && called(one.bank), the = one.bank && named(one.bank), Rate = rate && rate[0].toUpperCase() + rate.slice(1);
  const line = daily(main, from, days), set = night && bank ? (one.decided ? standing : daily)(bank.observations, from, days) : null, [low, high] = band.length === 2 ? band.map((edge) => daily(edge.observations, from, days)) : [], open = line.flatMap((value, n) => (value === null ? [] : [n]));
  const gaps = set ? line.map((value, n) => (value === null || set[n] === null ? null : +((value - set[n]) * 100).toFixed(2))) : null, both = gaps?.some((value) => value !== null);
  const y = heights(...[line, both && set, low, high].filter(Boolean)), z = both ? heights(gaps, [0]) : null, at = (n) => isoOf(dayOf(from) + n);
  const stops = moves(set && both ? set : night ? [] : line, open);
  const span = (values, say) => { const real = values.filter((value) => value !== null); return `${say(Math.min(...real))} to ${say(Math.max(...real))}`; };
  drawStrips(holder, {
    title: `${one.name}, day by day`, level: "h3", from, days, open, stops, label: `Day of ${one.name}\u2019s record`,
    lead: `${open.length} published days from ${longDate(from)}. ${night ? night.instrument.label : bank.instrument.label}${both ? `, against ${the}${one.decided ? ", which stands from one decision to the next" : ""}` : ""}.`,
    words: (n) => ({ title: `${night ? `Overnight ${one.money} cost` : "The base rate is"} ${percent(line[n])}${both && gaps[n] !== null ? `, ${Math.abs(gaps[n]) < .05 ? "exactly" : `${points(gaps[n])} ${gaps[n] > 0 ? "above" : "below"}`} ${the}` : ""}.`, text: [both && set[n] !== null ? `${Rate}: ${asSet(set[n])}.` : both ? `${Rate}: no figure for this day.` : "", low && low[n] !== null && high[n] !== null ? `The central bank\u2019s own band: ${asSet(low[n])} to ${asSet(high[n])}.` : ""].filter(Boolean).join(" ") }),
    rows: [
      { name: night ? "Overnight rate" : "Base rate", code: span(line, percent), tall: 150, marks: [low && ["x-spread", spans(low, high, y)], both && ["x-set", steps(set, y)], ["x-main", steps(line, y)]].filter(Boolean), said: (n) => ({ text: line[n] === null ? "No figure" : percent(line[n]), look: line[n] === null ? "none" : "even" }), moved: (a, b) => (line[a] === null || line[b] === null ? null : signedPoints((line[b] - line[a]) * 100)) },
      both && { name: "Against that rate", code: span(gaps, signedPoints), tall: 90, marks: [["x-low", bars(gaps, z, (value) => value < 0)], ["x-high", bars(gaps, z, (value) => value > 0)], ["x-nought", `M0 ${z(0)}h${days}`]], said: (n) => ({ text: gaps[n] === null ? "No figure" : signedPoints(gaps[n]), look: gaps[n] === null ? "none" : gaps[n] > 0 ? "tight" : "even" }), moved: (a, b) => (gaps[a] === null || gaps[b] === null ? null : signedPoints(gaps[b] - gaps[a])) },
    ].filter(Boolean),
    keys: [["x-main", night ? "Overnight rate" : "Base rate"], both && ["x-set", Rate], low && ["x-spread", "The central bank\u2019s own band"], both && ["x-high", `Above the ${rate}`], both && ["x-low", "Below it"]].filter(Boolean),
    foot: "A gap is a day without a published figure, weekends included. Nothing is filled in, and the two rates are compared only on days that both have.",
    more: [daysTable("Every day as a table", [night ? "Overnight rate" : "Base rate", both && Rate, both && "Gap", low && "Band, low", low && "Band, high"].filter(Boolean), open, (n) => [brief(at(n)), percent(line[n]), ...(both ? [set[n] === null ? "No figure" : asSet(set[n]), gaps[n] === null ? "No figure" : signedPoints(gaps[n])] : []), ...(low ? [low, high].map((edge) => (edge[n] === null ? "No figure" : asSet(edge[n]))) : [])]), termsOf(credits(night, bank, ...band))],
  });
}

// The days a central bank rate changed, found in its own values. No date is typed here.
export function moves(set, open) {
  const found = [];
  let before = null;
  set.forEach((value, n) => {
    if (value !== null && before !== null && value !== before) { const day = open.find((one) => one >= n); if (day !== undefined && !found.some((one) => one.n === day)) found.push({ n: day, label: `${value > before ? "up" : "down"} to ${asSet(value)}` }); }
    if (value !== null) before = value;
  });
  return found.slice(-7);
}
