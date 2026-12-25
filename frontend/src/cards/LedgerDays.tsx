/**
 * The sealed ledger, day by day: one column for each day, as tall as the number of readings sealed for it. The bright
 * part of a column was also handed to time calendars outside; the rest rests on the chain alone. A pointer or the
 * arrow keys read one day, and leaving the drawing gives the whole again. Nothing here moves by itself.
 */
import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { Any } from "../lib";

const HIGH = 96, FOOT = 22;
type Day = { iso: string; all: number; outside: number };

const dayNumber = (iso: string) => Date.parse(`${iso}T00:00:00Z`) / 864e5;
const isoOf = (day: number) => new Date(day * 864e5).toISOString().slice(0, 10);
const words = (iso: string) => new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
const month = (iso: string) => new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", { month: "short", timeZone: "UTC" });

/** Whether something outside the chain speaks for a reading's date. An older service only says that a file is stored. */
export const handedOver = (entry: Any): boolean => (entry.proof ? entry.proof !== "none" : Boolean(entry.anchored));

/** Every day from the first entry to the last, the empty ones too. */
export function byDay(entries: Any[]): Day[] {
  const numbers = entries.map((entry) => dayNumber(entry.pit_date)), first = Math.min(...numbers), last = Math.max(...numbers);
  const days: Day[] = Array.from({ length: last - first + 1 }, (_, at) => ({ iso: isoOf(first + at), all: 0, outside: 0 }));
  entries.forEach((entry, at) => { const day = days[numbers[at] - first]; day.all += 1; if (handedOver(entry)) day.outside += 1; });
  return days;
}

/** What the ledger holds, in two sentences counted from its own entries. */
export function ledgerWords(entries: Any[]): string {
  const line = [...entries].sort((a, b) => a.seq - b.seq), handed = line.filter(handedOver), rest = line.length - handed.length;
  const unbroken = line.slice(0, handed.length).every(handedOver), count = (n: number) => n.toLocaleString("en-US");
  const outside = !handed.length ? "None of them was handed to a public time calendar yet."
    : !rest ? "All of them were also handed to public time calendars."
      : unbroken ? `The first ${count(handed.length)}, up to ${words(handed[handed.length - 1].pit_date)}, were also handed to public time calendars; the ${count(rest)} after them were not.`
        : `${count(handed.length)} of them were also handed to public time calendars; ${count(rest)} were not.`;
  return `${count(line.length)} readings since ${words(line[0].pit_date)}, each one carrying the fingerprint of the one before it. ${outside}`;
}

function told({ iso, all, outside }: Day): string {
  if (!all) return `${words(iso)}: no reading.`;
  const many = all === 1 ? "one reading" : `${all} readings`;
  return `${words(iso)}: ${many}, ${outside === all ? "chained and handed to outside time calendars" : outside ? `chained, ${outside} of them handed to outside time calendars` : "chained, not handed to a time calendar"}.`;
}

export default function LedgerDays({ entries }: { entries: Any[] }) {
  const days = useMemo(() => byDay(entries), [entries]), whole = useMemo(() => ledgerWords(entries), [entries]);
  const [on, setOn] = useState<number | null>(null), [aloud, setAloud] = useState(true), [width, setWidth] = useState(0);
  const plot = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const node = plot.current;
    if (!node) return;
    const watch = new ResizeObserver(() => setWidth(Math.round(node.clientWidth)));
    watch.observe(node);
    return () => watch.disconnect();
  }, []);

  const unit = (HIGH - 4) / Math.max(...days.map((day) => day.all)), step = width / days.length, thick = Math.max(1, step * 0.62);
  const column = (at: number, from: number, to: number) => `M${((at + 0.5) * step).toFixed(2)} ${(HIGH - from * unit).toFixed(1)}V${(HIGH - to * unit).toFixed(1)}`;
  const under = (event: PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    setAloud(false);
    setOn(Math.min(days.length - 1, Math.max(0, Math.floor(((event.clientX - box.left) / box.width) * days.length))));
  };
  const keys = (event: KeyboardEvent<SVGSVGElement>) => {
    const from = on ?? days.length, to = { ArrowLeft: from - 1, ArrowDown: from - 1, ArrowRight: from + 1, ArrowUp: from + 1, Home: 0, End: days.length - 1 }[event.key];
    if (to === undefined) return;
    event.preventDefault();
    setAloud(true);
    setOn(Math.min(days.length - 1, Math.max(0, to)));
  };

  return (
    <div className="ledger">
      <p className="ledger-read" aria-live={aloud ? "polite" : "off"}>
        <span className="ledger-room" aria-hidden="true">{whole}</span>
        <span>{on === null ? whole : told(days[on])}</span>
      </p>
      <ul className="ledger-key">
        <li><i className="is-outside" aria-hidden="true" />Chained, and handed to outside time calendars</li>
        <li><i className="is-chained" aria-hidden="true" />Chained only</li>
      </ul>
      <div className="ledger-plot" ref={plot} style={{ height: HIGH + FOOT }}>
        {width > 0 && (
          <svg
            width={width} height={HIGH + FOOT} viewBox={`0 0 ${width} ${HIGH + FOOT}`} tabIndex={0}
            role="application" aria-roledescription="drawing"
            aria-label={`Sealed readings by day, ${days.length} days. The arrow keys read one day.`}
            onPointerMove={under} onPointerDown={under}
            onPointerLeave={(event) => { if (event.pointerType !== "touch") setOn(null); }}
            onKeyDown={keys} onBlur={() => setOn(null)}
          >
            <path className="is-base" d={`M0 ${HIGH + 0.5}H${width}`} />
            <path className="is-chained" strokeWidth={thick} d={days.map((day, at) => (day.all > day.outside ? column(at, day.outside, day.all) : "")).join("") || "M0 0"} />
            <path className="is-outside" strokeWidth={thick} d={days.map((day, at) => (day.outside ? column(at, 0, day.outside) : "")).join("") || "M0 0"} />
            {on !== null && <path className="is-read" strokeWidth={thick} d={column(on, 0, Math.max(days[on].all, 0.2))} />}
            {days.map((day, at) => (day.iso.endsWith("-01") ? <text key={day.iso} x={(at * step).toFixed(1)} y={HIGH + 17}>{month(day.iso)}</text> : null))}
          </svg>
        )}
      </div>
    </div>
  );
}
