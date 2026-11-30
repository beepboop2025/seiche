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
    "autocapture: {capture_copied_text: false}",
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
  const listeners = [];
  const first = { parentNode: { insertBefore(element) { inserted.push(element.src); } } };
  const document = { createElement: () => ({}), getElementsByTagName: () => [first] };
  const location = { hostname: c.hostname ?? "seiche.info", search: c.search ?? "", hash: c.hash ?? "",
                     pathname: c.pathname ?? "/" };
  const window = { location, navigator: c.navigator ?? {}, ...(c.window ?? {}),
                   addEventListener(type, listener) { if (type === "hashchange") listeners.push(listener); } };
  vm.runInNewContext(LOADER, { window, document, URLSearchParams });
  const row = { started: Boolean(window.posthog && window.posthog._i), scripts: inserted };
  if (!row.started) return row;
  const [token, config, instance] = window.posthog._i[0];
  let registered = null;
  config.loaded({ register(properties) { registered = properties; } });
  // Values made inside the vm carry its realm's prototypes; JSON brings them to this one.
  const plain = (value) => (value === null || value === undefined ? null : JSON.parse(JSON.stringify(value)));
  Object.assign(row, { token, config: plain({ ...config, before_send: undefined, loaded: undefined }),
                       instance: instance ?? null, registered: plain(registered) });
  // A fragment change the desk sees: the hash moves, then hashchange fires.
  row.navigate = (hash) => { location.hash = hash; listeners.forEach((listener) => listener()); return row; };
  // A fragment change that hashchange has not reported yet.
  row.jump = (hash) => { location.hash = hash; return row; };
  row.send = (event) => {
    if (c.hashAtSend !== undefined) row.navigate(c.hashAtSend);
    return plain(config.before_send(plain(event)));
  };
  row.sendRaw = (event) => config.before_send(event);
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
  assert.equal(reader.sendRaw(cyclic), null, "an event that cannot be cleaned is not sent");
});

const EXCEPTION = {
  event: "$exception",
  properties: {
    token: "phc_" + "ProjectTokenIsPublicByDesign0000",
    $session_id: "0193a8f2-0000-7000-8000-00000000c0de",
    $exception_list: [{
      type: "TypeError",
      value: "fetch https://api.seiche.info/api/me?token=abc#x failed with Bearer abc.def.ghi1234 for "
        + "desk_pro|pro|1767225600|" + "ab12".repeat(16) + " and eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.sig "
        + "key phc_" + "LeakedKeyShape000000000000000 hex " + "f".repeat(40) + " run " + "Ab1".repeat(12),
      stacktrace: { frames: [{ filename: "https://seiche.info/assets/index-BdF3k2Lm.js?v=2", function: "load" }] },
    }],
    $exception_message: "Bearer abc.def.ghi1234",
    $pathname: "/articles/2026-08-15-reserve-drain-puts-the-calendar-in-charge-of-dollar-funding-risk/",
    $current_url: "https://seiche.info/money-markets/?utm_source=telegram&key=ab12ab12",
  },
};
const OTHER_EVENTS = [
  PAGEVIEW, CLICK, EXCEPTION,
  { event: "$pageleave", properties: { $current_url: "https://seiche.info/" } },
  { event: "$web_vitals", properties: { $web_vitals_LCP_value: 1200 } },
  { event: "$dead_click", properties: { $el_text: "token" } },
];

test("the account view sends nothing at all, whatever form its fragment takes", () => {
  const forms = ["#account", "#ACCOUNT", "#Account", "#account/keys", "#aCcOuNt/", "#%61ccount", "#%41CCOUNT%2Fkeys",
                 "#account%2F", "#%61%63%63%6f%75%6e%74"];
  for (const pathname of ["/", "/index.html", "/money-markets/"]) {
    for (const hash of forms) {
      const loaded = run({ pathname, hash });
      const moved = run({ pathname }).navigate(hash);
      for (const [how, reader] of [["loaded on", loaded], ["moved to", moved]]) {
        for (const event of OTHER_EVENTS) {
          assert.equal(reader.send(event), null, `${how} ${pathname}${hash}: ${event.event}`);
        }
      }
    }
  }
});

