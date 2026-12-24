// Dated strips, one above another, on one clock. A row is one measure, a column is one day, and one line marks the
// chosen day through all of them. A day can be held, and every row then also says how far it moved since that day.
// The caller reads the source and says what each row draws and says, so a strip holds nothing its source does not.
import { el, svg } from "./dom.js";

const SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const dayOf = (iso) => Date.parse(`${iso}T00:00:00Z`) / 864e5;
export const isoOf = (n) => new Date(n * 864e5).toISOString().slice(0, 10);
export const brief = (iso, year = true) => { const [y, m, d] = iso.split("-").map(Number); return `${d} ${SHORT[m - 1]}${year ? ` ${y}` : ""}`; };

// Dated values as one value for each day of the clock, null where the source has none.
export function daily(pairs, from, days) {
  const first = dayOf(from), line = Array(days).fill(null);
  for (const [iso, value] of pairs) { const n = dayOf(iso) - first; if (n >= 0 && n < days && Number.isFinite(value)) line[n] = value; }
  return line;
}

// A rate set by decision stands until the next one: each day carries the latest decision on or before it.
export function standing(pairs, from, days) {
  const first = dayOf(from), set = pairs.map(([iso, value]) => [dayOf(iso) - first, value]).filter(([, value]) => Number.isFinite(value)).sort((a, b) => a[0] - b[0]);
  return Array.from({ length: days }, (_, n) => set.findLast(([day]) => day <= n)?.[1] ?? null);
}

// The first of each month, thinned until the names have room, with the year at each January and at the start.
export function monthsOn(from, days, room) {
  const first = dayOf(from), all = [];
  for (let n = 0; n < days - 6; n += 1) { const iso = isoOf(first + n); if (iso.endsWith("-01")) all.push({ n, month: Number(iso.slice(5, 7)), year: iso.slice(0, 4) }); }
  const step = [1, 2, 3, 6].find((one) => all.length / one * 46 <= room) || 12;
  return all.filter((one) => (one.month - 1) % step === 0).map((one, i) => ({ n: one.n, name: one.month === 1 || i === 0 && days > 300 ? `${SHORT[one.month - 1]} ${one.year}` : SHORT[one.month - 1] }));
}

