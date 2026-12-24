// Seiche's public rates API, asked only when a reader comes to a drawing that needs it. One request for each address and
// page, however many parts ask. Every answer names its publishers, and their words are printed under the drawing.
import { el } from "./dom.js";

const API = "https://api.seiche.info/api/v2/";
const asked = new Map();
export function ask(path) {
  if (!asked.has(path)) {
    asked.set(path, fetch(API + path, { credentials: "omit", signal: AbortSignal.timeout(45000) }).then((answer) => {
      if (!answer.ok) throw Object.assign(new Error(`${path} ${answer.status}`), { status: answer.status });
      return answer.json();
    }).catch((error) => { asked.delete(path); throw error; }));
  }
  return asked.get(path);
}

// While the API is silent a drawing is only its title, its choices and the reason, so nothing stands there empty.
export const silent = (holder, on) => holder.classList.toggle("is-silent", on);
export const why = (error) => (error?.status === 429 ? "The API has answered as often as it does for one reader in a minute. Try again shortly." : "The API did not answer. Nothing is drawn in its place.");
export const again = (act) => el("button", { type: "button", class: "x-link", text: "Ask again", onclick: act });

export const percent = (value, digits = 2) => `${value.toFixed(digits)}%`;
// A central bank rate is printed as it was set, with a third digit only where it has one.
export const asSet = (value) => percent(value, Math.abs(value * 100 - Math.round(value * 100)) > 1e-6 ? 3 : 2);
const tenths = (value) => +Math.abs(value).toFixed(1);
export const points = (value) => `${tenths(value)} basis point${tenths(value) === 1 ? "" : "s"}`;
export const signedPoints = (value) => `${value > 0 && tenths(value) ? "+" : value < 0 && tenths(value) ? "\u2212" : ""}${tenths(value)} bp`;

// The publishers' own lines, each once.
export function credits(...answers) {
  const seen = new Map();
  for (const answer of answers) for (const one of answer?.provenance || []) if (one.attribution && !seen.has(one.attribution)) seen.set(one.attribution, { text: one.attribution, href: /^https:\/\//.test(one.terms_url || "") ? one.terms_url : null });
  return [...seen.values()];
}