test("the account view stays quiet until the desk shows another view, as the desk itself decides", () => {
  const reader = run({ hash: "#account" });
  assert.equal(reader.send(CLICK), null);
  // The desk keeps the view it shows when the fragment names no view or cannot be decoded.
  for (const hash of ["#no-such-view", "#%ZZ", "#account-settings"]) {
    assert.equal(reader.navigate(hash).send(PAGEVIEW), null, `${hash} keeps the account view`);
  }
  assert.ok(reader.navigate("#today").send(CLICK), "a named view is counted again");
  assert.equal(reader.navigate("#Account").send(EXCEPTION), null);
  assert.ok(reader.navigate("").send(PAGEVIEW), "an empty fragment shows the default view");
  // A move to the account view is honored at send time even before hashchange reports it.
  assert.equal(run({ hash: "#today" }).jump("#%41ccount").send(CLICK), null);
  // Fragments the desk reads as no view, on a fresh load, show the default view.
  for (const hash of ["#no-such-view", "#%E0%A4%A", "#accounts"]) {
    assert.ok(run({ hash }).send(CLICK), `${hash} is not the account view`);
  }
});

test("the desk views the loader knows are the desk's own", () => {
  const routes = readFileSync(join(FRONTEND, "src", "productRoutes.ts"), "utf8");
  const app = readFileSync(join(FRONTEND, "src", "App.tsx"), "utf8");
  const desk = [.../TERMINAL_TABS = \[([\s\S]*?)\] as const/.exec(routes)[1].matchAll(/"([^"]+)"/g)].map((m) => m[1]);
  const known = [.../var DESK_VIEWS = \[([\s\S]*?)\];/.exec(LOADER)[1].matchAll(/"([^"]+)"/g)].map((m) => m[1]);
  assert.deepEqual(known, desk);
  assert.ok(desk.includes("ACCOUNT"));
  assert.equal(/var DEFAULT_VIEW = "([^"]+)";/.exec(LOADER)[1], /const DEFAULT_TAB: Tab = "([^"]+)";/.exec(app)[1]);
  assert.ok(routes.includes('decodeURIComponent(hash.replace(/^#/, "")).split("/")[0].toUpperCase()'),
    "the desk still reads its fragment the way the loader does");
});

test("copied text is never captured or sent, on any view", () => {
  assert.deepEqual(run({}).config.autocapture, { capture_copied_text: false });
  const copy = { event: "$copy_autocapture", properties: { $selected_content: "desk_pro|pro|1767225600|abc", $copy_type: "copy" } };
  for (const c of [{}, { hash: "#today" }, { pathname: "/developers" }, { pathname: "/money-markets/", hash: "#x" }]) {
    assert.equal(run(c).send(copy), null, JSON.stringify(c));
  }
  const click = { event: "$autocapture", properties: { $selected_content: "copied words", $el_text: "Copy" } };
  const sent = run({ hash: "#today" }).send(click);
  assert.ok(sent && !("$selected_content" in sent.properties), "selected text is removed from any event");
  assert.equal(sent.properties.$el_text, "Copy");
});

test("on every other view, anything shaped like a key or token is removed before an error report leaves", () => {
  const sent = run({ hash: "#today" }).send(EXCEPTION);
  const properties = sent.properties;
  const [exception] = properties.$exception_list;
  assert.equal(exception.value,
    "fetch https://api.seiche.info/api/me failed with [redacted] for [redacted] and [redacted] "
    + "key [redacted] hex [redacted] run [redacted]");
  assert.equal(properties.$exception_message, "[redacted]");
  assert.equal(exception.stacktrace.frames[0].filename, "https://seiche.info/assets/index-BdF3k2Lm.js");
  assert.equal(exception.type, "TypeError");
  // PostHog's own transport fields pass untouched, so the event is still accepted.
  assert.equal(properties.token, EXCEPTION.properties.token);
  assert.equal(properties.$session_id, EXCEPTION.properties.$session_id);
  // Ordinary page text and addresses keep their words.
  assert.equal(properties.$pathname, EXCEPTION.properties.$pathname);
  assert.equal(properties.$current_url, "https://seiche.info/money-markets/?utm_source=telegram");
});
