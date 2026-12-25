/**
 * Six months of dollar funding on one clock: what overnight cash cost, how much changed hands, and where cash sat.
 *
 * Every mark is one published observation from the public board. Nothing is filled, carried forward or joined across a
 * missing day. Bank reserves are published as the average of the seven days that end on a Wednesday, so they span them.
 * The board is refused whole when its rights record does not call the desk public, or when a column does not hold.
 */
type Row = Record<string, any>;
export type Series = (number | null)[];
export type Notice = { source: string; text: string; href: string | null };
export type Clock = {
  from: string; days: number; published: string;
  /** The days that have an overnight rate. The pointer rests only on these. */
  open: number[];
  low: Series; rate: Series; high: Series; fed: Series; gap: Series;
  lent: Series; backstop: Series; parked: Series; treasury: Series; reserves: Series;
  notices: Notice[];
};
export type Stop = { n: number; kind: "fed" | "wide" | "lent" | "treasury" | "cheap"; label: string; title: string; text: string };

export const STRIPS = [
  { id: "rate", name: "Overnight cash", code: "SOFR" },
  { id: "gap", name: "Against the Fed\u2019s rate", code: "SOFR minus IORB" },
  { id: "lent", name: "Borrowed overnight", code: "SOFR volume" },
  { id: "backstop", name: "Borrowed from the Fed", code: "SRF" },
  { id: "parked", name: "Parked at the Fed", code: "ON RRP" },
  { id: "treasury", name: "The Treasury\u2019s account", code: "TGA" },
  { id: "reserves", name: "Bank reserves, weekly", code: "average" },
] as const;
export type StripId = (typeof STRIPS)[number]["id"];

const DAY = 86_400_000;
const ISO = /^\d{4}-\d{2}-\d{2}$/;
const time = (iso: string) => Date.parse(`${iso}T00:00:00Z`);
export const at = (from: string, n: number) => new Date(time(from) + n * DAY).toISOString().slice(0, 10);
export const between = (from: string, to: string) => Math.round((time(to) - time(from)) / DAY);
export const dayText = (iso: string, year = true) => new Date(time(iso)).toLocaleDateString("en-GB", {
  day: "numeric", month: "short", ...(year ? { year: "numeric" } : {}), timeZone: "UTC",
});

export const isPublic = (board: unknown): boolean => {
  const { rights_projection: rights, engines } = (board ?? {}) as Row;
  return rights?.engines?.money_market?.status === "public" && engines?.money_market?.publication_projection?.status === "public";
};

/** One published chart as dated rows, or null when a column is missing, a date runs backwards or a value is not a number. */
function observations(chart: unknown, names: readonly string[]): Map<string, Row> | null {
  const { columns, rows } = (chart ?? {}) as Row;
  if (!Array.isArray(columns) || !Array.isArray(rows) || rows.length < 2) return null;
  const where = ["date", ...names].map((name) => columns.indexOf(name));
  if (where.includes(-1)) return null;
  const read = new Map<string, Row>();
  let last = "";
  for (const row of rows) {
    const [date, ...values] = where.map((index) => row?.[index]);
    if (typeof date !== "string" || !ISO.test(date) || date <= last) return null;
    if (values.some((value) => value !== null && !Number.isFinite(value))) return null;
    read.set(date, Object.fromEntries(names.map((name, i) => [name, values[i]])));
    last = date;
  }
  return read;
}

const NOTICES = /New York|NY Fed|H\.4\.1|PRATES|Daily Treasury/;
const noticesOf = (desk: Row): Notice[] => (Array.isArray(desk.legal_notices) ? desk.legal_notices : [])
  .filter((one: Row) => typeof one?.source === "string" && NOTICES.test(one.source))
  .map((one: Row) => ({
    source: one.source,
    text: [one.attribution, one.non_affiliation, one.third_party_data].filter((part) => typeof part === "string").join(" "),
    href: typeof one.terms_url === "string" && one.terms_url.startsWith("https://") ? one.terms_url : null,
  }));

