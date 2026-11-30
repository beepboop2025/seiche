// Cookieless page counts: public/seiche-web.js runs PostHog's published snippet in cookieless
// "always" mode against this site's own /e/ path. The loader runs here in a node vm with inert
// browser seams, so no request leaves the machine. The publish-time generators are held to the
// same tag by backend/tests/test_page_count_loader.py.
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync, existsSync } from "node:fs";
import { join, relative } from "node:path";
import test from "node:test";
import vm from "node:vm";

const FRONTEND = new URL("..", import.meta.url).pathname;
const PUBLIC = join(FRONTEND, "public");
const LOADER = readFileSync(join(PUBLIC, "seiche-web.js"), "utf8");
const TAG = '<script src="/seiche-web.js" defer></script>';
const REVIEWED = JSON.parse(readFileSync(join(FRONTEND, "..", "docs", "google-extended-reviewed-pages.json"), "utf8"))
  .pages.map((page) => page.source_file.replace(/^frontend\/public\//, ""));
// Pages that do not load the script, and why:
// - research-ui/header.html is a header fragment, not a page;
// - money-markets/index.html is the no-JS canonical answer and keeps exactly one ld+json script;
// - the three Google-Extended pages are held to reviewed bytes and change only through the
//   owner's dated re-review (docs/google-extended-reviewed-pages.json).
const UNTAGGED = new Set(["research-ui/header.html", "money-markets/index.html", ...REVIEWED]);

const walk = (dir) => readdirSync(dir).flatMap((name) => {
  const path = join(dir, name);
  return statSync(path).isDirectory() ? walk(path) : [path];
});
const pages = walk(PUBLIC).filter((path) => path.endsWith(".html")).map((path) => relative(PUBLIC, path));

function directives(policy) {
  return Object.fromEntries(policy.split(";").map((part) => part.trim().split(/\s+/)).filter((part) => part[0])
    .map(([name, ...sources]) => [name, sources]));
}
function allowsSelf(policy, directive) {
  const parsed = directives(policy);
  return (parsed[directive] ?? parsed["default-src"] ?? []).includes("'self'");
}

test("the loader is cookieless, profile free, unrecorded and same-origin", () => {
  for (const setting of [
    'var API_HOST = "/e";',
    "api_host: API_HOST,",
    'ui_host: "https://us.posthog.com"',
    'defaults: "2026-08-30"',
    'cookieless_mode: "always"',
    'persistence: "memory"',
    'person_profiles: "never"',
    "disable_session_recording: true",
    "autocapture: true",
    "capture_pageview: true",
    "capture_pageleave: true",
    "capture_exceptions: true",
    "respect_dnt: true",
    "mask_personal_data_properties: true",
    "before_send: beforeSend",
    'instance.register({product: "seiche", surface: "web"})',
  ]) {
    assert.ok(LOADER.includes(setting), setting);
  }
  assert.match(LOADER, /var TOKEN = "phc_[A-Za-z0-9]+";/);
  assert.doesNotMatch(LOADER, /\.\s*(?:identify|alias)\s*\(/, "no identify() or alias() call");
  for (const storage of ["document.cookie", "localStorage", "sessionStorage", "indexedDB"]) {
    assert.ok(!LOADER.includes(storage), storage);
  }
  // Events and the library travel through /e/ on seiche.info; PostHog's app is named only as ui_host.
  assert.deepEqual(LOADER.match(/https?:\/\/[^\s"')]+/g), ["https://us.posthog.com"]);
  assert.doesNotMatch(LOADER, /[\u2013\u2014]/, "no en or em dash");
  // The served file name stays neutral.
  assert.doesNotMatch("seiche-web.js", /analytics|posthog|track|ph/i);
});

test("every Seiche page loads the loader once, in its head, except the pages named above", () => {
  assert.ok(pages.length >= 25, "pages found");
  for (const name of pages) {
    const html = readFileSync(join(PUBLIC, name), "utf8");
    if (UNTAGGED.has(name)) {
      assert.ok(!html.includes(TAG), `${name} is left untouched on purpose`);
      continue;
    }
    assert.equal(html.split(TAG).length - 1, 1, `${name} loads the loader once`);
    assert.ok(html.indexOf(TAG) < html.indexOf("</head>"), `${name} loads it in the head`);
  }
  const shell = readFileSync(join(FRONTEND, "index.html"), "utf8");
  assert.equal(shell.split(TAG).length - 1, 1, "the desk shell loads the loader once");
  assert.ok(shell.indexOf(TAG) < shell.indexOf("</head>"), "the desk shell loads it in the head");
});

test("every policy a tagged page answers to allows a same-origin script and same-origin connections", () => {
  const headers = readFileSync(join(PUBLIC, "_headers"), "utf8");
  const site = headers.split(/\n(?=\S)/).find((block) => block.startsWith("/*\n"));
  const policy = /Content-Security-Policy: (.+)/.exec(site)[1];
  assert.ok(allowsSelf(policy, "script-src") && allowsSelf(policy, "connect-src"), "site policy");
  for (const name of pages.filter((page) => !UNTAGGED.has(page))) {
    const meta = /http-equiv="Content-Security-Policy" content="([^"]+)"/.exec(readFileSync(join(PUBLIC, name), "utf8"));
    if (!meta) continue;
    assert.ok(allowsSelf(meta[1], "script-src"), `${name} script-src`);
    assert.ok(allowsSelf(meta[1], "connect-src"), `${name} connect-src`);
  }
  // /e/ belongs to the relay, never to a site file.
  assert.ok(!existsSync(join(PUBLIC, "e")), "no site file under /e/");
});

function run(c) {
  const inserted = [];
  const first = { parentNode: { insertBefore(element) { inserted.push(element.src); } } };
  const document = { createElement: () => ({}), getElementsByTagName: () => [first] };
  const location = { hostname: c.hostname ?? "seiche.info", search: c.search ?? "", hash: c.hash ?? "",
                     pathname: c.pathname ?? "/" };
  const window = { location, navigator: c.navigator ?? {}, ...(c.window ?? {}) };
  vm.runInNewContext(LOADER, { window, document, URLSearchParams });
  const row = { started: Boolean(window.posthog && window.posthog._i), scripts: inserted };
  if (!row.started) return row;
  const [token, config, instance] = window.posthog._i[0];
  let registered = null;
  config.loaded({ register(properties) { registered = properties; } });
  // Values made inside the vm carry its realm's prototypes; JSON brings them to this one.
  const plain = (value) => (value === null || value === undefined ? null : JSON.parse(JSON.stringify(value)));
  Object.assign(row, { token, config, instance: instance ?? null, registered: plain(registered) });
  row.send = (event) => {
    if (c.hashAtSend !== undefined) location.hash = c.hashAtSend;
    return plain(config.before_send(plain(event)));
  };
  return row;
}

const PAGEVIEW = {
  event: "$pageview",
  properties: {
    $current_url: "https://seiche.info/money-markets/?utm_source=telegram&email=a%40b.example&utm_medium=post#sofr",
    $referrer: "https://www.google.com/search?q=private+question",
    $pathname: "/money-markets/",
    $heatmap_data: { "https://seiche.info/?q=1#today": [{ x: 1, y: 2 }] },
    $elements_chain: 'a:href="/questions/?ref=1#top"nth-child="1";'
      + 'a:attr__href="mailto:desk@seiche.info?subject=Hi&body=private"text="Email"',
    title: "Funding?",
  },
  $set_once: {
    $initial_current_url: "https://seiche.info/?gclid=abc&utm_campaign=launch",
    $initial_referrer: "https://news.example/item?id=7",
  },
};
const CLICK = { event: "$autocapture", properties: { $el_text: "Money markets", $elements_chain: 'a:href="/money-markets/"' } };

test("the loader starts only on seiche.info for a reader who has not opted out", () => {
  const stopped = {
    "other host": { hostname: "localhost" },
    "preview alias": { hostname: "seiche.pages.dev" },
    "www alias": { hostname: "www.seiche.info" },
    "automated browser": { navigator: { webdriver: true } },
    verification: { search: "?verification=1" },
    "privacy opt-out": { search: "?privacy_opt_out=0&privacy_opt_out=1" },
    "global privacy control": { navigator: { globalPrivacyControl: true } },
    "do not track": { navigator: { doNotTrack: "1" } },
    "window do not track": { window: { doNotTrack: "1" } },
    "toolbar link": { hash: "#__posthog=%7B%7D" },
    "already loaded": { window: { posthog: { __SV: 1 } } },
  };
  for (const [name, c] of Object.entries(stopped)) {
    const row = run(c);
    assert.equal(row.started, false, name);
    assert.deepEqual(row.scripts, [], `${name} loads nothing`);
  }
  assert.equal(run({ search: "?verification=0" }).started, true, "only verification=1 stops it");

  const reader = run({});
  assert.deepEqual(reader.scripts, ["/e/static/array.js"], "the library comes through the relay");
  assert.ok(reader.token.startsWith("phc_"));
  assert.equal(reader.instance, "posthog", "the default instance; no second named one");
  assert.deepEqual(reader.registered, { product: "seiche", surface: "web" });
  const { config } = reader;
  assert.equal(config.api_host, "/e");
  assert.equal(config.ui_host, "https://us.posthog.com");
  assert.equal(config.cookieless_mode, "always");
  assert.equal(config.persistence, "memory");
  assert.equal(config.person_profiles, "never");
  assert.equal(config.disable_session_recording, true);
  assert.equal(config.respect_dnt, true);
});

test("before an event leaves, every URL loses its query and fragment except utm_*", () => {
  const reader = run({});
  const sent = reader.send(PAGEVIEW);
  const properties = sent.properties;
  assert.equal(properties.$current_url, "https://seiche.info/money-markets/?utm_source=telegram&utm_medium=post");
  assert.equal(properties.$referrer, "https://www.google.com/");
  assert.equal(properties.$pathname, "/money-markets/");
  assert.equal(properties.title, "Funding?");
  assert.deepEqual(properties.$heatmap_data, { "https://seiche.info/": [{ x: 1, y: 2 }] });
  assert.equal(properties.$elements_chain,
    'a:href="/questions/"nth-child="1";a:attr__href="mailto:desk@seiche.info"text="Email"');
  assert.deepEqual(sent.$set_once, {
    $initial_current_url: "https://seiche.info/?utm_campaign=launch",
    $initial_referrer: "https://news.example/",
  });
  assert.equal(reader.send(CLICK).properties.$el_text, "Money markets");
  assert.equal(reader.send(null), null);
  const cyclic = { event: "$pageview", properties: { $current_url: "https://seiche.info/?q=1" } };
  cyclic.properties.self = cyclic.properties;
  assert.equal(reader.config.before_send(cyclic), null, "an event that cannot be cleaned is not sent");
});

test("clicks on the account view, where the access token is shown, are not sent", () => {
  for (const hash of ["#account", "#ACCOUNT", "#account/keys"]) {
    const reader = run({ hash: "", hashAtSend: hash });
    assert.equal(reader.send(CLICK), null, `${hash} click`);
    assert.equal(reader.send({ ...CLICK, event: "$rageclick" }), null, `${hash} rage click`);
    assert.ok(reader.send(PAGEVIEW), `${hash} page view still counts`);
  }
  for (const hash of ["#today", "#accounts-guide", ""]) {
    assert.ok(run({ hashAtSend: hash }).send(CLICK), `${hash || "no fragment"} click is sent`);
  }
});
