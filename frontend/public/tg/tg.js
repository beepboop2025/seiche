// Seiche in Telegram: the Mini App page at seiche.info/tg/.
//
// One public request: the snapshot the desk reads (api.seiche.info/api/overview), or this
// site's published static copy of it when the API cannot be read. The page shows Funding Pop
// with its research-only label, the snapshot's data health and source clocks, and links into
// seiche.info, in the website's own words. Every served string is written as text. Nothing is
// reconstructed: a withheld, missing or unreadable reading says so and is never shown as calm.
// The page reads no Telegram user data and sends nothing to Telegram.
//
// The pure functions are exported for frontend/tests/telegramMiniApp.test.mjs; the page wires
// itself only when a document exists.

export const API_URL = "https://api.seiche.info/api/overview";
export const STATIC_URL = "/data/overview.json";
const MAX_CHARS = 4_000_000;
const TIMEOUT_MS = 12_000;

// Start parameters a t.me link may carry, and the section each one opens.
export const SECTIONS = Object.freeze({
  funding_pop: "funding-pop", health: "health", rights: "rights", desk: "desk",
});

// The website's words (src/boardRequest.ts, src/FundingPreview.tsx, src/tabs/Forecast.tsx and
// src/tabs/Today.tsx) and the MCP's (backend/seiche/mcp_server.py).
export const WITHHELD_BOARD = "The legacy funding board, its composite reading, deep layer and derived "
  + "narratives are withheld pending source-rights qualification. Values are not reconstructed, and a withheld "
  + "reading is not a calm, zero or last-known reading. Money markets, Market workbench and Research remain available.";
export const UNREADABLE = "The snapshot could not be loaded. Try again or open the funding desk.";
export const NO_POP = "This completed snapshot carries no Funding Pop block. Nothing is filled in.";
export const POP_WITHHELD = "Funding Pop is withheld in this snapshot pending source-rights qualification. "
  + "A withheld reading is not a calm, zero or last-known reading.";
export const FLAT_WATER = "Flat water: no live pop in the last 5 business days; that IS the reading.";
export const NO_LIVE = "This snapshot carries no live pop reading. Nothing is filled in.";
export const NO_CLOCKS = "Source clocks are not in this snapshot. Nothing is filled in.";
const STATE_ORDER = ["fresh", "aging", "stale", "dead", "unknown"];

const isObject = (value) => Boolean(value) && typeof value === "object" && !Array.isArray(value);
const isNumber = (value) => typeof value === "number" && Number.isFinite(value);
const isDate = (value) => typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value);
const isClock = (value) => typeof value === "string"
  && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/.test(value);
const words = (value, limit = 400) => (typeof value === "string" && value.trim()
  ? value.trim().slice(0, limit) : null);

/** The desk's number format (src/lib.tsx fmt), with "Unavailable" for anything not a finite number. */
export function fmt(value, digits = 1) {
  if (!isNumber(value)) return "Unavailable";
  return value.toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits });
}

const percent = (value) => (isNumber(value) ? `${fmt(value * 100, 0)}%` : "Unavailable");
const plain = (value) => (isNumber(value) ? String(value) : "Unavailable");

// Python's f"{skill:+.3f}". The engine publishes skill rounded to three decimals, so toFixed(3)
// never meets a tie that Python would round differently.
function signed(value) {
  return (value < 0 || Object.is(value, -0) ? "-" : "+") + Math.abs(value).toFixed(3);
}

/**
 * The label quoted beside Funding Pop's probabilities on every surface: a port of
 * backend/seiche/engines/funding_pop.py research_label, built from the block's own walk-forward
 * validation and never typed by hand, so it stays true whatever the skill's sign.
 */
export function researchLabel(block) {
  const validation = isObject(block) ? block.validation : null;
  const parts = [];
  for (const target of ["sticky", "escalates"]) {
    const row = isObject(validation) ? validation[target] : null;
    const skill = isObject(row) ? row.skill : null;
    if (isNumber(skill)) parts.push(`${target} skill ${signed(skill)}`);
  }
  const scored = parts.length ? `${parts.join(", ")} vs the base rate` : "skill not yet scored";
  return `research only, not validated: ${scored}`;
}

