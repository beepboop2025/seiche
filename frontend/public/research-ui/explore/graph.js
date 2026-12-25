// Shared with liquilens.in: change it there, then run scripts/sync_explore.py.
// The object graph: this page's subject in the middle, the groups it belongs to on the left, what is on record
// about it on the right. Every line is a fact or a link the page itself carries.
import { calm, el, onWidth, svg } from "./dom.js";

// A long word in a name may break after a sign or before a capital, not in the middle of a syllable.
const loose = (text) => text.replace(/\S{15,}/g, (word) => word.replace(/[a-z0-9](?=[A-Z])|[_/.@-](?=\w)/g, "$&\u200b"));

// node: { side: "left" | "right", name, note, weight } and at most one of press (a switch, with lit), act (a button) and href
// row is the room one name takes; rows is how many the drawing keeps room for, so its middle stays where it is; least is how tall it is with few names.
export function drawGraph(holder, { name, note, nodes, label, hint, row = 62, rows = 0, least = 0 }) {
  const sides = { left: nodes.filter((n) => n.side === "left"), right: nodes.filter((n) => n.side === "right") };
  if (!sides.left.length && !sides.right.length) return null;
  const lines = svg("svg", { class: "x-lines", "aria-hidden": "true", focusable: "false" });
  const core = el("div", { class: "x-core", "aria-hidden": "true" }, el("i"), el("b", { text: name }), note ? el("small", { text: note }) : null);
  const list = el("ul", { "aria-label": label });
  const heaviest = Math.max(...nodes.map((n) => n.weight || 0));
  const items = nodes.map((node, i) => {
    const body = [el("i", { "aria-hidden": "true" }), el("b", { text: loose(node.name) }), node.note ? el("small", { class: node.code ? "is-code" : null, text: node.note }) : null];
    const mark = node.press
      ? el("button", { type: "button", "aria-pressed": String(Boolean(node.lit)), onclick: () => { const on = mark.getAttribute("aria-pressed") !== "true"; mark.setAttribute("aria-pressed", String(on)); path.classList.toggle("is-lit", on); node.press(on); } }, body)
      : node.act ? el("button", { type: "button", class: node.more ? "is-more" : null, onclick: node.act }, body)
      : node.href ? el("a", { href: node.href, onclick: node.go ? (event) => { event.preventDefault(); node.go(); } : null }, body) : el("span", null, body);
    const path = svg("path", { pathLength: 1, class: node.lit ? "is-lit" : null });
    if (heaviest && node.weight) path.style.setProperty("stroke-width", `${Math.max(1, 16 * node.weight / heaviest).toFixed(1)}px`);
    if (heaviest) path.classList.add("is-weighed");
    path.style.setProperty("animation-delay", `${i * 35}ms`);
    const item = el("li", { class: `is-${node.side}` }, mark);
    for (const [event, on] of [["pointerenter", true], ["pointerleave", false], ["focusin", true], ["focusout", false]]) {
      item.addEventListener(event, () => { path.classList.toggle("is-near", on); holder.classList.toggle("has-near", on); });
    }
    lines.append(path);
    list.append(item);
    return { node, item, mark, path };
  });
  holder.replaceChildren(lines, core, list);
  const said = el("p", { class: "x-hint", text: hint || "", "aria-live": "polite" });
  holder.append(said);
  holder.classList.add("is-drawn");
  if (calm()) holder.classList.add("is-still");

  const place = (width) => {
    const most = Math.max(sides.left.length, sides.right.length), reach = Math.round(width * (width < 420 ? .335 : .31));
    for (const { item } of items) item.style.setProperty("width", `${reach}px`);
    // A name that breaks over several lines asks for more room, so two neighbours never run into each other.
    const apart = ["left", "right"].map((side) => items.filter((one) => one.node.side === side).map((one) => one.item.offsetHeight))
      .flatMap((high) => high.slice(1).map((one, i) => Math.ceil((one + high[i]) / 2) - 2));
    const room = Math.max(row, ...apart), tall = Math.max(least || (width < 420 ? 330 : 400), rows * row, most * room);
    holder.style.setProperty("--x-tall", `${tall}px`);
    lines.setAttribute("viewBox", `0 0 ${width} ${tall}`);
    lines.setAttribute("width", width);
    lines.setAttribute("height", tall);
    const middle = [width / 2, tall / 2];
    for (const side of ["left", "right"]) {
      const mine = items.filter((one) => one.node.side === side), step = tall / mine.length;
      mine.forEach((one, i) => {
        const y = Math.round(step * (i + .5)), x = side === "left" ? reach : width - reach, from = side === "left" ? -1 : 1;
        one.item.style.setProperty("top", `${y}px`);
        one.path.setAttribute("d", `M${middle[0]} ${middle[1]}C${middle[0] + from * width * .11} ${middle[1]} ${x - from * width * .1} ${y} ${x} ${y}`);
      });
    }
  };
  const now = Math.round(holder.getBoundingClientRect().width);
  if (now > 80) place(now);
  onWidth(holder, place);
  return { say(...parts) { said.replaceChildren(...parts); }, press(name, on) { const one = items.find((i) => i.node.name === name); if (one) { one.mark.setAttribute("aria-pressed", String(on)); one.path.classList.toggle("is-lit", on); } } };
}
