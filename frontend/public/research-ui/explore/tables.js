// Shared with liquilens.in: change it there, then run scripts/sync_explore.py.
// Tables you can work with: sort by any column, find a row, light a group, and read each number as a bar beside
// itself. Everything is computed from the cells as printed, so a bar and its number cannot disagree.
import { count, el } from "./dom.js";

const NUMBER = /^[+\u2212-]?(?:Rs |\$)?[\d,]+(?:\.\d+)?(?:\s?(?:%|pp|bp|mm|hectares|crore))?$/;
const AGAINST = /^(\d+)% (above|below) normal$/;
const UNIT = /(%|pp|bp|mm|hectares|crore)$|^[+\u2212-]?(Rs |\$)/;
const MANY = 12;                          // rows from which a column of groups can be lit
const LONG = 20;                          // rows from which a table gets its own search box

// What a cell says as a number, or null when it is not one. "61% below normal" is -61.
export function value(text) {
  const plain = text.replace(/\u2212/g, "-").trim(), against = AGAINST.exec(plain);
  if (against) return Number(against[1]) * (against[2] === "above" ? 1 : -1);
  if (/^at (its )?normal$/i.test(plain)) return 0;
  if (!NUMBER.test(plain)) return null;
  const digits = Number(plain.replace(/[^\d.+-]/g, ""));
  return Number.isFinite(digits) ? digits : null;
}

const unit = (text) => { const found = UNIT.exec(text); return found ? found[1] || found[2] : ""; };
const words = (cell) => cell.textContent.replace(/\s+/g, " ").trim();
const when = (cell) => cell.querySelector("time")?.getAttribute("datetime") || (/^\d{4}(-\d{2}(-\d{2})?)?$/.test(words(cell)) ? words(cell) : null);

export function study(rows, index) {
  const cells = rows.map((row) => row.cells[index]), texts = cells.map(words), numbers = texts.map(value), dates = cells.map(when);
  const filled = texts.filter(Boolean).length;
  const enough = (list) => filled >= 3 && list.filter((one) => one !== null).length >= filled * .7;
  if (enough(dates) && !enough(numbers)) return { type: "date", keys: dates };
  if (enough(numbers)) {
    const against = texts.some((text) => AGAINST.test(text)), years = numbers.every((n) => n === null || (Number.isInteger(n) && n > 1800 && n < 2101));
    const units = new Set(texts.filter((_, i) => numbers[i] !== null).map(unit)), signed = texts.some((text) => text.startsWith("+")) || numbers.some((n) => n < 0);
    return { type: "number", keys: numbers, against: against || signed, years, unit: units.size === 1 ? [...units][0] : null };
  }
  const kinds = new Map();
  texts.forEach((text) => kinds.set(text, (kinds.get(text) || 0) + 1));
  return { type: "text", keys: texts, kinds };
}

// Numbers share one scale only when they count the same thing: a column of mixed units gets no bars, and neither
// does a bare number in a table whose units stand in a column of their own, nor a level in a table whose rows are
// different measures (bad loans beside capital). A change since then can still be read against another change.
const MIXED = /^(reported )?(measure|figure|disclosure|comparison|fact|field|evidence area)\b/i;
export function comparable(head, rows, column) {
  if (column.unit === null || (MIXED.test(words(head.cells[0])) && !column.against)) return false;
  const own = [...head.cells].findIndex((cell) => /^units?$/i.test(words(cell)));
  return Boolean(column.unit) || own < 0 || new Set(rows.map((row) => words(row.cells[own]))).size === 1;
}
function bars(rows, index, column, whole) {
  const real = column.keys.filter((n) => n !== null), most = whole || Math.max(...real.map(Math.abs));
  if (column.years || real.length < 3 || !most || real.every((n) => n === real[0])) return false;
  rows.forEach((row, i) => {
    const n = column.keys[i], cell = row.cells[index];
    if (n === null) return;
    const mark = el("span", { class: `x-amount${column.against ? " is-against" : ""}${n < 0 ? " is-below" : ""}`, "aria-hidden": "true" }, el("i"));
    mark.firstChild.style.setProperty("width", `${(Math.abs(n) / most * (column.against ? 50 : 100)).toFixed(1)}%`);
    cell.append(mark);
  });
  return true;
}

// A row of blocks, each with its whole name and filled as far as its share of the rows: choose one to see only its rows.
function facet(name, kinds, pick) {
  const all = [...kinds].sort((a, b) => b[1] - a[1]), shown = all.slice(0, 7), rest = all.slice(7), total = all.reduce((sum, [, n]) => sum + n, 0);
  const holder = el("div", { class: "x-facet", role: "group", "aria-label": name }), blocks = [];
  let chosen = null;
  const add = (text, n, test) => {
    const block = el("button", { type: "button", "aria-pressed": "false", title: `${text || "Not printed"}: ${count(n)}`, onclick: () => {
      chosen = chosen === block ? null : block;
      blocks.forEach((one) => one.setAttribute("aria-pressed", String(one === chosen)));
      holder.classList.toggle("has-choice", Boolean(chosen));
      pick(chosen ? test : null);
    } }, el("b", { text: text || "Not printed" }), el("small", { text: count(n) }));
    block.style.setProperty("flex-grow", String(n));
    block.style.setProperty("--share", `${(n / total) * 100}%`);
    blocks.push(block);
  };
  shown.forEach(([text, n]) => add(text, n, (cell) => cell === text));
  if (rest.length) { const names = new Set(rest.map(([text]) => text)); add(`${rest.length} others`, rest.reduce((sum, [, n]) => sum + n, 0), (cell) => names.has(cell)); }
  holder.append(...blocks);
  return el("div", { class: "x-facets" }, el("span", { text: name }), holder);
}