/** Funding Pop's canonical key first, then the riptide alias the board still publishes. */
export function fundingPopBlock(snapshot) {
  const deep = isObject(snapshot) && isObject(snapshot.deep) ? snapshot.deep : null;
  if (!deep) return null;
  if (isObject(deep.funding_pop)) return { key: "funding_pop", block: deep.funding_pop };
  if (isObject(deep.riptide)) return { key: "riptide", block: deep.riptide };
  return null;
}

function rightsStatus(snapshot, key) {
  const projection = isObject(snapshot) && isObject(snapshot.rights_projection)
    && isObject(snapshot.rights_projection.deep) ? snapshot.rights_projection.deep : null;
  const entry = projection && isObject(projection[key]) ? projection[key] : null;
  return entry && typeof entry.status === "string" ? entry.status : null;
}

function receiptRow(receipt) {
  if (!isObject(receipt) || !isDate(receipt.date)) return null;
  const outcome = (value) => (value === true ? "yes" : value === false ? "no" : "Unavailable");
  return {
    date: receipt.date,
    size: isNumber(receipt.pop_bp) ? `${fmt(receipt.pop_bp, 1)}bp` : "Unavailable",
    bucket: words(receipt.bucket, 40)?.replace("_", "-") ?? "Unavailable",
    stuck: outcome(receipt.stuck),
    escalated: outcome(receipt.escalated),
  };
}

/** What the Funding Pop card shows for one snapshot, in the desk's words. */
export function fundingPopView(snapshot) {
  const found = fundingPopBlock(snapshot);
  if (!found) return { state: "unavailable", lines: [NO_POP] };
  const { key, block } = found;
  const status = rightsStatus(snapshot, key);
  if (block.availability === "withheld" || (status !== null && status !== "public")) {
    return { state: "withheld", lines: [POP_WITHHELD] };
  }
  if (block.ok !== true) {
    const reason = words(block.reason, 200);
    return {
      state: "unavailable",
      lines: [reason
        ? `Funding Pop is unavailable in this snapshot: ${reason}. Nothing is filled in.`
        : "Funding Pop is unavailable in this snapshot. Nothing is filled in."],
    };
  }
  const live = isObject(block.live) ? block.live : null;
  let reading;
  if (live) {
    const bucket = words(live.bucket, 40)?.replace("_", "-") ?? "Unavailable";
    const date = isDate(live.date) ? live.date : "Unavailable";
    const cosign = live.rrp_cosigned === true ? "present (choreography)"
      : live.rrp_cosigned === false ? "ABSENT (scarcity)" : "Unavailable";
    reading = {
      figure: percent(live.p_sticky),
      verdict: words(live.verdict, 200) ?? "Unavailable",
      coverage: `${plain(live.pop_bp)}bp pop on ${date} (${bucket}, ${plain(live.age_bd)}bd ago) · `
        + `P(escalates to ≥10bp) ${percent(live.p_escalates)} · RRP co-sign ${cosign}`,
    };
  }
  const base = isObject(block.sticky_base) ? block.sticky_base : {};
  const ci = Array.isArray(base.ci95) && base.ci95.length === 2 && base.ci95.every(isNumber)
    ? ` (CI ${fmt(base.ci95[0] * 100, 0)} to ${fmt(base.ci95[1] * 100, 0)}%)` : "";
  const sticky = isObject(block.validation) && isObject(block.validation.sticky) ? block.validation.sticky : {};
  const evidence = isObject(block.historical_evidence) ? block.historical_evidence : {};
  const evidenceStatus = words(evidence.status, 80);
  const evidenceReason = words(evidence.reason, 300);
  return {
    state: "research",
    label: researchLabel(block),
    asof: isDate(block.asof) ? block.asof : null,
    reading: reading ?? null,
    quiet: reading ? null : block.flat_water === true ? FLAT_WATER : NO_LIVE,
    skill: `sticky base rate ${percent(base.rate)}${ci} over ${plain(block.n_resolved)} resolved pops · `
      + `walk-forward: AUROC ${fmt(sticky.auroc, 2)} · Brier ${fmt(sticky.brier, 4)} vs base ${fmt(sticky.brier_base, 4)}`,
    receipts: (Array.isArray(block.receipts) ? block.receipts : []).map(receiptRow).filter(Boolean).slice(-24),
    evidence: [
      evidenceStatus ? `Historical evidence: ${evidenceStatus}${evidenceReason ? ` (${evidenceReason})` : ""}.` : null,
      `Validated backtest: ${block.validated_backtest === true ? "yes" : "no"}. `
        + `Real-money eligible: ${block.real_money_eligible === true ? "yes" : "no"}.`,
    ].filter(Boolean),
  };
}

