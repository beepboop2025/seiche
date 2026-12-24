// Articles and letters on the days they came out, a row for each month and a square for each piece. The squares are the
// page's own cards: choosing a kind or typing a word filters the list below as well. The old labels of the dated letters
// are part of a score that is no longer published, so no square and no word here repeats them.
import { board } from "./board.js";
import { count, el, longDate, plain, svg } from "./dom.js";

const SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function drawDays(holder, main) {
  const letters = /^\/dispatches\//.test(location.pathname);
  const things = [...main.querySelectorAll(".cards > a.card")].map((node) => ({ node, date: /\d{4}-\d\d-\d\d/.exec(node.querySelector(".date")?.textContent || "")?.[0], name: plain(node.querySelector(".card-title")?.textContent || ""), href: node.getAttribute("href"),
    kind: letters ? (/-week-ahead$/.test(node.getAttribute("href")) ? "Monday letter" : "dated letter") : /replay|historical/i.test(node.querySelector(".date")?.textContent || "") ? "look back" : "current" })).filter((one) => one.date && one.name).sort((a, b) => a.date.localeCompare(b.date));
  if (things.length < 8) return false;
  const months = [...new Set(things.map((one) => one.date.slice(0, 7)))], kinds = [...new Set(things.map((one) => one.kind))].sort((a, b) => things.filter((one) => one.kind === b).length - things.filter((one) => one.kind === a).length), LOOK = [null, "is-other", "is-hollow"];
  board(holder, { things, kinds, title: letters ? `${count(things.length)} letters, day by day` : `${count(things.length)} articles, day by day`, find: letters ? "Find a letter by a word in its title" : "Find an article by a word in its title",
    idle: `One square is one ${letters ? "letter" : "article"} on the day it came out${kinds.length > 1 ? `: blue is a ${kinds[0]}${letters ? "" : " article"}, grey a ${kinds[1]}` : ""}. Point at one to read its title.`,
    say: (one) => [el("b", { text: `${longDate(one.date)}.` }), ` ${one.name}`],
    foot: "The list below holds the same pieces, newest first, and follows what you choose here.",
    filtered: (fits) => things.forEach((one) => { one.node.hidden = !fits(one); }),
    lay(width, square) {
      const left = width < 760 ? 74 : 150, each = (width - left) / 31, size = Math.max(5, Math.min(30, each - (width < 760 ? 2 : 4))), tall = size + (width < 760 ? 12 : 10), above = Math.max(0, 7 - size / 2), nodes = [], days = new Map();
      months.forEach((month, row) => {
        const [y, m] = month.split("-").map(Number), long = new Date(Date.UTC(y, m, 0)).getUTCDate(), top = above + row * tall;
        nodes.push(svg("text", { class: "x-name", x: 0, y: top + size / 2 + 4.5 }, width < 760 ? `${SHORT[m - 1]} ${y}` : longDate(`${month}-01`).slice(2)));
        for (let n = 0; n < long; n += 1) nodes.push(svg("rect", { class: "x-empty", x: (left + n * each).toFixed(1), y: top, width: size.toFixed(1), height: size.toFixed(1), rx: 2 }));
      });
      for (const one of things) {                       // two pieces of one day share its square, side by side
        const n = days.get(one.date) || 0, all = things.filter((other) => other.date === one.date).length;
        days.set(one.date, n + 1);
        square(one, { class: LOOK[Math.min(2, kinds.indexOf(one.kind))], x: (left + (Number(one.date.slice(8)) - 1) * each + n * size / all).toFixed(1), y: above + months.indexOf(one.date.slice(0, 7)) * tall, width: (size / all - (all > 1 ? 1 : 0)).toFixed(1), height: size.toFixed(1), rx: 2 });
      }
      for (const n of [1, 5, 10, 15, 20, 25, 30]) nodes.push(svg("text", { x: (left + (n - 1) * each + size / 2).toFixed(1), y: above + months.length * tall + 14, "text-anchor": "middle" }, String(n)));
      return { nodes, tall: above + months.length * tall + 20 };
    } });
  return true;
}