// A table printed in groups keeps its order: its numbers get their bars and nothing else.
function gauge(table) {
  const head = table.tHead.rows[table.tHead.rows.length - 1], wide = head.cells.length;
  const rows = [...table.tBodies].flatMap((body) => [...body.rows]).filter((row) => row.cells.length === wide && [...row.cells].every((cell) => cell.colSpan === 1 && cell.rowSpan === 1));
  if (rows.length < 3 || wide < 2 || [...head.cells].some((cell) => cell.colSpan > 1)) return false;
  table.dataset.x = "on";
  for (let i = 1; i < wide; i += 1) {
    const column = study(rows, i);
    if (column.type !== "number") continue;
    if (rows.every((row) => row.cells[i].classList.contains("numeric"))) head.cells[i].classList.add("numeric");
    if (comparable(head, rows, column)) bars(rows, i, column);
  }
  return true;
}

export function upgrade(table) {
  const head = table.tHead?.rows[0], body = table.tBodies[0];
  if (!head || !body || table.dataset.x) return false;
  if (table.tBodies.length > 1 || table.tHead.rows.length > 1) return gauge(table);
  const rows = [...body.rows], wide = head.cells.length;
  if (rows.length < 3 || wide < 2 || rows.some((row) => row.cells.length !== wide || [...row.cells].some((cell) => cell.colSpan > 1 || cell.rowSpan > 1))) return false;
  table.dataset.x = "on";
  const columns = [...head.cells].map((_, i) => study(rows, i));
  // Columns that count the same thing share one scale, so their bars can be read against each other.
  const whole = table.dataset.xScale === "one" ? Math.max(...columns.flatMap((column) => (column.type === "number" ? column.keys.map(Math.abs) : [0]))) : 0;
  columns.forEach((column, i) => { if (column.type === "number") { rows.forEach((row) => row.cells[i].classList.add("x-number")); head.cells[i].classList.add("x-number"); if (i && comparable(head, rows, column)) bars(rows, i, column, whole); } });

  // Sort: ascending, descending, then the order the page printed.
  let by = -1, way = 0;
  const buttons = [...head.cells].map((cell, i) => {
    const name = words(cell);
    if (!name || columns[i].keys.every((key) => key === columns[i].keys[0])) return null;
    const button = el("button", { type: "button", class: "x-sort", title: "Sort by this column", onclick: () => {
      way = by === i ? (way + 1) % 3 : 1;
      by = i;
      const order = rows.map((row, k) => [row, columns[i].keys[k], k]);
      if (way) {
        const turn = way === 1 ? 1 : -1;
        order.sort((a, b) => (a[1] === null ? 1 : b[1] === null ? -1 : (typeof a[1] === "number" ? a[1] - b[1] : a[1].localeCompare(b[1], "en", { numeric: true })) * turn) || a[2] - b[2]);
      }
      body.append(...order.map(([row]) => row));
      [...head.cells].forEach((one, k) => { if (k === i && way) one.setAttribute("aria-sort", way === 1 ? "ascending" : "descending"); else one.removeAttribute("aria-sort"); });
    } });
    button.append(...cell.childNodes);
    cell.append(button);
    return button;
  });

  // A table whose page searches it itself keeps that search: two of them over the same rows would undo each other.
  if (rows.length < MANY || table.matches("[data-rbi-list]")) return true;
  // Find and light: only for long tables.
  let asked = [], tests = new Map();
  const said = el("p", { class: "x-said", "aria-live": "polite" });
  const texts = rows.map((row) => words(row).toLowerCase());
  const show = () => {
    let seen = 0;
    rows.forEach((row, k) => {
      const fits = asked.every((word) => texts[k].includes(word)) && [...tests].every(([i, test]) => test(columns[i].keys[k]));
      row.hidden = !fits;
      seen += fits;
    });
    said.textContent = seen === rows.length ? `${count(rows.length)} rows` : `${count(seen)} of ${count(rows.length)} rows`;
  };
  const tools = el("div", { class: "x-tools" });
  const input = el("input", { type: "search", autocomplete: "off", spellcheck: "false", placeholder: "Find in this table", "aria-label": "Find in this table", oninput: () => { asked = input.value.toLowerCase().split(/\s+/).filter(Boolean); show(); } });
  if (rows.length >= LONG) tools.append(input, said);
  columns.forEach((column, i) => {
    if (i === 0 || column.type !== "text" || column.kinds.size < 2 || column.kinds.size > 24 || column.kinds.size > rows.length / 3) return;
    if ([...column.kinds.keys()].some((text) => text.length > 46)) return;
    tools.append(facet(buttons[i] ? words(buttons[i]) : words(head.cells[i]), column.kinds, (test) => { if (test) tests.set(i, test); else tests.delete(i); show(); }));
  });
  if (!tools.childElementCount) return true;
  if (!said.isConnected && rows.length < LONG) tools.append(said);
  (table.closest(".evidence-scroll") || table).before(tools);
  show();
  return true;
}

// A workspace that writes its tables when their data arrives says so on its main part: each new table is read then.
export function upgradeLate(main) {
  let waiting = 0;
  new MutationObserver((changes) => {
    if (waiting || !changes.some((change) => [...change.addedNodes].some((one) => one.nodeType === 1 && (one.matches("table") || one.querySelector("table"))))) return;
    waiting = setTimeout(() => { waiting = 0; upgradeAll(main); }, 60);
  }).observe(main, { childList: true, subtree: true });
}

export function upgradeAll(main) {
  let done = 0;
  for (const table of main.querySelectorAll("table")) {
    if (table.closest(".x-stage, .x-graph, dialog, [data-live], form")) continue;
    try { done += upgrade(table) ? 1 : 0; } catch { /* a table the page prints in its own way stays as printed */ }
  }
  return done;
}