/** Data health and source clocks for one snapshot, in the words of the desk's data contract. */
export function healthView(snapshot) {
  const faults = isObject(snapshot) && Array.isArray(snapshot.faults) ? snapshot.faults : null;
  const view = {
    assembled: isObject(snapshot) && isClock(snapshot.generated_at) ? snapshot.generated_at : "time unavailable",
    release: isObject(snapshot) ? words(snapshot.version, 64) : null,
    faultLine: faults === null ? "Source-health status unavailable."
      : faults.length ? `${faults.length} source issue${faults.length === 1 ? "" : "s"} reported in this snapshot.`
        : "No source faults reported in this snapshot.",
    faults: (faults ?? []).slice(0, 20).map((fault) => (typeof fault === "string" ? fault : JSON.stringify(fault)))
      .map((fault) => String(fault).slice(0, 300)),
    contract: null,
  };
  const quality = isObject(snapshot) && isObject(snapshot.data_quality) ? snapshot.data_quality : null;
  if (!quality) return view;
  const counts = isObject(quality.status_counts) ? quality.status_counts : {};
  const states = [...STATE_ORDER, ...Object.keys(counts).filter((state) => !STATE_ORDER.includes(state)).sort()]
    .filter((state) => isNumber(counts[state]))
    .map((state) => `${state} ${counts[state]}`);
  view.contract = {
    facts: [
      isNumber(quality.source_count) ? `${quality.source_count} source series` : null,
      isNumber(quality.fresh_share_pct) ? `${fmt(quality.fresh_share_pct, 1)}% of dated active sources fresh`
        : "native lags shown",
      isNumber(quality.unclassified_source_count) && quality.unclassified_source_count > 0
        ? `${quality.unclassified_source_count} table feeds carry fetch clocks only` : null,
    ].filter(Boolean),
    states: states.length ? `Source clocks by state: ${states.join(" · ")}` : null,
    clocks: (Array.isArray(quality.headline_ages) ? quality.headline_ages : [])
      .filter((row) => isObject(row) && words(row.series, 64))
      .slice(0, 24)
      .map((row) => ({
        series: words(row.series, 64),
        observed: isDate(row.asof) ? row.asof : "Unavailable",
        age: isNumber(row.age_days) ? `${row.age_days} day${row.age_days === 1 ? "" : "s"}` : "Unavailable",
      })),
    note: words(quality.publication_note, 400)
      ?? "Official series retain their native publication lags; absence is never imputed as calm.",
    fetches: isClock(quality.oldest_fetch_at) && isClock(quality.last_fetch_at)
      ? `Oldest source fetch ${quality.oldest_fetch_at}; latest ${quality.last_fetch_at}.` : null,
  };
  return view;
}

/** The snapshot's own source-rights statement: its policy, rule and withheld sections. */
export function rightsView(snapshot) {
  const projection = isObject(snapshot) && isObject(snapshot.rights_projection) ? snapshot.rights_projection : null;
  if (!projection) return [];
  const policy = words(projection.policy, 120);
  const rule = words(projection.rule, 600);
  const withheld = Array.isArray(projection.withheld_sections)
    ? projection.withheld_sections.map((name) => words(name, 64)).filter(Boolean) : [];
  return [
    policy ? { kind: "policy", text: `Policy ${policy}.` } : null,
    rule ? { kind: "rule", text: rule } : null,
    withheld.length ? { kind: "withheld", text: `Withheld sections: ${withheld.join(", ")}.` } : null,
  ].filter(Boolean);
}

/** The publisher served its source-rights restriction instead of a snapshot. */
export function sourceRightsRestriction(body) {
  return isObject(body) && body.schema === "seiche.source-rights-restriction.v1"
    && body.category === "source_rights_restricted";
}

async function readSnapshot(fetchImpl, url, signal) {
  const response = await fetchImpl(url, {
    credentials: "omit", signal, cache: "no-store", headers: { Accept: "application/json" },
  });
  const raw = await response.text();
  if (raw.length > MAX_CHARS) throw new Error("The published snapshot could not be read.");
  let body = null;
  try { body = JSON.parse(raw); } catch { body = null; }
  if (sourceRightsRestriction(body)) return { withheld: true };
  if (!response.ok || !isObject(body) || !isClock(body.generated_at)) {
    throw new Error("The published snapshot could not be read.");
  }
  return { snapshot: body };
}

