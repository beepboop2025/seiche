// Try the public API on the page: choose a question, see the request it makes, send it and open the answer branch by
// branch. Only these addresses can be asked, each with choices of its own, so nothing a reader types is ever sent.
import { choices, count, el } from "./dom.js";

const API = "https://api.seiche.info";
const DAYS = [["30", "30 days"], ["90", "90 days"], ["365", "a year"]];
const ASKS = [
  { name: "One market", says: "What overnight money costs in a market, what its central bank sets, and where today stands in its own past.", picks: [["Market", [["US-USD", "United States"], ["EA-EUR", "Euro area"], ["UK-GBP", "United Kingdom"], ["JP-JPY", "Japan"], ["CA-CAD", "Canada"], ["AU-AUD", "Australia"], ["IN-INR", "India"]]]], path: ([market]) => `/api/v2/rates/funding-conditions?markets=${market}` },
  { name: "One rate, day by day", says: "Every published day of one rate, with its publisher, its unit and its dates.", picks: [["Rate", [["US.NYFED.SOFR_MEDIAN", "SOFR, United States"], ["EA.ECB.ESTR", "\u20acSTR, euro area"], ["GB.BOE.SONIA", "SONIA, United Kingdom"], ["JP.BOJ.TONA", "TONA, Japan"], ["IN.MARKET.CALL_WAR", "Call money, India"]]], ["For", DAYS]], path: ([id, days]) => `/api/v2/rates/series/${id}?days=${days}` },
  { name: "A yield curve", says: "What a government pays to borrow, at every maturity its publisher prints.", picks: [["Curve", [["US_TREASURY_PAR", "United States"], ["EA_AAA_SPOT", "Euro area, AAA"], ["GB_BOE_ZERO", "United Kingdom"], ["JP_MOF_CMT", "Japan"], ["CA_GOC_BENCHMARK", "Canada"]]]], path: ([id]) => `/api/v2/rates/curves/${id}` },
  { name: "Two currencies", says: "One currency against 29 others, and one pair day by day, from the European Central Bank\u2019s reference rates.", picks: [["From", [["USD", "US dollar"], ["EUR", "Euro"], ["GBP", "British pound"]]], ["To", [["INR", "Indian rupee"], ["JPY", "Japanese yen"], ["CNY", "Chinese yuan"], ["CHF", "Swiss franc"]]], ["For", DAYS]], path: ([base, quote, days]) => `/api/v2/market-workbench?provider=ecb&base=${base}&quote=${quote}&days=${days}` },
];
const LONG = 40;

// A value of the answer: words for a single one, a branch that fills itself when opened for a list or a group.
function branch(name, value) {
  if (value === null || typeof value !== "object") return el("p", null, el("b", { text: name }), " ", el("span", { class: value === null ? "is-none" : null, text: value === null ? "null" : typeof value === "string" ? value : String(value) }));
  const entries = Object.entries(value), many = Array.isArray(value), fold = el("details", null, el("summary", null, el("b", { text: name }), " ", el("small", { text: many ? `${count(entries.length)} in a list` : `${entries.length} fields` })));
  const fill = () => { if (fold.childElementCount > 1) return; fold.append(el("div", null, entries.slice(0, LONG).map(([key, one]) => branch(many ? String(Number(key) + 1) : key, one)), entries.length > LONG ? el("p", { class: "is-none", text: `${count(entries.length - LONG)} more in the full answer` }) : null)); };
  fold.addEventListener("toggle", () => { if (fold.open) fill(); });
  return fold;
}

export function drawAsk(holder) {
  let asked = ASKS[0], picked = [], turn = 0;
  const says = el("p", { class: "x-read" }), fields = el("div", { class: "x-fields" }), line = el("code", { class: "x-line-code" }), answer = el("div", { class: "x-answer", "aria-live": "polite" });
  const send = el("button", { type: "button", class: "x-go", text: "Send it", onclick: go }), copy = el("button", { type: "button", class: "x-hold", text: "Copy the command", onclick: async () => { try { await navigator.clipboard.writeText(command()); copy.textContent = "Copied"; } catch { copy.textContent = "Select the line above to copy it"; } setTimeout(() => { copy.textContent = "Copy the command"; }, 2200); } });
  const address = () => API + asked.path(picked), command = () => `curl "${address()}"`;
  const show = () => { turn += 1; line.textContent = command(); answer.replaceChildren(); };
  const choose = (name) => {
    asked = ASKS.find((one) => one.name === name);
    picked = asked.picks.map(([, list]) => list[0][0]);
    says.textContent = asked.says;
    fields.replaceChildren(...asked.picks.map(([label, list], i) => el("label", { class: "x-pick" }, `${label} `, el("select", { onchange: (event) => { picked[i] = event.target.value; show(); } }, list.map(([value, text]) => el("option", { value, text }))))));
    show();
  };
  async function go() {
    const mine = ++turn, began = performance.now();
    answer.replaceChildren(el("p", { class: "x-said", text: "Sent. Waiting for the answer." }));
    try {
      const got = await fetch(address(), { credentials: "omit", signal: AbortSignal.timeout(45000) }), body = await got.text(), took = ((performance.now() - began) / 1000).toFixed(1);
      if (mine !== turn) return;
      let read = null;
      try { read = JSON.parse(body); } catch { /* an answer that is not JSON is shown as its status only */ }
      answer.replaceChildren(el("p", { class: "x-said", text: `${got.status} in ${took} seconds, ${(body.length / 1024).toFixed(1)} KB. ${got.ok ? "Open any part of the answer." : got.status === 429 ? "That is as often as one reader may ask in a minute." : "The API refused this request."}` }), read ? el("div", { class: "x-tree" }, Object.entries(read).map(([key, one]) => branch(key, one))) : "");
    } catch { if (mine === turn) answer.replaceChildren(el("p", { class: "x-said", text: "No answer came back. The command above works from a terminal too." })); }
  }
  holder.replaceChildren(el("div", { class: "x-head" }, el("h2", { text: "Ask the API from here" }), says), el("div", { class: "x-bar" }, choices("What to ask", ASKS.map((one) => [one.name, one.name]), asked.name, choose), fields), line, el("div", { class: "x-does" }, send, copy), answer);
  holder.classList.add("is-drawn");
  choose(asked.name);
}
