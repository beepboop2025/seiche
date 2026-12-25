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

// The thing a drawing is read for: its name on a line of its own, cut where it is too long, and a link where it has a page.
// So every answer takes about the same room, whatever a name is like.
export const who = (name, path = null) => el("b", { class: "x-who" }, path ? el("a", { href: path, text: name }) : name);

// What a drawing says changes under the reader's hand and nothing below it may move, so its place keeps the height of its
// tallest version. A version is a text or the parts of a sentence; the longest ones are laid out once, hidden, and measured.
export function still(node, versions) {
  const size = (parts) => parts.reduce((sum, part) => sum + (part.className === "x-who" ? 0 : (part.textContent ?? String(part)).length), 0);
  const longest = versions.map((one) => [one].flat().filter(Boolean)).map((parts) => [size(parts), parts]).sort((a, b) => b[0] - a[0]).slice(0, 24);
  const hold = () => {
    const wide = node.getBoundingClientRect().width;
    if (!wide) return;
    const rack = el("div", { style: { position: "absolute", visibility: "hidden", width: `${wide}px` } }, longest.map(([, parts]) => {
      const copy = node.cloneNode();
      copy.style.minHeight = "";
      copy.append(...parts.map((part) => part.cloneNode?.(true) ?? String(part)));
      return copy;
    }));
    node.after(rack);
    const tall = Math.max(...[...rack.children].map((copy) => copy.getBoundingClientRect().height));
    rack.remove();
    node.style.minHeight = `${Math.ceil(tall)}px`;
  };
  hold();
  onWidth(node, () => requestAnimationFrame(hold));
  document.fonts?.ready.then(hold);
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

// Go to a part of a page that still grows while its drawings load: the part is held in place until the reader moves.
let release = () => {};
export function land(node) {
  release();
  if (!node) return;
  const go = () => node.scrollIntoView({ block: "start", behavior: "instant" }), watch = new ResizeObserver(go), moves = ["wheel", "touchstart", "pointerdown", "keydown"];
  const quit = () => { watch.disconnect(); moves.forEach((kind) => removeEventListener(kind, quit)); };
  go();
  moves.forEach((kind) => addEventListener(kind, quit, { passive: true }));
  watch.observe(document.body);
  setTimeout(quit, 6000);
  release = quit;
}

// Words that follow a hand are read aloud while the hand is on the keys, not for every movement of a mouse.
export function aloud(face, words) {
  for (const kind of ["pointerover", "pointermove"]) face.addEventListener(kind, () => words.setAttribute("aria-live", "off"), { capture: true });
  face.addEventListener("keydown", () => words.setAttribute("aria-live", "polite"), { capture: true });
}
// A drawing that is walked with the arrow keys says so to a screen reader, which then leaves those keys to it.
export function spoken(face, words) {
  face.setAttribute("role", "application");
  face.setAttribute("aria-roledescription", "drawing");
  aloud(face, words);
}
// A drawing made of rows: the arrow keys go one row further, Home and End to the first and the last, Enter opens the row that is read.
export function stepping(face, { many, at, pick, open = () => {}, leave = () => {} }) {
  face.addEventListener("keydown", (event) => {
    const from = at(), last = many() - 1, by = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[event.key];
    const to = by ? (from < 0 ? (by > 0 ? 0 : last) : Math.max(0, Math.min(last, from + by))) : { Home: 0, End: last }[event.key];
    if (to !== undefined) { event.preventDefault(); pick(to); } else if (event.key === "Enter" && from >= 0) open(from); else if (event.key === "Escape") leave();
  });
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
