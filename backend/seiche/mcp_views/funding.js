// One published day in words and in heights. The same sentences, figures and marked days as the front page's clock: every
// mark is one published observation, a missing day stays open, and no sentence is typed for a date.
const STRIPS = [["rate", "Overnight cash", "SOFR"], ["gap", "Against the Fed\u2019s rate", "SOFR minus IORB"], ["lent", "Borrowed overnight", "SOFR volume"],
  ["backstop", "Borrowed from the Fed", "SRF"], ["parked", "Parked at the Fed", "ON RRP"], ["treasury", "The Treasury\u2019s account", "TGA"], ["reserves", "Bank reserves, weekly", "average"]];
const percent = (value) => `${value.toFixed(2)}%`, tenths = (value) => +value.toFixed(1);
const points = (value) => `${tenths(Math.abs(value))} basis point${tenths(Math.abs(value)) === 1 ? "" : "s"}`;
const dollars = (billions) => (billions >= 1000 ? `$${(Math.round(billions / 10) / 100).toFixed(2)} trillion` : billions >= 100 ? `$${Math.round(billions)} billion`
  : billions >= 1 ? `$${billions.toFixed(1)} billion` : `$${Math.round(billions * 1000)} million`);
const short = (billions) => (billions >= 100 ? `$${Math.round(billions).toLocaleString("en-US")} bn` : billions >= 1 ? `$${billions.toFixed(1)} bn`
  : billions > 0 ? `$${Math.round(billions * 1000)} mn` : "None");
const seen = (values) => values.filter((value) => value !== null);

/** What one strip says on one day. A day without a figure says so, and a day the source has not reached yet says that. */
function figure(clock, id, n) {
  const value = clock[id][n];
  if (value === null || value === undefined) return [clock[id].slice(n).some((later) => later !== null) ? "No figure" : "Not out yet", "none"];
  if (id === "rate") return [percent(value), "even"];
  if (id === "gap") return [`${value > 0 ? "+" : value < 0 ? "\u2212" : ""}${tenths(Math.abs(value))} bp`, value > 0 ? "tight" : "even"];
  return [short(value), id === "backstop" && value >= 1 ? "tight" : "even"];
}

/** The lowest and highest figure a strip holds, so its height can be read without touching it. */
function reach(clock, id) {
  const values = seen(clock[id]), low = Math.min(...values), high = Math.max(...values);
  if (!values.length) return "no figure";
  if (id === "rate") return `${percent(low)} to ${percent(high)}`;
  if (id === "gap") return `${low < 0 ? "\u2212" : ""}${tenths(Math.abs(low))} to ${high > 0 ? "+" : ""}${tenths(high)} bp`;
  if (id === "backstop" || id === "parked") return `up to ${short(high)}`;
  return `${short(low).replace(" bn", "")} to ${short(high)}`;
}

const peak = (values, better) => values.reduce((best, value, n) => (value !== null && (best < 0 || better(value, values[best])) ? n : best), -1);
const highest = (values) => peak(values, (a, b) => a > b), lowest = (values) => peak(values, (a, b) => a < b);

function cost(clock, n) {
  const rate = clock.rate[n], gap = clock.gap[n];
  if (rate === null) return "No overnight rate was published for this day.";
  const start = `Overnight cash costs ${percent(rate)}`;
  if (gap === null) return `${start}.`;
  return gap === 0 ? `${start}, exactly what the Fed pays banks.` : `${start}, ${points(gap)} ${gap > 0 ? "more" : "less"} than the Fed pays banks.`;
}
function trade(clock, n) {
  const lent = clock.lent[n], low = clock.low[n], high = clock.high[n];
  return [lent !== null ? `${dollars(lent)} is borrowed against US Treasuries.` : "",
    low !== null && high !== null ? `98 of every 100 dollars cost between ${percent(low)} and ${percent(high)}.` : ""].filter(Boolean).join(" ");
}

/** The days worth stopping at, found in the record: the Fed's moves, the widest gap either way, the most borrowed from the
    Fed and the Treasury's fullest day. A newer record moves them. */
function stopsIn(clock) {
  const open = clock.rate.flatMap((value, n) => (value === null ? [] : [n])), found = [], resting = (n) => open.find((day) => day >= n);
  const add = (n, label, title, text) => {
    if (n === undefined || n < 0) return;
    const same = found.find((stop) => stop.n === n);
    if (same) same.text = title; else found.push({ n, label, title, text });
  };
  let before = null;
  clock.fed.forEach((value, n) => {
    if (value !== null && before !== null && value !== before) {
      const day = resting(n), prior = open.filter((one) => one < n).at(-1);
      add(day, value > before ? "Fed raises" : "Fed cuts", `The Fed ${value > before ? "raises" : "cuts"} what it pays banks from ${percent(before)} to ${percent(value)}.`,
        day !== undefined && prior !== undefined ? `Overnight cash moves from ${percent(clock.rate[prior])} to ${percent(clock.rate[day])}.` : "");
    }
    if (value !== null) before = value;
  });
  const wide = highest(clock.gap), most = highest(clock.backstop), full = highest(clock.treasury), cheap = lowest(clock.gap);
  const borrowed = most >= 0 && clock.backstop[most] >= 1 ? `Firms borrow ${dollars(clock.backstop[most])} from the Fed\u2019s repo facility, the most on this clock.` : "";
  if (wide >= 0 && clock.gap[wide] > 0) add(wide, "Widest gap", `Overnight cash costs ${points(clock.gap[wide])} more than the Fed pays banks, the widest gap on this clock.`, borrowed && most === wide ? borrowed : trade(clock, wide));
  if (borrowed && most !== wide) add(resting(most), "Fed lends", borrowed, cost(clock, most));
  if (full >= 0) {
    const reserves = clock.reserves[full];
    add(resting(full), "Treasury peak", `The Treasury\u2019s account reaches ${dollars(clock.treasury[full])}, its highest on this clock.`,
      reserves === null ? "" : `Bank reserves average ${dollars(reserves)} that week${reserves === clock.reserves[lowest(clock.reserves)] ? ", their lowest" : ""}.`);
  }
  if (cheap >= 0 && clock.gap[cheap] < 0) add(cheap, "Cheapest cash", `Overnight cash is at its cheapest against the Fed\u2019s rate on this clock, ${points(clock.gap[cheap])} below it.`, trade(clock, cheap));
  return found.sort((a, b) => a.n - b.n);
}

/** One day in words. A marked day says why it is marked. */
const wordsOn = (clock, n, marked) => { const stop = marked.find((one) => one.n === n); return stop ? [stop.title, stop.text] : [cost(clock, n), trade(clock, n)]; };

// ------------------------------------------------------------------ one day is one unit wide, a strip is 100 high
const heights = (...all) => { const values = all.flatMap(seen), low = Math.min(...values), high = Math.max(...values); return (value) => +(94 - ((value - low) / (high - low || 1)) * 88).toFixed(2); };
/** One mark for each day, joined only to the day beside it. */
const steps = (values, y) => values.map((value, n) => (value === null ? "" : `${n && values[n - 1] !== null ? `V${y(value)}` : `M${n} ${y(value)}`}h1`)).join("");
/** One bar for each day, from nought. */
const bars = (values, y, keep = () => true) => values.map((value, n) => (value === null || value === 0 || !keep(value) ? "" : `M${n} ${y(0)}h1V${y(value)}h-1z`)).join("");
/** One block for each day, from the 1st to the 99th of every 100 dollars. */
const spans = (low, high, y) => low.map((value, n) => (value === null || high[n] === null ? "" : `M${n} ${y(value)}h1V${y(high[n])}h-1z`)).join("");
