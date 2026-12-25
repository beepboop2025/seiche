// Shared with liquilens.in: change it there, then run scripts/sync_explore.py.
// The map beside an article, or any page written as one column of text: its parts and everything it links to, tied to their place in the text. The part of
// the line that is lit is what is on the screen now. Press the line to go there.
import { calm, el, goTo, svg } from "./dom.js";
import { connections } from "./links.js";

const GAP = 25, ROWS = 26;

// Places labels as close as they can be to where they belong, never nearer than the gap, all inside the height.
export function settle(wanted, gap, height) {
  const at = wanted.map((y) => Math.max(gap / 2, y));
  for (let i = 1; i < at.length; i += 1) at[i] = Math.max(at[i], at[i - 1] + gap);
  let floor = height - gap / 2;
  for (let i = at.length - 1; i >= 0 && at[i] > floor; i -= 1) { at[i] = floor; floor -= gap; }
  return at;
}

export function drawRail(body) {
  const parts = [...body.querySelectorAll("h2")].filter((node) => node.textContent.trim()).map((node) => ({ node, name: node.textContent.trim() }));
  const links = connections(body).slice(0, Math.max(4, ROWS - parts.length)).map((one) => ({ node: one.block, link: one.link, name: one.name[0].toUpperCase() + one.name.slice(1), note: one.name.toLowerCase() === one.kind.toLowerCase() ? null : one.kind, href: one.href }));
  if (parts.length + links.length < 5) return null;
  const rows = [...parts, ...links].sort((a, b) => ((a.link || a.node).compareDocumentPosition(b.link || b.node) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1));
  const face = svg("svg", { "aria-hidden": "true", focusable: "false" }), track = svg("path", { class: "x-track" }), seen = svg("path", { class: "x-seen" }), list = el("ol");
  for (const row of rows) {
    row.path = svg("path");
    row.item = el("li", { class: row.href ? null : "is-part" }, row.href ? el("a", { href: row.href }, el("b", { text: row.name }), row.note && el("small", { text: row.note })) : el("button", { type: "button", text: row.name, onclick: () => goTo(row.node) }));
    const near = (on) => () => { row.path.classList.toggle("is-near", on); (row.link || row.node).classList.toggle("x-near", on); };
    row.item.addEventListener("pointerenter", near(true));
    row.item.addEventListener("pointerleave", near(false));
    row.item.addEventListener("focusin", near(true));
    row.item.addEventListener("focusout", near(false));
    list.append(row.item);
  }
  face.append(...rows.map((row) => row.path), track, seen);
  const rail = el("aside", { class: "x-rail", "aria-label": "Map of this page" }, face, list);
  let tall = 0, places = [], first = 0, long = 1, waiting = 0;

  function place() {
    const width = rail.clientWidth;
    if (!width) return;
    const box = body.getBoundingClientRect();
    first = box.top + scrollY;
    long = Math.max(1, box.height);
    tall = Math.min(Math.max(320, innerHeight - 140), Math.max(rows.length * GAP + 40, 460));
    const gap = Math.min(GAP, tall / rows.length);
    places = rows.map((row) => { const at = (row.link || row.node).getBoundingClientRect(); return { top: at.top + scrollY, spot: Math.max(0, Math.min(1, (at.top + scrollY - first) / long)) * tall }; });
    const settled = settle(places.map((one) => one.spot), gap, tall);
    rail.style.setProperty("height", `${tall}px`);
    face.setAttribute("viewBox", `0 0 48 ${tall}`);
    face.setAttribute("width", 48);
    face.setAttribute("height", tall);
    track.setAttribute("d", `M5 0V${tall}`);
    rows.forEach((row, i) => {
      row.item.style.setProperty("top", `${settled[i].toFixed(1)}px`);
      row.path.setAttribute("d", `M5 ${places[i].spot.toFixed(1)}C26 ${places[i].spot.toFixed(1)} 22 ${settled[i].toFixed(1)} 44 ${settled[i].toFixed(1)}`);
    });
    look();
  }
  function look() {
    waiting = 0;
    if (!tall) return;
    const from = scrollY + 60, to = scrollY + innerHeight, y = (at) => Math.max(0, Math.min(1, (at - first) / long)) * tall;
    seen.setAttribute("d", `M5 ${y(from).toFixed(1)}V${Math.max(y(from) + 3, y(to)).toFixed(1)}`);
    rows.forEach((row, i) => { const here = places[i].top >= from && places[i].top < to; row.item.classList.toggle("is-here", here); row.path.classList.toggle("is-here", here); });
  }
  face.addEventListener("click", (event) => {
    const part = (event.clientY - face.getBoundingClientRect().top) / tall;
    scrollTo({ top: first + part * long - innerHeight / 2, behavior: calm() ? "auto" : "smooth" });
  });
  addEventListener("scroll", () => { waiting ||= requestAnimationFrame(look); }, { passive: true });
  addEventListener("resize", place);
  new ResizeObserver(place).observe(body);
  body.after(rail);
  place();
  return rail;
}