/** The API first, then this site's published static copy; each carries its own clock. */
export async function loadSnapshot(fetchImpl = globalThis.fetch, options = {}) {
  const sources = [[options.apiUrl ?? API_URL, "api"], [options.staticUrl ?? STATIC_URL, "static"]];
  let withheld = false;
  for (const [url, origin] of sources) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), options.timeoutMs ?? TIMEOUT_MS);
    try {
      const result = await readSnapshot(fetchImpl, url, controller.signal);
      if (result.withheld) { withheld = true; continue; }
      return { state: "ready", origin, snapshot: result.snapshot, retrievedAt: new Date().toISOString() };
    } catch {
      // The next source is tried; a failed read never fills anything in.
    } finally {
      clearTimeout(timer);
    }
  }
  return { state: withheld ? "withheld" : "unreadable" };
}

/** Inside Telegram the client passes signed launch data or names its platform. */
export function insideTelegram(webApp) {
  return isObject(webApp) && typeof webApp.ready === "function"
    && ((typeof webApp.initData === "string" && webApp.initData.length > 0)
      || (typeof webApp.platform === "string" && webApp.platform !== "" && webApp.platform !== "unknown"));
}

/**
 * How a tapped link leaves the Mini App. Telegram Web shows this page in a frame, and every
 * other seiche.info page refuses framing, so each https link opens outside it: t.me links in
 * Telegram, the rest in the browser. Links within this page stay here.
 */
export function linkAction(href, pageHref) {
  let url;
  let page;
  try { url = new URL(href, pageHref); page = new URL(pageHref); } catch { return null; }
  if (url.protocol !== "https:") return null;
  if (url.origin === page.origin && url.pathname === page.pathname && url.search === page.search) return null;
  return url.hostname === "t.me" ? "telegram" : "external";
}

/** The section a launch's start parameter names, when it names one this page has. */
export function startSection(webApp) {
  const param = isObject(webApp) && isObject(webApp.initDataUnsafe) ? webApp.initDataUnsafe.start_param : null;
  return typeof param === "string" && Object.hasOwn(SECTIONS, param) ? SECTIONS[param] : null;
}

