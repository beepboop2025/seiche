// Shared with liquilens.in: change it there, then run scripts/sync_explore.py.
// One square for each named thing, with a search box, kinds to choose from and one line that reads what is pointed at.
// Every drawing made of squares uses it; the caller gives the things and says where each square goes.
import { choices, count, el, onWidth, spoken, still, svg } from "./dom.js";

export const wide = (name) => name[0].toUpperCase() + name.slice(1);

// lay(width, square) returns the drawing's other parts and its height, and calls square(thing, props) for each one.
export function board(holder, { things, title, foot, idle, say, find, lay, kinds = [], filtered = () => {} }) {
  let words = [], only = "all", on = null, width = 0;
  const marks = [], read = el("p", { class: "x-read", "aria-live": "polite" }), face = svg("svg", { tabindex: "0", "aria-label": `${title}. ${count(things.length)} squares. The arrow keys move through them and Enter opens one.` });
  const fits = (thing) => (only === "all" || thing.kind === only) && words.every((word) => thing.name.toLowerCase().includes(word)), asked = () => words.length > 0 || only !== "all";
  const tell = (thing) => {
    if (thing) { read.replaceChildren(...say(thing)); return; }
    const found = asked() ? things.filter(fits) : null;
    if (found?.length === 1) { read.replaceChildren(...say(found[0])); return; }
    read.replaceChildren(!found ? idle : found.length ? `${count(found.length)} fit. The others are dimmed.` : "None fits. Try fewer letters.");
  };
  const dim = () => { marks.forEach(({ mark, thing }) => mark.classList.toggle("is-out", asked() && !fits(thing))); };
  const sift = () => { dim(); tell(null); filtered(fits); };
  const input = el("input", { type: "search", class: "x-filter ph-no-capture", autocomplete: "off", spellcheck: "false", placeholder: find, "aria-label": find, oninput: () => { words = input.value.toLowerCase().split(/\s+/).filter(Boolean); sift(); } });
  holder.replaceChildren(el("div", { class: "x-head" }, el("h2", { text: title }), read),
    el("div", { class: "x-bar" }, kinds.length > 1 ? choices("Show one kind", [["all", "All"], ...kinds.map((kind) => [kind, wide(kind)])], only, (key) => { only = key; sift(); }) : null, input),
    el("div", { class: "x-plot" }, face), el("p", { class: "x-foot", text: foot }));
  holder.classList.add("is-drawn");
  still(read, [idle, ...things.map(say)]);
  spoken(face, read);
  const pick = (i) => { if (on !== null) marks[on]?.mark.classList.remove("is-on"); on = i; if (i === null) return tell(null); marks[i].mark.classList.add("is-on"); tell(marks[i].thing); };
  const open = (thing) => { if (thing.href) { location.assign(thing.href); return; } const folded = thing.node.closest("details"); if (folded) folded.open = true; thing.node.scrollIntoView({ block: "center" }); };
  const at = (event) => { const i = event.target.dataset?.i; return i === undefined ? null : +i; };
  face.addEventListener("pointerover", (event) => { if (at(event) !== null && event.pointerType !== "touch") pick(at(event)); });
  face.addEventListener("pointerleave", (event) => { if (event.pointerType !== "touch") pick(null); });
  face.addEventListener("click", (event) => { const i = at(event); if (i === null) return; if (event.pointerType === "touch" && i !== on) pick(i); else open(marks[i].thing); });
  face.addEventListener("keydown", (event) => {
    const step = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[event.key];
    if (step && marks.some(({ thing }) => fits(thing))) { event.preventDefault(); let i = on === null ? (step > 0 ? -1 : 0) : on; do i = (i + step + marks.length) % marks.length; while (!fits(marks[i].thing)); pick(i); }
    else if (event.key === "Enter" && on !== null) open(marks[on].thing);
    else if (event.key === "Escape") pick(null);
  });
  onWidth(face.parentElement, (now) => {
    width = now;
    marks.length = 0;
    const { nodes, tall } = lay(width, (thing, props) => { const mark = svg("rect", { ...props, class: `x-square ${props.class || ""}`, "data-i": marks.length }); marks.push({ mark, thing }); return mark; });
    face.setAttribute("viewBox", `0 0 ${width} ${tall}`);
    face.setAttribute("width", width);
    face.setAttribute("height", tall);
    face.replaceChildren(...nodes, ...marks.map(({ mark }) => mark));
    dim();
  });
  tell(null);
}
