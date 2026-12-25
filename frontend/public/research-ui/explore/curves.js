// Six government yield curves as their publishers print them: what each maturity yields now and what it yielded on an
// earlier day. Only published maturities are drawn; between two of them the line is a guide for the eye, not a figure.
import { choices, el, longDate, onWidth, spoken, svg } from "./dom.js";
import { again, ask, credits, percent, points, signedPoints, silent, why } from "./rates.js";
import { dayOf, isoOf, termsOf } from "./strips.js";

export const CURVES = [["US_TREASURY_PAR", "United States"], ["EA_AAA_SPOT", "Euro area, AAA"], ["EA_ALL_SPOT", "Euro area, all"], ["GB_BOE_ZERO", "United Kingdom"], ["JP_MOF_CMT", "Japan"], ["CA_GOC_BENCHMARK", "Canada"]];
const BACK = [["7", "a week before"], ["30", "a month before"], ["91", "three months before"]];
const slug = (name) => name.toLowerCase().replace(/[^a-z]+/g, "-");
const TERM = { M: "month", Y: "year" };
export const long = (tenor) => { const [, n, unit] = /^(\d+)([MY])$/.exec(tenor); return `${n} ${TERM[unit]}${n === "1" ? "" : "s"}`; };
// "2s10s" is a trader's word for the ten-year yield minus the two-year one.
export const slopeName = (slope) => `${long(slope.long)} minus ${long(slope.short)}`;

