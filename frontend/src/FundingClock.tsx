/**
 * The front page's instrument: dollar funding, one strip above another, on one clock.
 *
 * It draws the board the desk below has already read, so it appears with the page and moves forward when the live answer
 * arrives. The frame, its labels and its heights are there from the first paint: nothing on the page shifts.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import type { CSSProperties, KeyboardEvent, PointerEvent } from "react";
import { useBoardFeed } from "./boardFeed";
import {
  STRIPS, above, at, bars, between, dayText, heights, isPublic, months, nearest, reach, readClock, said, spans, steps, stops, wordsOn,
  type Clock, type StripId,
} from "./fundingDays";
import "./funding-clock.css";

function shapes(clock: Clock, id: StripId): [look: string, path: string][] {
  if (id === "rate") {
    const y = heights(clock.low, clock.high, clock.fed);
    return [["fc-span", spans(clock.low, clock.high, y)], ["fc-fed", steps(clock.fed, y)], ["fc-rate", steps(clock.rate, y)]];
  }
  if (id === "gap" || id === "backstop" || id === "parked") {
    const y = heights(clock[id], [0]), nought: [string, string] = ["fc-nought", `M0 ${y(0)}h${clock.days}`];
    if (id === "gap") return [["fc-even", bars(clock.gap, y, (value) => value < 0)], ["fc-tight", bars(clock.gap, y, (value) => value > 0)], nought];
    return [[id === "backstop" ? "fc-tight" : "fc-even", bars(clock[id], y)], nought];
  }
  return [["fc-line", steps(clock[id], heights(clock[id]))]];
}

function Strip({ clock, id }: { clock: Clock; id: StripId }) {
  const drawn = useMemo(() => shapes(clock, id), [clock, id]);
  return <svg viewBox={`0 0 ${clock.days} 100`} preserveAspectRatio="none" aria-hidden="true">{drawn.map(([look, path]) => <path key={look} className={look} d={path}/>)}</svg>;
}

const COLUMNS = ["Overnight cash (SOFR)", "98 of every 100 dollars", "The Fed pays banks (IORB)", "Gap", "Borrowed overnight (SOFR volume)", "Borrowed from the Fed (Standing Repo Facility)", "Parked at the Fed (overnight reverse repo)", "The Treasury\u2019s account (TGA), start of day", "Bank reserves, week\u2019s average"];
function Days({ clock }: { clock: Clock }) {
  const [open, setOpen] = useState(false);
  const rate = (value: number | null) => (value === null ? "No figure" : `${value.toFixed(2)}%`);
  return <details className="fc-days" onToggle={(event) => setOpen(event.currentTarget.open)}><summary>Every day as a table</summary>
    {open && <div className="fc-scroll" role="region" aria-label="Every published day, newest first" tabIndex={0}><table>
      <thead><tr><th scope="col">Day</th>{COLUMNS.map((name) => <th scope="col" key={name}>{name}</th>)}</tr></thead>
      <tbody>{[...clock.open].reverse().map((n) => <tr key={n}><th scope="row">{dayText(at(clock.from, n))}</th>
        <td>{rate(clock.rate[n])}</td><td>{clock.low[n] === null || clock.high[n] === null ? "No figure" : `${rate(clock.low[n])} to ${rate(clock.high[n])}`}</td><td>{rate(clock.fed[n])}</td>
        {(["gap", "lent", "backstop", "parked", "treasury", "reserves"] as const).map((id) => <td key={id}>{said(clock, id, n).text}</td>)}</tr>)}</tbody>
    </table></div>}
  </details>;
}

const EMPTY = {
  loading: { date: "\u00a0", title: "Reading the published days.", text: "" },
  withheld: { date: "Withheld", title: "The funding desk is withheld today.", text: "Its sources are waiting for a review of reuse rights. A withheld reading is not a calm, zero or last-known reading." },
  failed: { date: "No record", title: "The published record did not load.", text: "Nothing is drawn in its place. Reload the page to try again." },
} as const;

export default function FundingClock() {
  const { state, board } = useBoardFeed();
  const clock = useMemo(() => (board ? readClock(board) : null), [board]);
  const marked = useMemo(() => (clock ? stops(clock) : []), [clock]);
  const [chosen, setChosen] = useState<string | null>(null);
  const [peek, setPeek] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);
  const plot = useRef<HTMLDivElement>(null);

  // A chosen day keeps its date when a newer record arrives; otherwise the newest day is the one shown.
  const newest = clock ? clock.open[clock.open.length - 1] : 0;
  const kept = clock && chosen !== null && between(clock.from, chosen) >= 0 ? nearest(clock, between(clock.from, chosen)) : newest;
  const n = clock && peek !== null ? nearest(clock, peek) : kept;
  const choose = (day: number) => { if (clock) { setPeek(null); setChosen(day === newest ? null : at(clock.from, day)); } };

  useEffect(() => {
    if (!playing || !clock) return;
    const next = clock.open[clock.open.indexOf(kept) + 1];
    if (next === undefined) { setPlaying(false); return; }
    const timer = window.setTimeout(() => choose(next), marked.some((stop) => stop.n === kept) ? 2600 : 70);
    return () => window.clearTimeout(timer);
  });

  const under = (event: PointerEvent) => {
    const box = plot.current?.getBoundingClientRect();
    const part = box ? (event.clientX - box.left) / box.width : -1;
    return clock && part >= 0 && part < 1 ? Math.floor(part * clock.days) : null;
  };
  // A mouse previews the day under it and goes back to the chosen one. A press, or a finger's drag, chooses.
  const move = (event: PointerEvent) => {
    if (playing || !clock) return;
    const day = under(event);
    if (event.pointerType === "mouse" && !event.buttons) setPeek(day);
    else if (day !== null) choose(nearest(clock, day));
  };
  const press = (event: PointerEvent) => { const day = under(event); setPlaying(false); if (clock && day !== null) choose(nearest(clock, day)); };
  const key = (event: KeyboardEvent) => {
    if (!clock) return;
    const place = clock.open.indexOf(kept), last = clock.open.length - 1;
    const to = ({ ArrowLeft: place - 1, ArrowDown: place - 1, ArrowRight: place + 1, ArrowUp: place + 1, PageDown: place - 5, PageUp: place + 5, Home: 0, End: last } as Record<string, number>)[event.key];
    if (to === undefined) return;
    event.preventDefault(); setPlaying(false); choose(clock.open[Math.max(0, Math.min(last, to))]);
  };
  const play = () => { if (!clock) return; if (!playing && kept === newest) choose(clock.open[0]); setPlaying(!playing); };

  const words = clock ? wordsOn(clock, n, marked) : EMPTY[state === "loading" ? "loading" : state === "withheld" || (board && !isPublic(board)) ? "withheld" : "failed"];
  const moves = marked.filter((stop) => stop.kind === "fed").length, over = clock ? above(clock) : null;
  const published = clock ? new Date(clock.published) : null, none = state === "loading" ? "\u00a0" : words.date;
  return <>
    <figure className={`fc fc-figure${clock ? " fc-drawn" : ""}`} aria-busy={state === "loading"} style={{ "--days": clock?.days ?? 180, "--day": n } as CSSProperties}>
      <div className="fc-now"><strong className="fc-date">{words.date}</strong>
        <button type="button" className="fc-play" onClick={play} disabled={!clock}>{playing ? "Stop" : "Play the days"}</button>
        <p className="fc-title">{words.title}</p><p className="fc-text">{words.text}</p></div>
      <div className="fc-board" onPointerMove={move} onPointerLeave={() => setPeek(null)} onPointerDown={press} onKeyDown={key}
        {...(clock ? { role: "slider", tabIndex: 0, "aria-label": "Day of the published record", "aria-valuemin": 1, "aria-valuemax": clock.open.length,
          "aria-valuenow": clock.open.indexOf(n) + 1, "aria-valuetext": `${words.date}. ${words.title} ${words.text}` } : {})}>
        <div className="fc-row fc-months"><b/><div className="fc-plot" ref={plot}>{clock && <>
          {months(clock).map((month) => <span key={month.n} style={{ left: `${(month.n / clock.days) * 100}%` }}>{month.name}</span>)}
          {marked.map((stop) => <u key={stop.n} style={{ left: `${((stop.n + 0.5) / clock.days) * 100}%` }}/>)}</>}</div><span/></div>
        {STRIPS.map(({ id, name, code }) => { const now = clock ? said(clock, id, n) : null; return <div className={`fc-row fc-${id}`} key={id}>
          <b>{name}<small>{code}{clock && <>, <span>{reach(clock, id)}</span></>}</small></b>
          <div className="fc-plot">{clock && <Strip clock={clock} id={id}/>}</div>
          <span className={`fc-said ${now?.look ?? "none"}`}>{now?.text ?? ""}</span></div>; })}
      </div>
      <div className="fc-stops">{clock && marked.map((stop) => <button type="button" key={stop.n} aria-pressed={stop.n === n} onClick={() => { setPlaying(false); choose(stop.n); }}><b>{dayText(at(clock.from, stop.n), false)}</b> {stop.label}</button>)}</div>
      <p className="fc-key"><span><i className="fc-rate"/>What overnight cash costs</span><span><i className="fc-span"/>98 of every 100 dollars</span><span><i className="fc-fed"/>What the Fed pays banks</span><span><i className="fc-tight"/>Cash costs more than that, or comes from the Fed</span></p>
      <figcaption>A gap is a day without a published figure, weekends included. Nothing is filled in. Sources: Federal Reserve Bank of New York, Federal Reserve Board and US Treasury. Seiche is independent of them.</figcaption>
      {clock && <><Days clock={clock}/><details className="fc-terms"><summary>Sources and terms</summary><ul>{clock.notices.map((one) => <li key={one.source}><b>{one.source}.</b> {one.text} {one.href && <a href={one.href}>Terms</a>}</li>)}</ul></details></>}
    </figure>
    <div className="fc-side"><dl className="fc-facts">
      <div><dt>Newest overnight rate</dt><dd>{clock ? dayText(at(clock.from, newest)) : none}</dd></div>
      <div><dt>Record published</dt><dd>{published ? `${dayText(published.toISOString().slice(0, 10))}, ${published.toISOString().slice(11, 16)} UTC` : none}</dd></div>
      <div><dt>Days cash cost more than the Fed pays</dt><dd>{over ? `${over.days} of ${over.of}` : none}</dd></div>
      <div><dt>Moves by the Fed on this clock</dt><dd>{clock ? moves || "None" : none}</dd></div>
    </dl><h2>How to read it</h2>
    <p>Banks can leave spare cash at the Fed and earn its rate. On the amber days, cash borrowed overnight cost more than that rate, so it was worth more in the market than at the Fed. <a href="/questions/why-sofr-above-iorb/">Why that happens</a></p></div>
  </>;
}
