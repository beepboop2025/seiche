// Shared with liquilens.in: change it there, then run scripts/sync_explore.py.
// Every date the page prints, on one line. A mark is a date; its words are the page's own sentence around it.
import { aloud, day, el, goTo, longDate, onWidth, still, svg } from "./dom.js";

const LONG = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const SHORT = LONG.map((name) => name.slice(0, 3));
const DATES = new RegExp(`\\b(\\d{1,2}) (${[...LONG, ...SHORT].join("|")}) (\\d{4})\\b|\\b(\\d{4})-(\\d{2})-(\\d{2})(?!\\d)`, "g");

export function datesIn(text) {
  const found = [];
  for (const match of text.matchAll(DATES)) {
    let [y, m, d] = match[4] ? [+match[4], +match[5], +match[6]] : [+match[3], (LONG.indexOf(match[2]) + 1) || (SHORT.indexOf(match[2]) + 1), +match[1]];
    const at = new Date(Date.UTC(y, m - 1, d));
    if (y < 1800 || y > 2100 || at.getUTCMonth() !== m - 1 || at.getUTCDate() !== d) continue;
    found.push({ iso: at.toISOString().slice(0, 10), at: match.index, printed: match[0] });
  }
  return found;
}

// The sentence a date stands in, or the row and column it stands under.
function said(block, printed) {
  if (block.tagName === "TD" || (block.tagName === "TH" && block.scope === "row")) {
    const row = block.closest("tr"), head = block.closest("table")?.tHead?.rows[0]?.cells[block.cellIndex];
    const first = row?.cells[0] === block ? "" : row?.cells[0]?.innerText.trim();
    return [first, head && `${head.textContent.trim()} ${printed}`].filter(Boolean).join(": ");
  }
  if (block.tagName === "DD") return `${block.previousElementSibling?.textContent.trim() || ""}: ${block.innerText.trim()}`.slice(0, 300);
  const text = (block.innerText ?? block.textContent).replace(/\s+/g, " ").trim(), parts = text.replace(/([.!?]) (?=[A-Z"])/g, "$1\n").split("\n");
  return (parts.find((part) => part.includes(printed)) || text).slice(0, 300);
}

export function collect(main) {
  const found = new Map(), walk = document.createTreeWalker(main, NodeFilter.SHOW_TEXT);
  for (let node = walk.nextNode(); node; node = walk.nextNode()) {
    if (!/\d{4}/.test(node.data) || node.parentElement.closest("script, style, svg, code, pre, dialog, button, select, nav, footer, .research-header, .ticker, .x-stage, .x-graph, .x-clock, .x-tabs, .x-rail, [hidden]")) continue;
    const block = node.parentElement.closest("p, li, dd, dt, td, th, h1, h2, h3, blockquote, figcaption, caption, time") || node.parentElement;
    const whole = block.tagName === "TIME" ? block.closest("p, li, dd, td, th") || block : block;
    for (const { iso, printed } of datesIn(node.data)) {
      if (!found.has(iso)) found.set(iso, []);
      const places = found.get(iso);
      if (places.length < 6 && !places.some((place) => place.block === whole)) places.push({ block: whole, text: said(whole, printed) });
    }
  }
  return [...found].map(([iso, places]) => ({ iso, places })).sort((a, b) => a.iso.localeCompare(b.iso));
}

export function drawClock(main, place, title = "Every date on this page") {
  const list = collect(main);
  if (list.length < 4 || list.length > 400) return null;      // never a line that says "every date" and leaves some out
  const now = new Date().toISOString().slice(0, 10);
  const plot = el("div", { class: "x-line", role: "group", "aria-label": "Dates on this page. Use the arrow keys to move along the line." });
  const read = el("p", { class: "x-read", "aria-live": "polite" });
  const holder = el("section", { class: "section x-clock" }, el("h2", { text: title }), plot, read);
  let chosen = list.findLastIndex((one) => one.iso <= now);
  if (chosen < 0) chosen = 0;
  // A mouse has read the date before it presses, and the press leads on to the place. A finger's first touch is the reading: it stays
  // on the line, and the words under it lead on. A tap beside a mark takes the nearest one.
  let hand = "", spots = [], base = 0;
  plot.addEventListener("pointerdown", (event) => { hand = event.pointerType; });
  plot.addEventListener("click", (event) => {
    if (event.target.closest("button")) return;
    const box = plot.getBoundingClientRect(), away = spots.map((spot) => Math.hypot(spot.at - event.clientX + box.left, base - spot.level * 14 - event.clientY + box.top)), least = Math.min(...away);
    if (least <= 24) pick(away.indexOf(least));
  });
  aloud(plot, read);
  const marks = list.map((one, i) => el("button", { type: "button", tabindex: i === chosen ? "0" : "-1", class: one.iso > now ? "is-ahead" : null, "aria-label": longDate(one.iso), onclick: (event) => { pick(i); if (hand !== "touch" || event.detail === 0) goTo(list[i].places[0].block); }, onpointerenter: () => pick(i), onfocus: () => pick(i) }));
  const told = (one) => [el("b", { text: longDate(one.iso) + (one.iso > now ? ", still ahead" : "") }), " ", one.places[0].text, " ",
    el("button", { type: "button", class: "x-link", text: one.places.length > 1 ? `Show it on the page (${one.places.length} places)` : "Show it on the page", onclick: () => goTo(one.places[0].block) })];
  function pick(i) {
    chosen = i;
    marks.forEach((mark, k) => { mark.classList.toggle("is-on", k === i); mark.setAttribute("tabindex", k === i ? "0" : "-1"); });
    read.replaceChildren(...told(list[i]));
  }
  plot.addEventListener("keydown", (event) => {
    const by = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[event.key];
    if (!by) return;
    event.preventDefault();
    const next = Math.max(0, Math.min(list.length - 1, chosen + by));
    pick(next);
    marks[next].focus();
  });
  const face = svg("svg", { "aria-hidden": "true" });
  plot.append(face, ...marks);
  onWidth(plot, (width) => {
    const first = day(list[0].iso), last = day(list.at(-1).iso), room = 14, span = Math.max(1, last - first);
    const x = (iso) => room + (day(iso) - first) / span * (width - 2 * room);
    const taken = [];                                   // marks that would touch stand on one another
    spots = list.map((one) => {
      const at = x(one.iso);
      let level = 0;
      while (taken.some((other) => other.level === level && Math.abs(other.at - at) < 13)) level += 1;
      taken.push({ at, level });
      return { at, level };
    });
    const tall = 58 + Math.max(...spots.map((s) => s.level)) * 14;
    base = tall - 30;
    plot.style.setProperty("height", `${tall}px`);
    face.setAttribute("viewBox", `0 0 ${width} ${tall}`);
    face.setAttribute("width", width);
    face.setAttribute("height", tall);
    face.replaceChildren(svg("path", { d: `M0 ${base + .5}H${width}` }), ...ticks(first, last, width).map(([at, name]) => {
      const px = room + (at - first) / span * (width - 2 * room);
      return svg("g", null, svg("path", { d: `M${px.toFixed(1)} ${base}v6` }), svg("text", { x: px.toFixed(1), y: base + 21, "text-anchor": px < 24 ? "start" : px > width - 24 ? "end" : "middle" }, name));
    }), now >= list[0].iso && now <= list.at(-1).iso ? svg("g", { class: "is-today" }, svg("path", { d: `M${x(now).toFixed(1)} 0V${base}` }), svg("text", { x: x(now).toFixed(1), y: 10, dx: x(now) > width - 60 ? -5 : 5, "text-anchor": x(now) > width - 60 ? "end" : "start" }, "Today")) : "");
    marks.forEach((mark, i) => {
      mark.style.setProperty("left", `${spots[i].at.toFixed(1)}px`);
      mark.style.setProperty("top", `${base - 9 - spots[i].level * 14}px`);
    });
  });
  place(holder);
  pick(chosen);
  still(read, list.map(told));
  return holder;
}

function ticks(first, last, width) {
  const years = (last - first) / 365.25, start = new Date(first * 864e5), out = [];
  const months = [1, 2, 3, 6, 12, 24, 60, 120, 240].find((step) => years * 12 / step <= width / 78) || 480;
  for (let at = new Date(Date.UTC(start.getUTCFullYear(), 0, 1)); at / 864e5 <= last;) {
    if (at / 864e5 >= first) out.push([at / 864e5, months < 12 && at.getUTCMonth() ? SHORT[at.getUTCMonth()] : String(at.getUTCFullYear())]);
    const year = at.getUTCFullYear();
    at = months >= 12 ? new Date(Date.UTC((Math.floor(year / (months / 12)) + 1) * (months / 12), 0, 1)) : new Date(Date.UTC(year, at.getUTCMonth() + months, 1));
  }
  return out;
}
