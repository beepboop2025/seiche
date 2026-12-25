// Every hand-maintained static page carries the same search-facing identity: the Seiche icon trio,
// a canonical URL, Open Graph and Twitter cards, structured data, and the operator line with the
// CIN, a contact address and the privacy and terms links inside a footer.
//
// Left out on purpose: 404.html; articles/ and dispatches/ (written at publish time by
// backend/seiche/dispatch_pages.py); weekly/ (written at publish time by backend/seiche/weekly_note.py,
// from dispatch_pages.main); methodology.html, skeptic.html, ampleness.html and referee.html
// (written at publish time by backend/seiche/methodology.py, skeptic.py, ampleness.py and referee.py,
// before the publish job runs these tests, so a committed checkout never holds them); and the three
// Google-Extended pages held to reviewed bytes by docs/google-extended-reviewed-pages.json, which
// change only through the owner's dated re-review.
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import test from "node:test";

const FRONTEND = new URL("..", import.meta.url).pathname;
const PUBLIC = join(FRONTEND, "public");
const REVIEWED = JSON.parse(readFileSync(join(FRONTEND, "..", "docs", "google-extended-reviewed-pages.json"), "utf8"))
  .pages.map((page) => page.source_file.replace(/^frontend\/public\//, ""));
const PUBLISH_TIME = new Set(["methodology.html", "skeptic.html", "ampleness.html", "referee.html"]);
const SKIP = (name) => name === "404.html" || /^(research-ui|articles|dispatches|weekly)\//.test(name)
  || PUBLISH_TIME.has(name) || REVIEWED.includes(name);

const ICONS = '<!-- SITE-ICONS:START --><link rel="icon" type="image/svg+xml" href="/favicon.svg">'
  + '<link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="manifest" href="/manifest.webmanifest">'
  + "<!-- SITE-ICONS:END -->";
const COMPANY = /<!-- COMPANY-LINE:START --><p class="company-line">([\s\S]*?)<\/p><!-- COMPANY-LINE:END -->/g;
const ICON_LINK = /<link\b[^>]*\brel=["'](?:shortcut icon|icon|apple-touch-icon|manifest)["'][^>]*>/gi;
const escapeRegExp = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const meta = (head, attr, key) => new RegExp(`<meta\\b(?=[^>]*\\b${escapeRegExp(attr)}=["']${escapeRegExp(key)}["'])[^>]*\\bcontent=["']([^"']+)["']`, "i").exec(head)?.[1];

const walk = (dir) => readdirSync(dir).flatMap((name) => {
  const path = join(dir, name);
  return statSync(path).isDirectory() ? walk(path) : [path];
});
const pages = walk(PUBLIC)
  .filter((path) => path.endsWith(".html"))
  .map((path) => [relative(PUBLIC, path), readFileSync(path, "utf8")])
  .filter(([name]) => !SKIP(name));

test("the static page set is the one this guard was written for", () => {
  assert.ok(pages.length >= 20, `only ${pages.length} static pages found`);
  assert.equal(REVIEWED.length, 3);
});

for (const [name, source] of pages) {
  test(`${name} carries the icon trio, canonical, social cards and structured data`, () => {
    const head = source.slice(0, source.indexOf("</head>"));
    assert.equal(head.split(ICONS).length - 1, 1, "one icon block");
    assert.deepEqual(head.replace(ICONS, "").match(ICON_LINK) ?? [], [], "no other icon link");
    assert.match(head, /<link\b[^>]*rel=["']canonical["'][^>]*href=["']https:\/\/seiche\.info\//);
    for (const key of ["og:title", "og:description", "og:image", "og:url"]) assert.ok(meta(head, "property", key), key);
    assert.ok(meta(head, "name", "twitter:card"), "twitter:card");
    const blocks = [...source.matchAll(/<script type="application\/ld\+json"[^>]*>([\s\S]*?)<\/script>/g)];
    assert.ok(blocks.length >= 1, "structured data");
    for (const block of blocks) {
      const text = JSON.stringify(JSON.parse(block[1]));
      assert.doesNotMatch(text, /"logo":"https:\/\/seiche\.info\/og2?\.png"/, "logo is the square mark, not a social card");
    }
  });

  test(`${name} names the operator once, inside a footer`, () => {
    const lines = [...source.matchAll(COMPANY)];
    assert.equal(lines.length, 1);
    const at = lines[0].index;
    assert.ok(source.lastIndexOf("<footer", at) > source.lastIndexOf("</footer>", at), "inside an open footer");
    const line = lines[0][1];
    for (const fact of ["LIQUILENS PRIVATE LIMITED", "CIN U62011RJ2026PTC116792", "mailto:mrinal@liquilens.in", 'href="/privacy"', 'href="/terms"']) {
      assert.ok(line.includes(fact), fact);
    }
    // Seiche is free forever: the company line never carries price or access-tier words.
    assert.doesNotMatch(line, /\b(price|pricing|paid|subscribe|subscription|premium|plan)\b/i);
    assert.doesNotMatch(line, /[\u2013\u2014]/);
  });
}

test("every static page has its own title and description, short enough to be shown", () => {
  const titles = new Map(), summaries = new Map();
  for (const [name, source] of pages) {
    const head = source.slice(0, source.indexOf("</head>"));
    const title = /<title>([^<]+)<\/title>/.exec(head)?.[1] ?? "";
    const summary = /<meta\s+name="description"\s+content="([^"]*)"/.exec(head)?.[1] ?? ""; // an apostrophe is text here
    assert.ok(/Seiche/.test(title) && title.length <= 70, `${name}: title of ${title.length} characters`);
    assert.ok(summary.length >= 80 && summary.length <= 180, `${name}: description of ${summary.length} characters`);
    assert.ok(!titles.has(title), `${name} and ${titles.get(title)} share a title`);
    assert.ok(!summaries.has(summary), `${name} and ${summaries.get(summary)} share a description`);
    titles.set(title, name); summaries.set(summary, name);
  }
});

test("the operator is one entity wherever a page names it", () => {
  let named = 0;
  const visit = (value, name) => {
    if (Array.isArray(value)) return value.forEach((item) => visit(item, name));
    if (!value || typeof value !== "object") return;
    if (value.legalName === "LIQUILENS PRIVATE LIMITED" || value.name === "LIQUILENS PRIVATE LIMITED") {
      named += 1;
      assert.equal(value["@id"], "https://liquilens.in/#org", name);
    }
    Object.values(value).forEach((item) => visit(item, name));
  };
  for (const [name, source] of [...pages, ["index.html", readFileSync(join(FRONTEND, "index.html"), "utf8")]]) {
    for (const block of source.matchAll(/<script type="application\/ld\+json"[^>]*>([\s\S]*?)<\/script>/g)) visit(JSON.parse(block[1]), name);
  }
  assert.ok(named >= 12, `only ${named} pages name the operator`);
});

test("the home shell names a square logo for the Seiche organization", () => {
  const shell = readFileSync(join(FRONTEND, "index.html"), "utf8");
  const graph = [...shell.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)]
    .flatMap((match) => JSON.parse(match[1])["@graph"] ?? []);
  const seiche = graph.find((node) => node["@id"] === "https://seiche.info/#organization");
  assert.deepEqual(seiche.logo, { "@type": "ImageObject", url: "https://seiche.info/icons/pwa-512.png", width: 512, height: 512 });
});

// The retired share cards carried a frozen "REGIME: STRAIN" reading, "honest backtests" and
// "forecasts sealed" while those readings are withheld, and named another company. They never return.
test("the share cards are the neutral card, never the retired ones", async () => {
  const { createHash } = await import("node:crypto");
  const digest = (name) => createHash("sha256").update(readFileSync(join(PUBLIC, name))).digest("hex");
  const retired = new Set([
    "8f219f58135024ff8653e0d3039d46da7dc1663092826884ab3a4e5cdf3089b5",
    "7a3e496eb0139ae3432956d141c50087899c7b56ef14741cdd7bcd794479bd13",
  ]);
  assert.equal(digest("og.png"), digest("og2.png"));
  assert.ok(!retired.has(digest("og.png")));
});
