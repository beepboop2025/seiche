// The explore layer's front door on Seiche. scripts/research_shell.py adds this module to the committed pages and
// backend/seiche/family_shell.py to the pages written at publish time. What a page draws follows from its address, and
// the page itself keeps room for it (data-x-stage, data-x-graph). Each part below stands alone: when one fails, the page
// and the other parts stay as they were. Without JavaScript the page is complete as printed.
import { el, goTo, near, plain } from "./dom.js";
import { installFind } from "./find.js";

const path = location.pathname.replace(/\.html$/, ""), main = document.querySelector("main") || document.body, text = main.querySelector(":scope > .body");
const load = (name) => import(`./${name}.js`);
const safely = async (work) => { try { return await work(); } catch (error) { console.warn("explore:", error?.message || error); return null; } };
const stage = document.querySelector("[data-x-stage]"), graph = document.querySelector("[data-x-graph]");

// ---------------------------------------------------------------- dollar funding, the rows each page is about
const DOLLARS = {
  "/questions/": { title: "Six months of dollar funding, day by day", lead: "Each row is one published measure and each column is one day. Point at a day to read all of them, or hold one and compare from it." },
  "/questions/sofr-iorb-spread/": { title: "The spread on every published day", lead: "What overnight cash costs, against what the Federal Reserve pays banks to keep it, with the volume borrowed and the loans from the Fed on the same days.", ids: ["rate", "gap", "lent", "backstop"] },
  "/questions/why-sofr-above-iorb/": { title: "The days cash cost more than the Fed pays", lead: "A bar above the line is a day the question is about. The other rows say what else was published for that day.", ids: ["rate", "gap", "lent", "backstop"] },
  "/questions/are-bank-reserves-scarce/": { title: "Reserves, and what moved beside them", lead: "Reserves are a weekly average. The other rows are the places where scarce cash would be seen first, and the account it flows into.", ids: ["gap", "reserves", "treasury", "parked", "backstop"] },
  "/ampleness": { title: "The same measures, day by day", lead: "Reserves are a weekly average. The other rows are where scarce cash would be seen first, and the account it flows into.", ids: ["gap", "reserves", "treasury", "parked", "backstop"] },
  "/guide": { title: "What the board reads, day by day", lead: "Each row is one published measure and each column is one day. Point at a day to read all of them, or hold one and compare from it." },
};
const dollars = async () => { const { drawDollars } = await load("dollars"); await drawDollars(stage, DOLLARS[path]); };
// A weekly note is about the week that ends on its date.
const week = async () => { const { drawDollars } = await load("dollars"); await drawDollars(stage, { title: "The same week on the board", lead: "The board as it is published now, opened on the day of this note.", ids: ["rate", "gap", "lent", "backstop"], day: path.split("/")[2] }); };

// ---------------------------------------------------------------- the China catalogue: four identities, five steps, no value
async function china() {
  const { drawGraph } = await load("graph"), row = (one) => ({ name: plain(one.cells[1].textContent).replace(/ \(.*$/, ""), note: plain(one.cells[0].querySelector("strong").textContent), code: true, node: one });
  const steps = [...main.querySelectorAll("[aria-labelledby=chain-title] .ledger article")].map((one) => ({ name: plain(one.querySelector("h3").textContent), note: plain(one.querySelector("p").textContent), node: one }));
  const go = (one, side) => ({ side, name: one.name, note: one.note, code: one.code, href: "#", go: () => goTo(one.node) });
  drawGraph(graph, { name: "One receipt", nodes: [...[...main.querySelectorAll("[aria-labelledby=series-title] tbody tr")].map(row).map((one) => go(one, "left")), ...steps.map((one) => go(one, "right"))], row: 88,
    label: "The four catalogued series and the steps from an export to a public receipt", hint: "On the left, the series the catalogue names. On the right, the steps to a receipt. No value is published." });
}

const WORK = [
  [/^\/markets\/$/, async () => { const { drawMarkets } = await load("markets"); await drawMarkets(stage); }],
  [/^\/markets\/forex\/$/, async () => { const { drawCurrencies } = await load("fx"); await drawCurrencies(stage); }],
  [/^\/markets\/capital-markets\/$/, async () => { const { drawCurve } = await load("curves"); await drawCurve(stage); }],
  [/^\/markets\/china-macro\/$/, china],
  [/^\/gift-city\/$/, async () => { const { drawIndia } = await load("india"); await drawIndia(stage); }],
  [/^\/weekly\/\d{4}-\d\d-\d\d\/$/, week],
  [/^\/(?:articles|dispatches)\/$/, async () => { const { drawDays } = await load("days"); drawDays(stage, main); }],
  [/^\/(?:developers|agents\/quant\/)$/, async () => { const { drawAsk } = await load("ask"); drawAsk(stage); }],
];

// The end of the page's own text, before its closing links.
function last(part) {
  const after = main.querySelector(":scope > .foot, :scope > .hub-footer, :scope > .company-footer, :scope > .desk-footer, :scope > footer");
  if (after) after.before(part); else main.append(part);
}

// A letter, an article or a note is about one day. When that day is on the board, its overnight dollars stand at the end.
async function thatDay() {
  const day = /\d{4}-\d\d-\d\d/.exec(path)?.[0], mark = day && el("div", { class: "x-mark-end" });
  if (!day) return;
  last(mark);
  near(mark, () => safely(async () => {
    const { drawDollars } = await load("dollars"), holder = el("section", { class: "x-stage is-late" });
    if (await drawDollars(holder, { title: "Overnight dollars around that day", lead: "The board as it is published now, opened on the day of this page.", ids: ["rate", "gap", "lent", "backstop"], day })) mark.replaceWith(holder); else mark.remove();
  }), "900px");
}

installFind();
const work = DOLLARS[path] && stage ? dollars : WORK.find(([test]) => test.test(path))?.[1];
if (work && (stage || graph)) near(stage || graph, async () => {
  await safely(work);
  for (const one of [stage, graph]) if (one && !one.classList.contains("is-drawn")) one.remove();
}, "700px");
await safely(async () => {
  // The method pages print a table's headings as the first row of its body; the tools read them from a head of their own.
  for (const table of main.querySelectorAll("table")) { const first = table.rows[0]; if (!table.tHead && first?.cells.length > 1 && [...first.cells].every((cell) => cell.tagName === "TH")) table.createTHead().append(first); }
  const { upgradeAll } = await load("tables");
  upgradeAll(main);
});
await safely(async () => { const { drawClock } = await load("clock"); if (!/^\/(?:articles|dispatches)\/$/.test(path)) drawClock(main, last); });
await safely(async () => { if (text) { const { drawRail } = await load("rail"); drawRail(text); } else { const { drawLinks } = await load("links"); drawLinks(main, last); } });
await safely(async () => { const { drawTabs } = await load("tabs"); drawTabs(main); });
if (text) await safely(thatDay);
