// One search box for every page: "/" or Command K. It looks through the pages, the markets, currencies and curves the
// site draws, and the articles and letters. The lists load whole, whatever is typed, so no request says anything about a
// search and nothing typed leaves the browser.
import { el, file, goTo, longDate } from "./dom.js";

const SHOWN = 7;
// name, address, what it is, other words for it. frontend/tests/explore.test.mjs holds this list to the site map.
export const PAGES = [
  ["Dollar funding today", "/", "The board", "overview home seiche"], ["Funding desk", "/#today", "The board", "today liquidity desk"], ["Money-market desk", "/#money%20markets", "The board", "sofr effr repo bills"], ["Market atlas", "/#corpus", "The board", "world series coverage"],
  ["Currency workbench", "/#workbench", "The board", "forex fx pairs"], ["GIFT City desk", "/#gift%20city", "The board", "gold inr aed"], ["India geography", "/#geography", "The board", "states districts lending"], ["Research catalog", "/#research", "The board", "datasets sources"],
  ["Money markets, the evidence map", "/money-markets/", "Markets", "global money market coverage"], ["Ten money markets, side by side", "/markets/", "Markets", "world markets overnight policy rates"], ["Currencies", "/markets/forex/", "Markets", "forex foreign exchange fx reference rates"],
  ["Government yield curves and capital markets", "/markets/capital-markets/", "Markets", "bonds treasury duration"], ["China macro evidence", "/markets/china-macro/", "Markets", "nbs cpi ppi pmi"], ["India, the dollar and GIFT City", "/gift-city/", "Markets", "rupee call money gold uae"],
  ["Is the SOFR to IORB spread stress?", "/questions/sofr-iorb-spread/", "Question", "sofr iorb spread"], ["Why SOFR can trade above IORB", "/questions/why-sofr-above-iorb/", "Question", "sofr above iorb"], ["Are bank reserves scarce?", "/questions/are-bank-reserves-scarce/", "Question", "reserves ampleness"], ["Questions, answered with dates", "/questions/", "Question", "explained"],
  ["Articles", "/articles/", "Reading", "published research analysis"], ["Dated letters", "/dispatches/", "Reading", "dispatches dated letter archive"], ["Investigations", "/investigations/", "Reading", "stories"], ["The 282 billion dollar settlement test", "/investigations/the-282-billion-settlement-test/", "Reading", "treasury settlement tga"],
  ["How to read Seiche", "/guide", "Method", "plain guide glossary words"], ["Methodology", "/methodology", "Method", "how it is computed formulas"], ["The skeptic pack", "/skeptic", "Method", "tests doubts failures"], ["The ampleness check", "/ampleness", "Method", "reserves scarce ample"], ["The referee", "/referee", "Method", "claims checked"],
  ["For developers", "/developers", "Tools", "api mcp connect rest"], ["For quant agents", "/agents/quant/", "Tools", "langchain openbb agent"], ["A sample run of one agent tool", "/demo/", "Tools", "mcp example request response demo"], ["The OFR dataset", "/datasets/direct-ofr/", "Tools", "office of financial research data"],
  ["When to use Seiche", "/use-cases", "Page", "use cases"], ["Money-market research workflow", "/use-cases/money-market-research/", "Page", ""], ["Capital-market transmission workflow", "/use-cases/capital-market-transmission/", "Page", ""], ["China economy evidence workflow", "/use-cases/china-economy-evidence/", "Page", ""],
  ["Support Seiche", "/support", "Page", "donate"], ["Privacy", "/privacy", "Page", ""], ["Terms of use", "/terms", "Page", ""],
];
const START = ["/", "/markets/", "/markets/forex/", "/questions/", "/articles/", "/dispatches/", "/developers"];
const words = (text) => String(text).normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().match(/[a-z0-9]+/g) || [];

// Every typed word starts a word of the name: 0 when they open it in order, 1 when they are all there, null otherwise.
export function rank(name, query) {
  if (!query.length) return null;
  const have = words(name);
  if (query.every((word, i) => have[i]?.startsWith(word))) return 0;
  return query.every((word) => have.some((one) => one.startsWith(word))) ? 1 : null;
}

export function hits(list, query) {
  const asked = words(query), found = [];
  for (const one of list) {
    const best = [one.name, one.other].filter(Boolean).map((name) => rank(name, asked)).filter((n) => n !== null).sort()[0];
    if (best !== undefined) found.push({ ...one, best });
  }
  return found.sort((a, b) => a.best - b.best || a.name.length - b.name.length || a.name.localeCompare(b.name));
}

const capital = (text) => text[0].toUpperCase() + text.slice(1);
const lists = {
  pages: async () => PAGES.map(([name, href, note, other]) => ({ name, href, note, other })),
  things: async () => {
    const [{ MARKETS, slug }, { CURRENCIES }, { CURVES }] = await Promise.all([import("./markets.js"), import("./fx.js"), import("./curves.js")]);
    return [...MARKETS.map(([id, name, money]) => ({ name: `${name}, overnight money`, href: `/markets/#${slug(name)}`, note: "Day by day, with its central bank\u2019s rate", other: `${id} ${money}` })),
      ...CURRENCIES.map(([code, one, many]) => ({ name: capital(one), href: `/markets/forex/#${code.toLowerCase()}`, note: `${code}, reference rate day by day`, other: `${code} ${many}` })),
      ...CURVES.map(([, name]) => ({ name: `${name}, yield curve`, href: `/markets/capital-markets/#${name.toLowerCase().replace(/[^a-z]+/g, "-")}`, note: "Every published maturity", other: "bonds government yields" }))];
  },
  reading: async () => {
    const [articles, letters] = await Promise.all([file("/articles/index.json"), file("/dispatches/index.json")]);
    return [...articles.map((one) => ({ name: one.headline, href: `/articles/${one.slug}/`, note: `Article, ${longDate(one.date)}` })), ...letters.map((one) => ({ name: one.title, href: `/dispatches/${one.slug}`, note: `Letter, ${longDate(one.date)}` }))];
  },
};
const held = new Map();
const list = (name) => { if (!held.has(name)) held.set(name, lists[name]().catch(() => { held.delete(name); return null; })); return held.get(name); };
let box = null;

