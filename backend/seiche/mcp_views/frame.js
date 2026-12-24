// What both views share: the messages of the MCP Apps standard (version 2026-01-26) and a few small helpers. The page
// loads nothing from the network, and every word or figure is written as text, never as page code.
const KEY = "info.seiche/view", MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sept", "Oct", "Nov", "Dec"];
const view = document.getElementById("view");

const host = (() => {
  let last = 0;
  const waiting = new Map(), on = new Map();
  const post = (message) => parent.postMessage({ jsonrpc: "2.0", ...message }, "*");
  addEventListener("message", ({ source, data }) => {
    if (source !== parent || !data || data.jsonrpc !== "2.0") return;
    if (data.method) {
      const act = on.get(data.method);
      if (typeof act === "function") act(data.params || {});
      if (data.id !== undefined) post({ id: data.id, result: {} });        // a ping or a closing notice wants a reply
    } else if (waiting.has(data.id)) {
      const [done, failed] = waiting.get(data.id);
      waiting.delete(data.id);
      if (data.error) failed(new Error(data.error.message)); else done(data.result || {});
    }
  });
  return { on, tell: (method, params) => post({ method, params }),
    ask: (method, params) => new Promise((done, failed) => { waiting.set(++last, [done, failed]); post({ id: last, method, params }); }) };
})();

const make = (tag, set, ...inside) => {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(set || {})) {
    if (key.startsWith("--")) node.style.setProperty(key, value);
    else if (key in node && key !== "role") node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...inside.filter((part) => part !== null && part !== undefined));
  return node;
};
const known = (value) => typeof value === "number" && Number.isFinite(value);
const dateText = (iso, year = true) => {
  const [y, m, d] = String(iso || "").slice(0, 10).split("-").map(Number);
  return MONTHS[m - 1] ? `${d} ${MONTHS[m - 1]}${year ? ` ${y}` : ""}` : "";
};
const only = (text) => view.replaceChildren(make("p", { className: "note", textContent: text }));

const status = make("p", { id: "status", className: "note", role: "status" });
const link = (text, url) => {
  const node = make("button", { type: "button", textContent: text });
  node.onclick = () => host.ask("ui/open-link", { url }).catch(() => { status.textContent = url; });
  return node;
};
let telling = 0;
const tellModel = (text) => {                                // what the person looks at, for their next question
  clearTimeout(telling);
  telling = setTimeout(() => host.ask("ui/update-model-context", { content: [{ type: "text", text: `In the Seiche view, the person is looking at ${text}` }] }).catch(() => {}), 700);
};

/** Holds a line of changing words at the height of its longest ones, so nothing below it moves while the days play. */
const steady = (line, title, text, words) => {
  const longest = [...new Set(words.map((pair) => pair.join("\n")))].sort((a, b) => b.length - a.length).slice(0, 8).map((pair) => pair.split("\n"));
  let wide = 0;
  new ResizeObserver(() => {
    if (line.clientWidth === wide) return;
    wide = line.clientWidth;
    const now = [title.textContent, text.textContent];
    line.style.minHeight = "";
    const tall = longest.map(([a, b]) => { title.textContent = a; text.textContent = b; return line.offsetHeight; });
    [title.textContent, text.textContent] = now;
    line.style.minHeight = `${Math.max(...tall)}px`;
  }).observe(line);
};

/** Draws each answer the app hands over: draw(answer, what came beside it) returns the parts, or null when there is nothing to draw. */
function start(name, schema, draw) {
  host.on.set("ui/notifications/tool-result", (result) => {
    let answer = result.structuredContent;
    if (!answer) try { answer = JSON.parse(result.content?.find((part) => part.type === "text")?.text); } catch { answer = null; }
    const block = result._meta?.[KEY];
    let parts = null;
    try { if (answer && !result.isError) parts = draw(answer, block?.schema === schema ? block : null); } catch (error) { console.error(error); }
    if (parts) { status.textContent = ""; view.replaceChildren(...parts.filter(Boolean), status); }
    else only("There is no picture for this answer; the text above has what is on file.");
    view.setAttribute("aria-busy", "false");
  });
  host.on.set("ui/notifications/tool-cancelled", () => only("The question was stopped before an answer came."));
  host.ask("ui/initialize", { protocolVersion: "2026-01-26", appInfo: { name, version: "1.0.0" }, appCapabilities: { availableDisplayModes: ["inline"] } }).then(() => {
    host.tell("ui/notifications/initialized", {});
    let tall = 0;
    new ResizeObserver(() => {
      const height = Math.ceil(view.getBoundingClientRect().height);
      if (height !== tall) { tall = height; host.tell("ui/notifications/size-changed", { width: document.documentElement.clientWidth, height }); }
    }).observe(view);
  });
}