export function wireTelegram(win) {
  const webApp = win?.Telegram?.WebApp;
  if (!insideTelegram(webApp)) return null;
  win.document.documentElement.dataset.telegram = typeof webApp.platform === "string" ? webApp.platform : "";
  webApp.ready();
  if (typeof webApp.expand === "function") webApp.expand();
  const canOpen = typeof webApp.isVersionAtLeast === "function" && webApp.isVersionAtLeast("6.1")
    && typeof webApp.openLink === "function" && typeof webApp.openTelegramLink === "function";
  if (canOpen) {
    win.document.addEventListener("click", (event) => {
      if (event.defaultPrevented || event.button !== 0
          || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const link = typeof event.target?.closest === "function" ? event.target.closest("a[href]") : null;
      if (!link) return;
      const action = linkAction(link.href, win.location.href);
      if (!action) return;
      event.preventDefault();
      if (action === "telegram") {
        webApp.HapticFeedback?.impactOccurred?.("light");
        webApp.openTelegramLink(link.href);
      } else {
        webApp.openLink(link.href);
      }
    });
  }
  return webApp;
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function table(caption, headings, rows) {
  const wrap = el("div", "tg-table");
  const grid = el("table");
  grid.append(el("caption", "", caption));
  const head = el("tr");
  for (const heading of headings) {
    const cell = el("th", "", heading);
    cell.scope = "col";
    head.append(cell);
  }
  grid.append(el("thead"), el("tbody"));
  grid.tHead.append(head);
  for (const row of rows) {
    const line = el("tr");
    for (const value of row) line.append(el("td", "", value));
    grid.tBodies[0].append(line);
  }
  wrap.append(grid);
  return wrap;
}

function renderPop(root, result) {
  if (result.state !== "ready") {
    root.replaceChildren(el("p", "tg-state", result.state === "withheld" ? WITHHELD_BOARD : UNREADABLE));
    return;
  }
  const view = fundingPopView(result.snapshot);
  if (view.state !== "research") {
    root.replaceChildren(el("p", "tg-state", view.lines[0]));
    return;
  }
  const nodes = [el("p", "tg-label", view.label)];
  if (view.reading) {
    const figure = el("p", "tg-figure");
    figure.append(el("strong", "", view.reading.figure), el("span", "", " P(sticky)"));
    nodes.push(figure, el("p", "tg-reading", view.reading.verdict), el("p", "tg-meta", view.reading.coverage));
  } else {
    nodes.push(el("p", "tg-reading", view.quiet));
  }
  nodes.push(el("p", "tg-meta", view.skill));
  if (view.asof) nodes.push(el("p", "tg-meta", `Funding Pop as of ${view.asof}.`));
  if (view.receipts.length) {
    const details = el("details", "tg-details");
    details.append(el("summary", "", `Receipts: ${view.receipts.length} pops`));
    details.append(table("Each pop and what followed it", ["pop", "size", "bucket", "stuck", "escalated"],
      view.receipts.map((row) => [row.date, row.size, row.bucket, row.stuck, row.escalated])));
    nodes.push(details);
  }
  for (const line of view.evidence) nodes.push(el("p", "tg-note", line));
  root.replaceChildren(...nodes);
}

function renderHealth(root, result) {
  if (result.state !== "ready") {
    root.replaceChildren(el("p", "tg-state", result.state === "withheld"
      ? "Source-health status unavailable." : UNREADABLE));
    return;
  }
  const view = healthView(result.snapshot);
  const nodes = [
    el("p", "tg-meta", `Snapshot assembled: ${view.assembled}${view.release ? ` · Release ${view.release}` : ""}`),
    el("p", "tg-meta", `Retrieved: ${result.retrievedAt} from ${result.origin === "api"
      ? "api.seiche.info" : "this site's published static copy, because the API could not be read"}`),
    el("p", "tg-reading", view.faultLine),
  ];
  if (view.faults.length) {
    const list = el("ul", "tg-list");
    for (const fault of view.faults) list.append(el("li", "", fault));
    nodes.push(list);
  }
  if (!view.contract) {
    nodes.push(el("p", "tg-state", NO_CLOCKS));
  } else {
    const facts = el("ul", "tg-facts");
    for (const fact of view.contract.facts) facts.append(el("li", "", fact));
    nodes.push(facts);
    if (view.contract.states) nodes.push(el("p", "tg-meta", view.contract.states));
    if (view.contract.clocks.length) {
      nodes.push(table("Headline series and their source clocks", ["series", "observed", "age"],
        view.contract.clocks.map((row) => [row.series, row.observed, row.age])));
    }
    nodes.push(el("p", "tg-note", view.contract.note));
    if (view.contract.fetches) nodes.push(el("p", "tg-meta", view.contract.fetches));
  }
  root.replaceChildren(...nodes);
}

function renderRights(root, result) {
  const lines = result.state === "ready" ? rightsView(result.snapshot) : [];
  root.replaceChildren(...lines.map((line) => el("p", line.kind === "rule" ? "" : "tg-meta", line.text)));
}

// Telegram Web frames this page; without the Mini App script, a plain link would try to load
// a seiche.info page that refuses framing, so links open in a new browsing context instead.
function unframeLinks(win) {
  if (win.self === win.top) return;
  for (const link of win.document.querySelectorAll("a[href]")) {
    if (linkAction(link.href, win.location.href)) {
      link.target = "_blank";
      link.rel = "noopener";
    }
  }
}

if (typeof document !== "undefined" && typeof window !== "undefined") {
  const boot = () => {
    const webApp = wireTelegram(window);
    if (!webApp) unframeLinks(window);
    const pop = document.querySelector("[data-pop-body]");
    const health = document.querySelector("[data-health-body]");
    const rights = document.querySelector("[data-rights-body]");
    const retry = document.querySelector("[data-retry]");
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches === true;
    let opened = false;
    const run = () => {
      for (const root of [pop, health]) root?.setAttribute("aria-busy", "true");
      if (retry) retry.hidden = true;
      loadSnapshot().then((result) => {
        if (pop) renderPop(pop, result);
        if (health) renderHealth(health, result);
        if (rights) renderRights(rights, result);
        for (const root of [pop, health]) root?.removeAttribute("aria-busy");
        if (retry) retry.hidden = result.state === "ready";
        const section = opened ? null : startSection(webApp);
        opened = true;
        if (section) document.getElementById(section)?.scrollIntoView({ block: "start", behavior: reduced ? "auto" : "smooth" });
      });
    };
    retry?.addEventListener("click", run);
    run();
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot, { once: true });
  else boot();
}