export function readClock(board: unknown): Clock | null {
  const { engines, generated_at: published } = (board ?? {}) as Row;
  const desk = engines?.money_market;
  if (!isPublic(board) || desk?.ok !== true || typeof published !== "string" || !Number.isFinite(Date.parse(published))) return null;
  const policy = observations(desk.charts?.policy, ["sofr_pct", "iorb_pct", "sofr_minus_iorb_bp"]);
  const trades = observations(desk.charts?.sofr_distribution, ["p01_pct", "rate_pct", "p99_pct", "volume_b"]);
  const balances = observations(desk.charts?.liquidity, ["reserves_b", "tga_b", "on_rrp_b", "srf_b"]);
  if (!policy || !trades || !balances) return null;

  // The clock runs over the days all three charts can cover, to the newest day of any of them.
  const charts = [policy, trades, balances].map((chart) => [...chart.keys()]);
  const from = charts.map((dates) => dates[0]).sort().at(-1)!, to = charts.map((dates) => dates.at(-1)!).sort().at(-1)!;
  const days = between(from, to) + 1;
  if (days < 28 || days > 1000) return null;
  const series = (chart: Map<string, Row>, name: string): Series => Array.from({ length: days }, (_, n) => chart.get(at(from, n))?.[name] ?? null);

  const rate = series(trades, "rate_pct"), open = rate.flatMap((value, n) => (value === null ? [] : [n]));
  // Two charts carry the same rate. If they disagree, neither is drawn.
  if (open.length < 10 || series(policy, "sofr_pct").some((value, n) => value !== null && rate[n] !== null && Math.abs(value - rate[n]!) > 0.0051)) return null;
  const reserves: Series = Array(days).fill(null);
  for (const [date, row] of balances) {
    if (row.reserves_b === null) continue;
    for (let end = between(from, date), n = Math.max(0, end - 6); n <= end; n += 1) reserves[n] = row.reserves_b;
  }
  return {
    from, days, published, open, rate, reserves, notices: noticesOf(desk),
    low: series(trades, "p01_pct"), high: series(trades, "p99_pct"), lent: series(trades, "volume_b"),
    fed: series(policy, "iorb_pct"), gap: series(policy, "sofr_minus_iorb_bp"),
    treasury: series(balances, "tga_b"), parked: series(balances, "on_rrp_b"), backstop: series(balances, "srf_b"),
  };
}

const percent = (value: number) => `${value.toFixed(2)}%`;
const tenths = (value: number) => +value.toFixed(1);
const points = (value: number) => `${tenths(Math.abs(value))} basis point${tenths(Math.abs(value)) === 1 ? "" : "s"}`;
/** An amount the source gives in billions, in words for a sentence. */
export const dollars = (billions: number) => (billions >= 1000 ? `$${(Math.round(billions / 10) / 100).toFixed(2)} trillion` : billions >= 100 ? `$${Math.round(billions)} billion`
  : billions >= 1 ? `$${billions.toFixed(1)} billion` : `$${Math.round(billions * 1000)} million`);
const short = (billions: number) => (billions >= 100 ? `$${Math.round(billions).toLocaleString("en-US")} bn` : billions >= 1 ? `$${billions.toFixed(1)} bn`
  : billions > 0 ? `$${Math.round(billions * 1000)} mn` : "None");

/** What one strip says on one day. A day without a figure says so, and a day the source has not reached yet says that. */
export function said(clock: Clock, id: StripId, n: number): { text: string; look: "tight" | "even" | "none" } {
  const value = clock[id][n];
  if (value === null || value === undefined) return { text: clock[id].slice(n).some((later) => later !== null) ? "No figure" : "Not out yet", look: "none" };
  if (id === "rate") return { text: percent(value), look: "even" };
  if (id === "gap") return { text: `${value > 0 ? "+" : value < 0 ? "\u2212" : ""}${tenths(Math.abs(value))} bp`, look: value > 0 ? "tight" : "even" };
  return { text: short(value), look: id === "backstop" && value >= 1 ? "tight" : "even" };
}

const seen = (values: Series) => values.filter((value): value is number => value !== null);
/** The lowest and highest figure a strip holds, so its height can be read without touching it. */
export function reach(clock: Clock, id: StripId): string {
  const values = seen(clock[id]), low = Math.min(...values), high = Math.max(...values);
  if (id === "rate") return `${percent(low)} to ${percent(high)}`;
  if (id === "gap") return `${low < 0 ? "\u2212" : ""}${tenths(Math.abs(low))} to ${high > 0 ? "+" : ""}${tenths(high)} bp`;
  if (id === "backstop" || id === "parked") return `up to ${short(high)}`;
  return `${short(low).replace(" bn", "")} to ${short(high)}`;
}

/** On how many of the days with both rates cash cost more than the Fed pays banks. */
export const above = (clock: Clock) => ({ days: seen(clock.gap).filter((value) => value > 0).length, of: seen(clock.gap).length });

const peak = (values: Series, better: (a: number, b: number) => boolean) => values.reduce<number>((best, value, n) => (
  value !== null && (best < 0 || better(value, values[best]!)) ? n : best), -1);
const highest = (values: Series) => peak(values, (a, b) => a > b);
const lowest = (values: Series) => peak(values, (a, b) => a < b);

function cost(clock: Clock, n: number): string {
  const rate = clock.rate[n], gap = clock.gap[n];
  if (rate === null) return "No overnight rate was published for this day.";
  const start = `Overnight cash costs ${percent(rate)}`;
  if (gap === null) return `${start}.`;
  return gap === 0 ? `${start}, exactly what the Fed pays banks.` : `${start}, ${points(gap)} ${gap > 0 ? "more" : "less"} than the Fed pays banks.`;
}

function trade(clock: Clock, n: number): string {
  const lent = clock.lent[n], low = clock.low[n], high = clock.high[n];
  return [lent !== null ? `${dollars(lent)} is borrowed against US Treasuries.` : "",
    low !== null && high !== null ? `98 of every 100 dollars cost between ${percent(low)} and ${percent(high)}.` : ""].filter(Boolean).join(" ");
}