// rows: { name, code, tall, marks: [[look, path]], said(n) -> { text, look }, moved(from, to) -> words or null }.
// A path is drawn one unit a day wide and 100 high, as the front page draws it. open: the days the line can rest on.
export function drawStrips(holder, { title, level = "h2", lead, from, days, open, rows, words, stops = [], start = null, keys = [], foot, more = [], label }) {
  const first = dayOf(from), at = (n) => isoOf(first + n), long = days > 300, nearest = (n) => open.reduce((best, one) => (Math.abs(one - n) < Math.abs(best - n) ? one : best), open[0]);
  let chosen = start === null ? open.at(-1) : nearest(start), shown = chosen, held = null, timer = 0;
  const date = el("strong", { class: "x-date" }), says = el("p", { class: "x-says" }), also = el("p", { class: "x-also" });
  const play = el("button", { type: "button", class: "x-go", text: "Play the days", onclick: () => (timer ? stop() : run()) });
  const hold = el("button", { type: "button", class: "x-hold", "aria-pressed": "false", text: "Compare from this day", onclick: () => { held = held === null ? chosen : null; tell(); } });
  const months = el("div", { class: "x-lane" });
  const board = el("div", { class: "x-dated", role: "slider", tabindex: "0", "aria-label": label || "Day of the published record", "aria-valuemin": "1", "aria-valuemax": open.length },
    el("div", { class: "x-row is-months" }, el("b"), months, el("span")));
  const lines = rows.map((row) => {
    const value = el("span", { class: "x-value" }), moved = el("small", { class: "x-moved" });
    const face = svg("svg", { viewBox: `0 0 ${days} 100`, preserveAspectRatio: "none", "aria-hidden": "true", focusable: "false" }, row.marks.map(([look, path]) => svg("path", { class: look, d: path })));
    const lane = el("div", { class: "x-lane" }, face);
    if (row.tall) lane.style.setProperty("--x-lane", `${row.tall}px`);
    board.append(el("div", { class: "x-row" }, el("b", null, row.name, row.code ? el("small", { text: row.code }) : null), lane, el("span", { class: "x-now" }, value, moved)));
    return { row, value, moved };
  });
  const marks = stops.map((one) => el("button", { type: "button", "aria-pressed": "false", onclick: () => { stop(); choose(one.n); } }, el("b", { text: brief(at(one.n), long) }), ` ${one.label}`));
  const part = el("div", { class: "x-days" },
    title || lead ? el("div", { class: "x-head" }, title ? el(level, { text: title }) : null, lead ? el("p", { class: "x-read" }, lead) : null) : null,
    el("div", { class: "x-told" }, el("div", null, date, says, also), el("div", { class: "x-does" }, play, hold)),
    board,
    marks.length ? el("div", { class: "x-stops" }, marks) : null,
    keys.length ? el("p", { class: "x-keys" }, keys.map(([look, text]) => el("span", null, el("i", { class: look, "aria-hidden": "true" }), text))) : null,
    foot ? el("p", { class: "x-foot" }, foot) : null, more);
  part.style.setProperty("--days", days);
  holder.replaceChildren(part);
  holder.classList.add("is-drawn");

  function tell() {
    const n = shown, said = words(n);
    part.style.setProperty("--day", n);
    part.classList.toggle("is-held", held !== null);
    if (held !== null) part.style.setProperty("--held", held);
    date.textContent = brief(at(n));
    says.textContent = said.title;
    also.textContent = held !== null && held !== n ? `Each row also says how far it moved between ${brief(at(Math.min(held, n)))} and ${brief(at(Math.max(held, n)))}.` : said.text || "";
    hold.textContent = held === null ? "Compare from this day" : `Stop comparing from ${brief(at(held), long)}`;
    hold.setAttribute("aria-pressed", String(held !== null));
    for (const { row, value, moved } of lines) {
      const now = row.said(n);
      value.textContent = now.text;
      value.className = `x-value is-${now.look || "even"}`;
      moved.textContent = held !== null && held !== n ? row.moved?.(Math.min(held, n), Math.max(held, n)) || "no two figures" : "";
    }
    marks.forEach((mark, i) => mark.setAttribute("aria-pressed", String(stops[i].n === n)));
    board.setAttribute("aria-valuenow", open.indexOf(n) + 1);
    board.setAttribute("aria-valuetext", `${brief(at(n))}. ${said.title} ${also.textContent}`);
  }
  function choose(n) { chosen = shown = n; tell(); }
  function stop() { clearTimeout(timer); timer = 0; play.textContent = "Play the days"; }
  function run() {
    if (chosen === open.at(-1)) choose(open[0]);
    play.textContent = "Stop";
    const next = () => {
      const day = open[open.indexOf(chosen) + 1];
      if (day === undefined || !part.isConnected) return stop();
      choose(day);
      timer = setTimeout(next, stops.some((one) => one.n === day) ? 2200 : Math.max(24, 9000 / open.length));
    };
    timer = setTimeout(next, 200);
  }
  const under = (event) => { const box = months.getBoundingClientRect(), part = (event.clientX - box.left) / box.width; return part >= 0 && part < 1 ? nearest(Math.floor(part * days)) : null; };
  // A mouse previews the day under it and goes back to the chosen one. A press, or a finger's drag, chooses.
  board.addEventListener("pointermove", (event) => {
    if (timer) return;
    const n = under(event);
    if (event.pointerType === "mouse" && !event.buttons) { const next = n ?? chosen; if (next !== shown) { shown = next; tell(); } }
    else if (n !== null) choose(n);
  });
  board.addEventListener("pointerleave", () => { if (!timer && shown !== chosen) { shown = chosen; tell(); } });
  board.addEventListener("pointerdown", (event) => { const n = under(event); stop(); if (n !== null) choose(n); });
  board.addEventListener("keydown", (event) => {
    const place = open.indexOf(chosen), last = open.length - 1;
    const to = { ArrowLeft: place - 1, ArrowDown: place - 1, ArrowRight: place + 1, ArrowUp: place + 1, PageDown: place - 5, PageUp: place + 5, Home: 0, End: last }[event.key];
    if (to === undefined) return;
    event.preventDefault();
    stop();
    choose(open[Math.max(0, Math.min(last, to))]);
  });
  let wide = 0;
  new ResizeObserver(([entry]) => {
    const width = Math.round(entry.contentRect.width);
    if (width < 80 || width === wide) return;
    wide = width;
    months.replaceChildren(...monthsOn(from, days, width).map((one) => { const name = el("span", { text: one.name }); name.style.setProperty("left", `${one.n / days * 100}%`); return name; }),
      ...stops.map((one) => { const dot = el("u"); dot.style.setProperty("left", `${(one.n + .5) / days * 100}%`); return dot; }));
  }).observe(months);
  tell();
  return { choose(iso) { stop(); choose(nearest(dayOf(iso) - first)); }, part };
}

// A table of the same days, made only when the reader opens it.
export function daysTable(summary, columns, open, row) {
  const fold = el("details", { class: "x-table" }, el("summary", { text: summary }));
  fold.addEventListener("toggle", () => {
    if (!fold.open || fold.querySelector("table")) return;
    fold.append(el("div", { class: "x-scroll", role: "region", tabindex: "0", "aria-label": "Every published day, newest first" }, el("table", null,
      el("thead", null, el("tr", null, el("th", { scope: "col", text: "Day" }), columns.map((name) => el("th", { scope: "col", text: name })))),
      el("tbody", null, [...open].reverse().map((n) => { const [day, ...cells] = row(n); return el("tr", null, el("th", { scope: "row", text: day }), cells.map((text) => el("td", { text }))); })))));
  });
  return fold;
}

// Where the figures come from, in the publisher's own words.
export const termsOf = (notices, summary = "Sources and terms") => el("details", { class: "x-table x-terms" }, el("summary", { text: summary }), el("ul", null, notices.map((one) => el("li", null, one.source ? el("b", { text: `${one.source}. ` }) : null, one.text, one.href ? [" ", el("a", { href: one.href, text: "Terms" })] : null))));
