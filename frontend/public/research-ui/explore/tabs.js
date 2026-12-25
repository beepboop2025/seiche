// Shared with liquilens.in: change it there, then run scripts/sync_explore.py.
// The bar that follows the reader down a long page: whose page it is, its parts, and the search box.
import { el, goTo, land } from "./dom.js";
import { openFind } from "./find.js";

// A heading's words, with a line break read as a space.
const words = (node) => { const copy = node.cloneNode(true); copy.querySelectorAll("br").forEach((one) => one.replaceWith(" ")); return copy.textContent.replace(/\s+/g, " ").trim(); };

// A page that is one long instrument names its parts itself (data-x-part), in a word or two.
export function drawTabs(main) {
  const title = main.querySelector("h1"), named = [...main.querySelectorAll("[data-x-part]")], heads = named.length ? named : [...main.querySelectorAll(":is(section, article, .body) h2, :is(main, body) > h2")].filter((head) => !head.closest("dialog, footer, .x-rail, .x-links") && head.getClientRects().length && head.textContent.trim());
  if (!title || heads.length < 4) return null;
  const visit = (head) => {
    if (!named.length) return goTo(head);
    if (head.localName === "summary") head.parentElement.open = true;
    land(head);
    if (!head.hasAttribute("tabindex") && head.localName !== "summary") head.setAttribute("tabindex", "-1");
    head.focus({ preventScroll: true });
  };
  const links = heads.map((head) => el("button", { type: "button", text: head.dataset.xPart || words(head), onclick: () => visit(head) }));
  const strip = el("div", { class: "x-parts" }, links);
  const bar = el("nav", { class: "x-tabs", "aria-label": "Parts of this page" }, el("button", { type: "button", class: "x-who", text: title.dataset.xName || words(title), title: "Back to the top", onclick: () => { goTo(title); } }), strip,
    el("button", { type: "button", class: "x-open", onclick: openFind }, "Find", el("kbd", { text: "/", "aria-hidden": "true" })));
  document.body.append(bar);
  let shown = -1, waiting = 0;
  const look = () => {
    waiting = 0;
    bar.classList.toggle("is-up", title.getBoundingClientRect().bottom < 0);
    let now = -1;
    heads.forEach((head, i) => { if (head.isConnected && head.getBoundingClientRect().top < innerHeight * .4) now = i; });
    if (now === shown) return;
    links[shown]?.removeAttribute("aria-current");
    shown = now;
    links[now]?.setAttribute("aria-current", "true");
    if (links[now]) strip.scrollTo({ left: links[now].offsetLeft - strip.clientWidth / 3, behavior: "auto" });
  };
  addEventListener("scroll", () => { waiting ||= requestAnimationFrame(look); }, { passive: true });
  look();
  return bar;
}
