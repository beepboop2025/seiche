// Shared with liquilens.in: change it there, then run scripts/sync_explore.py.
// Small shared helpers for the explore layer. Everything a page or a file says reaches the page through
// textContent, never as markup, and every style is set by property, which the page policy allows.
const NS = "http://www.w3.org/2000/svg";

function fill(node, props, kids) {
  for (const [name, value] of Object.entries(props || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (name === "text") node.textContent = value;
    else if (name === "class") node.setAttribute("class", value);
    else if (name === "style") for (const [key, set] of Object.entries(value)) node.style.setProperty(key, set);
    else if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value === true ? "" : value);
  }
  node.append(...kids.flat().filter((kid) => kid !== null && kid !== undefined && kid !== false));
  return node;
}

export const el = (tag, props, ...kids) => fill(document.createElement(tag), props, kids);
export const svg = (tag, props, ...kids) => fill(document.createElementNS(NS, tag), props, kids);

// The words cut to fit a width, measured in the letters the drawing uses.
let ruler = null;
export function fit(words, room, size = 13) {
  ruler ||= document.createElement("canvas").getContext("2d");
  ruler.font = `${size}px ${getComputedStyle(document.documentElement).getPropertyValue("--research-font") || "sans-serif"}`;
  if (ruler.measureText(words).width <= room) return words;
  let end = words.length;
  while (end > 1 && ruler.measureText(`${words.slice(0, end).trimEnd()}\u2026`).width > room) end -= 1;
  return `${words.slice(0, end).trimEnd()}\u2026`;
}

const whole = new Intl.NumberFormat("en-IN");
export const count = (n) => whole.format(n);
export const companies = (n) => `${count(n)} ${n === 1 ? "company" : "companies"}`;
export const signed = (n) => (n > 0 ? `${n}% above normal` : n < 0 ? `${-n}% below normal` : "at its normal");

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
export const longDate = (iso) => {
  const [y, m, d] = iso.split("-").map(Number);
  return `${d} ${MONTHS[m - 1]} ${y}`;
};
export const day = (iso) => Date.parse(`${iso.slice(0, 10)}T00:00:00Z`) / 864e5;

export const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
export const phone = () => matchMedia("(max-width: 760px)").matches;

const files = new Map();
// One request per file and page, however many parts ask for it.
export function file(name) {
  if (!files.has(name)) {
    files.set(name, fetch(name, { credentials: "omit" }).then((answer) => {
      if (!answer.ok) throw new Error(`${name} ${answer.status}`);
      return answer.json();
    }));
  }
  return files.get(name);
}
export const data = (name) => file(`/research-ui/explore/${name}.json`);

// The page's own facts, as printed: every term of every fact list with the text beside it.
export function facts(scope = document) {
  const found = new Map();
  for (const term of scope.querySelectorAll("dl dt")) {
    const value = term.nextElementSibling;
    if (value?.tagName === "DD" && !found.has(plain(term.textContent))) found.set(plain(term.textContent), { term, value, text: value.textContent.trim() });
  }
  return found;
}
export const plain = (text) => text.replace(/[\u2018\u2019]/g, "'").replace(/\s+/g, " ").trim();

export function near(node, run, margin = "500px") {
  if (!("IntersectionObserver" in window)) return void run();
  const watch = new IntersectionObserver((seen) => {
    if (!seen.some((one) => one.isIntersecting)) return;
    watch.disconnect();
    run();
  }, { rootMargin: margin });
  watch.observe(node);
}

// Redraw when the width changes, never when only the height does.
export function onWidth(node, draw) {
  let last = 0;
  new ResizeObserver(([entry]) => {
    const width = Math.round(entry.contentRect.width);
    if (width > 80 && width !== last) { last = width; draw(width); }
  }).observe(node);
}

// Take the reader to a part of the page and show which one it is.
export function goTo(node) {
  if (!node) return;
  node.scrollIntoView({ behavior: calm() ? "auto" : "smooth", block: "center" });
  node.classList.remove("x-found");
  void node.getBoundingClientRect();
  node.classList.add("x-found");
  if (!node.hasAttribute("tabindex")) node.setAttribute("tabindex", "-1");
  node.focus({ preventScroll: true });
}

export function choices(label, options, chosen, pick) {
  const group = el("div", { class: "x-choices", role: "group", "aria-label": label });
  const buttons = options.map(([key, name]) => el("button", {
    type: "button", "aria-pressed": String(key === chosen), text: name,
    onclick: () => { buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(options[i][0] === key))); pick(key); },
  }));
  group.append(...buttons);
  return group;
}