function build() {
  const input = el("input", { type: "search", autocomplete: "off", spellcheck: "false", maxlength: "120", "aria-label": "Find a market, a currency, an article or a page", placeholder: "A market, a currency, an article" });
  const rows = el("div", { class: "x-hits" }), status = el("p", { class: "x-said", "aria-live": "polite" });
  const dialog = el("dialog", { class: "x-find ph-no-capture", "aria-label": "Find" },
    el("form", { method: "dialog", onsubmit: (event) => { event.preventDefault(); (rows.querySelector("a.is-on") || rows.querySelector("a"))?.click(); } }, input, el("button", { type: "button", text: "Close", onclick: () => dialog.close() })),
    rows, status, el("p", { class: "x-foot", text: "What you type stays in this browser." }));
  document.body.append(dialog);
  let timer = 0, turn = 0;
  const row = (name, note, href, act) => el("a", { href, onclick: (event) => { if (act) { event.preventDefault(); dialog.close(); act(); } else if (!event.metaKey && !event.ctrlKey) dialog.close(); } }, el("b", { text: name }), note ? el("small", { text: note }) : null);
  const block = (title, some, more) => (some.length ? el("section", null, el("h3", { text: title }), some, more ? el("p", { text: more }) : null) : null);
  const mark = (i) => { const links = [...rows.querySelectorAll("a")]; links.forEach((link) => link.classList.remove("is-on")); const one = links[(i + links.length) % (links.length || 1)]; one?.classList.add("is-on"); one?.scrollIntoView({ block: "nearest" }); };
  const show = (...blocks) => { rows.replaceChildren(...blocks.filter(Boolean)); mark(0); };
  const here = () => [...document.querySelectorAll("h2")].filter((h) => h.textContent.trim() && h.getClientRects().length && !h.closest("dialog, footer, .x-rail")).slice(0, 12).map((h) => row(h.textContent.trim(), null, "#", () => goTo(h)));
  async function answer() {
    const typed = input.value.trim(), mine = ++turn, pages = (await list("pages")) || [];
    if (mine !== turn) return;
    if (!typed) {
      const known = new Map(pages.map((page) => [page.href, page]));
      status.textContent = "";
      return show(block("On this page", here()), block("Start here", START.filter((path) => known.has(path)).map((path) => row(known.get(path).name, known.get(path).note, path))));
    }
    const made = (title, some) => { const found = hits(some, typed); return { n: found.length, node: block(title, found.slice(0, SHOWN).map((one) => row(one.name, one.note, one.href)), found.length > SHOWN ? `${found.length - SHOWN} more: add a word.` : null) }; };
    const first = made("Pages", pages);
    show(first.node);
    status.textContent = "Looking through the markets, the articles and the letters\u2026";
    const [things, reading] = await Promise.all([list("things"), list("reading")]);
    if (mine !== turn) return;
    const rest = [made("Markets, currencies and curves", things || []), made("Articles and letters", reading || [])], total = first.n + rest[0].n + rest[1].n, missing = [things ? null : "markets", reading ? null : "articles and letters"].filter(Boolean);
    show(first.node, ...rest.map((one) => one.node));
    status.textContent = `${total ? `${total} found` : "Nothing found. Try fewer letters"}${missing.length ? `. The list of ${missing.join(", and that of ")} did not load.` : "."}`;
  }
  input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(answer, 90); });
  dialog.addEventListener("keydown", (event) => {
    const links = [...rows.querySelectorAll("a")], now = links.findIndex((link) => link.classList.contains("is-on"));
    if (event.key === "ArrowDown") { event.preventDefault(); mark(now + 1); } else if (event.key === "ArrowUp") { event.preventDefault(); mark(now - 1); }
  });
  dialog.addEventListener("click", (event) => { if (event.target === dialog) dialog.close(); });
  return { open() { if (!dialog.open) dialog.showModal(); input.select(); answer(); } };
}

export function openFind() { (box ||= build()).open(); }

export function installFind() {
  document.addEventListener("keydown", (event) => {
    const field = event.target.closest?.("input, textarea, select, [contenteditable]"), asked = (event.key === "k" || event.key === "K") && (event.metaKey || event.ctrlKey) && !event.altKey && !event.shiftKey;
    if (!asked && (event.key !== "/" || field || event.metaKey || event.ctrlKey || event.altKey)) return;
    event.preventDefault();
    openFind();
  });
  document.querySelector(".research-mast .research-api")?.before(el("button", { type: "button", class: "research-search", onclick: openFind }, "Find", el("kbd", { text: "/", "aria-hidden": "true" })));
}