/**
 * The days worth stopping at, found in the record itself: the Fed's moves, the widest gap either way, the most borrowed
 * from the Fed, and the Treasury's fullest day. A newer record moves them; no sentence is typed for a date.
 */
export function stops(clock: Clock): Stop[] {
  const found: Stop[] = [], resting = (n: number) => clock.open.find((day) => day >= n);
  const add = (kind: Stop["kind"], day: number | undefined, label: string, title: string, text: string) => {
    if (day === undefined || day < 0) return;
    const same = found.find((stop) => stop.n === day);
    if (same) same.text = title; else found.push({ n: day, kind, label, title, text });
  };
  let before: number | null = null;
  clock.fed.forEach((value, n) => {
    if (value !== null && before !== null && value !== before) {
      const day = resting(n), prior = clock.open.filter((one) => one < n).at(-1);
      add("fed", day, value > before ? "Fed raises" : "Fed cuts",
        `The Fed ${value > before ? "raises" : "cuts"} what it pays banks from ${percent(before)} to ${percent(value)}.`,
        day !== undefined && prior !== undefined ? `Overnight cash moves from ${percent(clock.rate[prior]!)} to ${percent(clock.rate[day]!)}.` : "");
    }
    if (value !== null) before = value;
  });
  const wide = highest(clock.gap), most = highest(clock.backstop), full = highest(clock.treasury), cheap = lowest(clock.gap);
  const borrowed = most >= 0 && clock.backstop[most]! >= 1 ? `Firms borrow ${dollars(clock.backstop[most]!)} from the Fed\u2019s repo facility, the most on this clock.` : "";
  if (wide >= 0 && clock.gap[wide]! > 0) {
    add("wide", wide, "Widest gap", `Overnight cash costs ${points(clock.gap[wide]!)} more than the Fed pays banks, the widest gap on this clock.`, borrowed && most === wide ? borrowed : trade(clock, wide));
  }
  if (borrowed && most !== wide) add("lent", resting(most), "Fed lends", borrowed, cost(clock, most));
  if (full >= 0) {
    const reserves = clock.reserves[full], least = lowest(clock.reserves);
    add("treasury", resting(full), "Treasury peak", `The Treasury\u2019s account reaches ${dollars(clock.treasury[full]!)}, its highest on this clock.`,
      reserves === null ? "" : reserves === clock.reserves[least] ? `Bank reserves average ${dollars(reserves)} that week, their lowest.` : `Bank reserves average ${dollars(reserves)} that week.`);
  }
  if (cheap >= 0 && clock.gap[cheap]! < 0) add("cheap", cheap, "Cheapest cash", `Overnight cash is at its cheapest against the Fed\u2019s rate on this clock, ${points(clock.gap[cheap]!)} below it.`, trade(clock, cheap));
  return found.sort((a, b) => a.n - b.n);
}

/** One day in words. A marked day says why it is marked. */
export function wordsOn(clock: Clock, n: number, marked: Stop[] = stops(clock)): { iso: string; date: string; title: string; text: string } {
  const iso = at(clock.from, n), stop = marked.find((one) => one.n === n);
  return { iso, date: dayText(iso), title: stop?.title ?? cost(clock, n), text: stop?.text ?? trade(clock, n) };
}

/** The open day nearest to a point on the clock. */
export const nearest = (clock: Clock, n: number) => clock.open.reduce((best, day) => (Math.abs(day - n) < Math.abs(best - n) ? day : best), clock.open[0]);

/** The first of each month, left out where it would touch the edge. */
export function months(clock: Clock): { n: number; name: string }[] {
  const out: { n: number; name: string }[] = [];
  for (let n = 0; n < clock.days - 8; n += 1) {
    const iso = at(clock.from, n);
    if (iso.endsWith("-01")) out.push({ n, name: new Date(time(iso)).toLocaleDateString("en-GB", { month: "short", timeZone: "UTC" }) });
  }
  return out;
}

// ------------------------------------------------------------------ the drawing: one day is one unit wide, a strip 100 high

type Height = (value: number) => number;
export function heights(...all: Series[]): Height {
  const values = all.flatMap(seen), low = Math.min(...values), high = Math.max(...values);
  return (value) => +(94 - ((value - low) / (high - low || 1)) * 88).toFixed(2);
}
/** One mark for each day, joined only to the day beside it. */
export function steps(values: Series, y: Height): string {
  return values.map((value, n) => (value === null ? "" : `${n && values[n - 1] !== null ? `V${y(value)}` : `M${n} ${y(value)}`}h1`)).join("");
}
/** One bar for each day, from nought. */
export const bars = (values: Series, y: Height, keep: (value: number) => boolean = () => true): string => values
  .map((value, n) => (value === null || value === 0 || !keep(value) ? "" : `M${n} ${y(0)}h1V${y(value)}h-1z`)).join("");
/** One block for each day, from the 1st to the 99th percentile. */
export const spans = (low: Series, high: Series, y: Height): string => low
  .map((value, n) => (value === null || high[n] === null ? "" : `M${n} ${y(value)}h1V${y(high[n]!)}h-1z`)).join("");
