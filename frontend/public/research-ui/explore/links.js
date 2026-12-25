// What a page connects to: the links its own text carries, each with the kind of thing it leads to.
import { el, plain } from "./dom.js";
import { drawGraph } from "./graph.js";

const OWN = new Set(["seiche.info", "www.seiche.info", location.hostname]);
const SISTERS = new Map([["liquilens.in", "LiquiLens"], ["www.liquilens.in", "LiquiLens"], ["liquilens-undertow.com", "Undertow"], ["www.liquilens-undertow.com", "Undertow"]]);
const PLACES = [[/^\/(?:markets|money-markets|gift-city)\//, "Markets"], [/^\/questions\//, "Question"], [/^\/articles\/[^/]+/, "Article"], [/^\/(?:dispatches|weekly)\/[^/]+/, "Letter"], [/^\/investigations\/[^/]+\//, "Investigation"],
  [/^\/(?:methodology|skeptic|ampleness|referee|guide)\b/, "Method"], [/^\/(?:developers|agents|datasets|tg)\b/, "Tool or data"], [/^\//, "Page"]];
const ORDER = [...PLACES.map(([, name]) => name), "LiquiLens", "Undertow", "Data", "Source"];
const FILES = /\.(json|jsonld|csv|xml|txt|md|zip|py|png|jpe?g|svg)$/;
const SKIP = "nav, footer, .foot, .top, header.research-header, .x-stage, .x-graph, .x-clock, .x-tabs, .x-rail, dialog, .cards, .support-payment";

export function connections(scope) {
  const seen = new Set([location.pathname]), found = [];
  for (const link of scope.querySelectorAll("a[href]")) {
    if (link.closest(SKIP)) continue;
    const at = new URL(link.href, location.href), own = OWN.has(at.hostname), name = plain((link.querySelector("h1, h2, h3, h4, strong, b") || link).textContent).replace(/\s*[\u2192\u2197]$/, "");
    if (!/^https?:$/.test(at.protocol) || name.length < 3 || /^terms$/i.test(name)) continue;
    const key = own ? at.pathname + (at.pathname === "/" ? at.hash : "") : at.hostname + at.pathname;
    if (seen.has(key) || (own && (key === "/" || at.pathname === location.pathname))) continue;
    seen.add(key);
    const kind = own ? (at.pathname === "/" ? "The board" : FILES.test(at.pathname) ? "Data" : PLACES.find(([test]) => test.test(at.pathname))[1]) : SISTERS.get(at.hostname) || (/^api\./.test(at.hostname) ? "Data" : "Source");
    found.push({ link, name, kind, href: own ? at.pathname + at.search + at.hash : at.href, block: link.closest("p, li, td, dd, blockquote, h2, h3") || link });
  }
  return found;
}

const short = (text, most = 58) => (text.length > most ? `${text.slice(0, most - 2).trimEnd()}\u2026` : text);

// The same connections as a graph at the end of a page.
export function drawLinks(scope, place) {
  const found = connections(scope);
  if (found.length < 4) return null;
  const shown = found.slice().sort((a, b) => ORDER.indexOf(a.kind) - ORDER.indexOf(b.kind)).slice(0, 14), half = Math.ceil(shown.length / 2);
  const holder = el("div", { class: "x-graph is-wide" }), section = el("section", { class: "x-links" }, el("h2", { text: "What this page connects to" }), holder);
  place(section);
  drawGraph(holder, { name: "This page", nodes: shown.map((one, i) => ({ side: i < half ? "left" : "right", name: short(one.name), note: one.kind, href: one.href })), label: "What this page links to",
    hint: found.length > shown.length ? `${found.length - shown.length} more links are in the text.` : "Every line is a link in the text above." });
  return section;
}