export async function drawCurve(holder) {
  // An address can name a curve (#japan).
  const named = () => CURVES.find(([, name]) => `#${slug(name)}` === location.hash)?.[0];
  let id = named() || CURVES[0][0], back = "30", shown = null, turn = 0, on = null;
  const read = el("p", { class: "x-read", "aria-live": "polite" }), plot = el("div", { class: "x-plot" }), side = el("div", { class: "x-slopes" }), foot = el("p", { class: "x-foot" }), terms = el("div");
  holder.replaceChildren(el("div", { class: "x-head" }, el("h2", { text: "What a government pays to borrow, and for how long" }), read),
    el("div", { class: "x-bar" }, choices("Whose curve", CURVES, id, (key) => { id = key; load(); }), choices("Compare with", BACK, back, (key) => { back = key; load(); })),
    el("div", { class: "x-curve" }, plot, side), foot, terms);
  holder.classList.add("is-drawn");
  const name = () => CURVES.find(([key]) => key === id)[1];

  async function load() {
    const mine = ++turn;
    silent(holder, false);
    read.textContent = `Asking the record for ${name()}.`;
    try {
      const now = shown?.curve_id === id ? shown.asof : (await ask(`rates/curves/${id}`)).asof;
      const got = await ask(`rates/curves/${id}?compare=${isoOf(dayOf(now) - Number(back))}`);
      if (mine !== turn) return;
      shown = got; on = null;
    } catch (error) { if (mine === turn) { silent(holder, true); read.replaceChildren(why(error), " ", again(load)); } return; }
    foot.textContent = `${shown.label}. ${shown.methodology} Only the maturities its publisher prints are marked; the line between them is a guide for the eye.`;
    terms.replaceChildren(termsOf(credits(shown)));
    list();
    paint(plot.clientWidth);
    tell(null);
  }
  const then = () => shown.comparison?.used || null;
  function tell(i) {
    if (i === null) {
      const both = shown.nodes.filter((node) => Number.isFinite(node.comparison?.value)), up = both.filter((node) => node.comparison.change_bp > 0).length;
      read.replaceChildren(el("b", { text: `${name()}, ${longDate(shown.asof)}. ` }), then() && both.length ? `${up === both.length ? "Every maturity yields more" : up === 0 ? "Every maturity yields less" : `${up} of ${both.length} maturities yield more`} than on ${longDate(then())}. Point at one to read it.` : `The record holds no curve ${BACK.find(([key]) => key === back)[1]}, so there is nothing to compare with. Point at a maturity to read it.`);
      return;
    }
    const node = shown.nodes[i], before = node.comparison;
    read.replaceChildren(el("b", { text: `${long(node.tenor)}. ` }), `${percent(node.value)} on ${longDate(node.asof)}${Number.isFinite(before?.value) ? `, ${Math.abs(before.change_bp) < .05 ? "the same as" : `${points(before.change_bp)} ${before.change_bp > 0 ? "more" : "less"} than`} the ${percent(before.value)} of ${longDate(before.asof)}.` : "."}`);
  }
  function list() {
    side.replaceChildren(el("h3", { text: "The slope, in basis points" }), el("ul", null, shown.slopes.map((slope) => el("li", null, el("b", { text: slopeName(slope) }), el("span", { text: signedPoints(slope.value_bp) }), el("small", { text: Number.isFinite(slope.change_bp) ? `${signedPoints(slope.change_bp)} since ${longDate(then()).replace(/ \d{4}$/, "")}` : "" })))),
      el("details", { class: "x-table" }, el("summary", { text: "Every maturity as a table" }), el("table", null, el("thead", null, el("tr", null, ["Maturity", longDate(shown.asof), then() ? longDate(then()) : null, then() ? "Change" : null].filter(Boolean).map((text) => el("th", { scope: "col", text })))),
        el("tbody", null, shown.nodes.map((node) => el("tr", null, el("th", { scope: "row", text: long(node.tenor) }), el("td", { text: percent(node.value) }), then() ? el("td", { text: Number.isFinite(node.comparison?.value) ? percent(node.comparison.value) : "No figure" }) : null, then() ? el("td", { text: Number.isFinite(node.comparison?.change_bp) ? signedPoints(node.comparison.change_bp) : "" }) : null))))));
  }
  function paint(width) {
    if (!shown || width < 80) return;
    const tall = width < 560 ? 300 : 380, left = 46, right = 14, top = 14, foot = 34, nodes = shown.nodes, years = nodes.map((node) => node.tenor_years), reach = (value) => Math.sqrt(value), low = reach(years[0]), wide = reach(years.at(-1)) - low;
    const x = (value) => left + (reach(value) - low) / wide * (width - left - right), all = nodes.flatMap((node) => [node.value, node.comparison?.value]).filter(Number.isFinite), step = [.1, .2, .25, .5, 1].find((one) => (Math.max(...all) - Math.min(...all)) / one <= 6) || 2;
    const floor = Math.floor(Math.min(...all) / step - .15) * step, roof = Math.ceil(Math.max(...all) / step + .15) * step, y = (value) => top + (roof - value) / (roof - floor) * (tall - top - foot);
    const grid = [], ticks = [];
    for (let value = floor; value <= roof + 1e-9; value += step) grid.push(svg("path", { class: "x-grid", d: `M${left} ${y(value).toFixed(1)}H${width - right}` }), svg("text", { x: left - 10, y: (y(value) + 4).toFixed(1), "text-anchor": "end" }, `${value.toFixed(step < .5 ? 2 : 1)}%`));
    let free = -1;
    nodes.forEach((node, i) => { const at = x(years[i]); if (at < free && i < nodes.length - 1) return; ticks.push(svg("text", { x: at.toFixed(1), y: tall - 10, "text-anchor": i === 0 ? "start" : i === nodes.length - 1 ? "end" : "middle" }, node.tenor)); free = at + 30; });
    const track = (pick) => nodes.map((node, i) => [years[i], pick(node)]).filter(([, value]) => Number.isFinite(value)).map(([at, value], i) => `${i ? "L" : "M"}${x(at).toFixed(1)} ${y(value).toFixed(1)}`).join("");
    const marks = nodes.map((node, i) => {
      const at = x(years[i]), before = node.comparison?.value, one = svg("g", { class: `x-node${i === on ? " is-on" : ""}` },
        svg("rect", { class: "x-column", x: (at - 13).toFixed(1), y: top, width: 26, height: tall - top - foot }),
        Number.isFinite(before) ? [svg("path", { class: "x-tie", d: `M${at.toFixed(1)} ${y(before).toFixed(1)}V${y(node.value).toFixed(1)}` }), svg("circle", { class: "x-was", cx: at.toFixed(1), cy: y(before).toFixed(1), r: 3.5 })] : null,
        svg("circle", { class: "x-point", cx: at.toFixed(1), cy: y(node.value).toFixed(1), r: 5 }));
      return one;
    });
    const face = svg("svg", { width, height: tall, viewBox: `0 0 ${width} ${tall}`, tabindex: "0", "aria-label": `${shown.label}, ${longDate(shown.asof)}. ${nodes.length} maturities. The arrow keys move through them.` }, grid, ticks,
      svg("path", { class: "x-then", d: track((node) => node.comparison?.value) || "M0 0" }), svg("path", { class: "x-now-line", d: track((node) => node.value) }), marks);
    const pick = (i) => { on = i; marks.forEach((mark, k) => mark.classList.toggle("is-on", k === i)); tell(i); };
    const under = (event) => { const at = event.clientX - face.getBoundingClientRect().left; return nodes.reduce((best, _, i) => (Math.abs(x(years[i]) - at) < Math.abs(x(years[best]) - at) ? i : best), 0); };
    spoken(face, read);
    face.addEventListener("pointermove", (event) => { const i = under(event); if (i !== on) pick(i); });
    face.addEventListener("pointerdown", (event) => pick(under(event)));
    face.addEventListener("pointerleave", (event) => { if (event.pointerType !== "touch") pick(null); });
    face.addEventListener("keydown", (event) => { const by = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[event.key]; if (by) { event.preventDefault(); pick(on === null ? (by > 0 ? 0 : nodes.length - 1) : Math.max(0, Math.min(nodes.length - 1, on + by))); } });
    plot.replaceChildren(face, el("p", { class: "x-keys" }, el("span", null, el("i", { class: "x-main", "aria-hidden": "true" }), longDate(shown.asof)), then() ? el("span", null, el("i", { class: "x-was", "aria-hidden": "true" }), longDate(then())) : null));
  }
  addEventListener("hashchange", () => { const wanted = named(); if (wanted && wanted !== id) holder.querySelectorAll(".x-choices button")[CURVES.findIndex(([key]) => key === wanted)].click(); });
  onWidth(plot, paint);
  await load();
}
