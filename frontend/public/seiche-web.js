/*
 * Cookieless page counts for seiche.info. Every Seiche page loads this one file.
 *
 * PostHog's browser library runs in cookieless "always" mode and talks only to this site's own
 * /e/ path (API_HOST below, the one place to change it). A Cloudflare Worker route on seiche.info,
 * deployed separately from this repository, relays /e/ to PostHog's US hosts, so every request
 * stays on seiche.info and the page policies need no new origin. Nothing is written to cookies or
 * browser storage, no person profile is built, identify() and alias() are never called, and
 * session recording is off. PostHog counts a visitor with a hash it computes on its own servers
 * from a salt it replaces every day; the project is set to discard client IP addresses.
 *
 * Nothing starts on a host other than seiche.info, in an automated browser, with ?verification=1,
 * with Do Not Track or Global Privacy Control on, or with ?privacy_opt_out=1. PostHog documents
 * that cookieless "always" mode keeps capturing whatever opt-out state it holds, so respect_dnt
 * alone would not stop it; this check does. A PostHog toolbar link (#__posthog=) starts nothing
 * either: the toolbar keeps its state in browser storage, and the page policies block it anyway.
 *
 * The desk's account view, where a signed-in reader's access token appears, sends nothing at all.
 * The view is read with the desk's own rule (frontend/src/productRoutes.ts and App.tsx), so an
 * encoded, differently cased or unknown fragment cannot hide it. Copied text is never captured or
 * sent. Before any other event leaves the page, every URL in it loses its query string and
 * fragment, except utm_* parameters, a referrer keeps only its origin, and anything shaped like a
 * key or access token is replaced, in error reports as in every other text.
 */
(function () {
  "use strict";

  var TOKEN = "phc_wk8NjBv9sbEGzYXwmqY8RX3qmEdLeFyz4PFUpjPMZpwM";
  var API_HOST = "/e";
  // frontend/src/productRoutes.ts TERMINAL_TABS and App.tsx DEFAULT_TAB; a test holds them equal.
  var DESK_VIEWS = ["TODAY", "DISPATCHES", "BOARD", "MONEY MARKETS", "WORKBENCH", "CORPUS", "RESEARCH", "GLOBAL", "FX×MATERIALS", "OIL×FUNDING", "SCARCITY", "SUPPLY", "FORECAST", "PHYSICS", "HELM", "MARKET", "CALENDAR", "POSITIONING", "RESONANCE", "TIME MACHINE", "PROOF", "REFEREE", "SYSTEM", "ACCOUNT", "GIFT CITY", "GEOGRAPHY"];
  var DEFAULT_VIEW = "MONEY MARKETS";
  var QUIET_VIEWS = ["ACCOUNT"];
  // PostHog's own identity and transport fields; the token field is the public project token.
  var OWN_FIELDS = ["token", "distinct_id", "$device_id", "$session_id", "$window_id", "$insert_id",
    "$pageview_id", "$prev_pageview_id", "$lib", "$lib_version"];
  var SECRETS = [
    /\b(?:bearer|basic)\s+[A-Za-z0-9._~+\/=|-]{8,}/gi,
    /\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}(?:\.[A-Za-z0-9_-]+)?/g,
    /[^\s|"'<>]{1,64}\|[a-z]+\|\d{9,11}\|[0-9a-f]{64}/g,
    /\b(?:ph[a-z]|sk|pk|rk|gh[pousr]|github_pat|xox[a-z]|glpat)[_-][A-Za-z0-9_-]{12,}/g,
    /\bA[KS]IA[0-9A-Z]{16}\b/g,
    /\b[0-9a-fA-F]{32,}\b/g
  ];

  var here = window.location;
  var browser = window.navigator || {};
  var params = new URLSearchParams(here.search);
  function flagged(name) {
    return params.getAll(name).indexOf("1") !== -1;
  }
  var verification = here.hostname !== "seiche.info" || browser.webdriver === true ||
    flagged("verification");
  var privacyOptOut = browser.globalPrivacyControl === true || browser.doNotTrack === "1" ||
    window.doNotTrack === "1" || flagged("privacy_opt_out");
  if (verification || privacyOptOut || window.posthog || /__posthog=/.test(here.hash)) return;

  // The desk's rule: decode the fragment, take the part before "/", upper-case it. A fragment
  // that names no view leaves the view already shown in place.
  function viewFrom(hash) {
    try {
      var view = decodeURIComponent(String(hash).replace(/^#/, "")).split("/")[0].toUpperCase();
      return DESK_VIEWS.indexOf(view) !== -1 ? view : null;
    } catch (_error) {
      return null;
    }
  }
  var shown = viewFrom(here.hash) || DEFAULT_VIEW;
  window.addEventListener("hashchange", function () {
    var next = viewFrom(here.hash);
    if (next || !here.hash) shown = next || DEFAULT_VIEW;
  });
  function quietView() {
    // The fragment is read again at send time, ahead of any hashchange still queued.
    return QUIET_VIEWS.indexOf(shown) !== -1 || QUIET_VIEWS.indexOf(viewFrom(here.hash)) !== -1;
  }

  // A URL keeps its path; its query string and fragment go, apart from utm_* parameters.
  function cleanUrl(value) {
    if (typeof value !== "string" || !/^(?:[a-z][a-z0-9+.-]*:\/\/|mailto:|tel:|\/)/i.test(value)) {
      return value;
    }
    var cut = value.search(/[?#]/);
    if (cut === -1) return value;
    var kept = [];
    if (value.charAt(cut) === "?") {
      var end = value.indexOf("#", cut);
      value.slice(cut + 1, end === -1 ? value.length : end).split("&").forEach(function (pair) {
        if (/^utm_/i.test(pair)) kept.push(pair);
      });
    }
    return value.slice(0, cut) + (kept.length ? "?" + kept.join("&") : "");
  }

  // Bearer and basic credentials, JWTs, Seiche's own access token, vendor keys, long hex, and any
  // long run that mixes upper case, lower case and digits.
  function redactSecrets(value) {
    if (typeof value !== "string") return value;
    SECRETS.forEach(function (pattern) {
      value = value.replace(pattern, "[redacted]");
    });
    return value.replace(/[A-Za-z0-9_+=-]{32,}/g, function (run) {
      return /[a-z]/.test(run) && /[A-Z]/.test(run) && /[0-9]/.test(run) ? "[redacted]" : run;
    });
  }

  function clean(value) {
    if (typeof value !== "string") return value;
    if (/^(?:[a-z][a-z0-9+.-]*:\/\/|mailto:|tel:|\/)/i.test(value)) return redactSecrets(cleanUrl(value));
    // A URL inside free text, such as an error message, loses its query string and fragment.
    return redactSecrets(value.replace(/\b((?:https?|wss?):\/\/[^\s?#"'<>]*)[?#][^\s"'<>]*/gi, "$1"));
  }

  // Every string, array item and object key in an event, including the heatmap data keyed by URL.
  function scrub(value, own) {
    if (value === null || typeof value !== "object") return own ? value : clean(value);
    if (Array.isArray(value)) return value.map(function (item) { return scrub(item, false); });
    var out = {};
    Object.keys(value).forEach(function (key) {
      out[clean(key)] = scrub(value[key], OWN_FIELDS.indexOf(key) !== -1);
    });
    return out;
  }

  // $referrer, $initial_referrer and the like keep only the scheme and host they came from.
  function keepReferrerOrigins(properties) {
    Object.keys(properties).forEach(function (key) {
      var match = /referrer$/.test(key) && typeof properties[key] === "string" &&
        /^([a-z][a-z0-9+.-]*:\/\/[^/?#]*)/i.exec(properties[key]);
      if (match) properties[key] = match[1] + "/";
    });
    return properties;
  }

  // Autocapture's element chain carries link targets as href="..." inside one string.
  function cleanChain(chain) {
    return chain.replace(/href="((?:[^"\\]|\\.)*)"/g, function (_match, url) {
      return 'href="' + cleanUrl(url) + '"';
    });
  }

  function beforeSend(event) {
    try {
      // The account view sends nothing, not even an error report or a page view.
      if (!event || quietView()) return null;
      // Copied text never leaves the page, on any view.
      if (event.event === "$copy_autocapture") return null;
      var properties = event.properties || {};
      delete properties.$selected_content;
      if (typeof properties.$elements_chain === "string") {
        properties.$elements_chain = cleanChain(properties.$elements_chain);
      }
      event.properties = keepReferrerOrigins(scrub(properties, false));
      if (event.$set) event.$set = keepReferrerOrigins(scrub(event.$set, false));
      if (event.$set_once) event.$set_once = keepReferrerOrigins(scrub(event.$set_once, false));
      return event;
    } catch (_error) {
      // An event that cannot be cleaned is not sent.
      return null;
    }
  }

  // PostHog's published snippet (posthog.com/docs/libraries/js), unchanged. It loads
  // /e/static/array.js through the relay and queues calls until the library arrives.
  !function(t,e){var o,n,p,r;e.__SV||(window.posthog=e,e._i=[],e.init=function(i,s,a){function g(t,e){var o=e.split(".");2==o.length&&(t=t[o[0]],e=o[1]),t[e]=function(){t.push([e].concat(Array.prototype.slice.call(arguments,0)))}}(p=t.createElement("script")).type="text/javascript",p.crossOrigin="anonymous",p.async=!0,p.src=s.api_host.replace(".i.posthog.com","-assets.i.posthog.com")+"/static/array.js",(r=t.getElementsByTagName("script")[0]).parentNode.insertBefore(p,r);var u=e;for(void 0!==a?u=e[a]=[]:a="posthog",u.people=u.people||[],Object.defineProperty(u,"toString",{configurable:!0,enumerable:!0,writable:!0,value:function(t){var e="posthog";return"posthog"!==a&&(e+="."+a),t||(e+=" (stub)"),e}}),Object.defineProperty(u.people,"toString",{configurable:!0,enumerable:!0,writable:!0,value:function(){return u.toString(1)+".people (stub)"}}),o="init capture register register_once register_for_session unregister unregister_for_session getFeatureFlag getFeatureFlagResult isFeatureEnabled reloadFeatureFlags updateEarlyAccessFeatureEnrollment getEarlyAccessFeatures on onFeatureFlags onSessionId getSurveys getActiveMatchingSurveys renderSurvey canRenderSurvey getNextSurveyStep identify setPersonProperties group resetGroups setPersonPropertiesForFlags resetPersonPropertiesForFlags setGroupPropertiesForFlags resetGroupPropertiesForFlags reset get_distinct_id getGroups get_session_id get_session_replay_url alias set_config startSessionRecording stopSessionRecording sessionRecordingStarted captureException loadToolbar get_property getSessionProperty createPersonProfile opt_in_capturing opt_out_capturing has_opted_in_capturing has_opted_out_capturing clear_opt_in_out_capturing debug".split(" "),n=0;n<o.length;n++)g(u,o[n]);e._i.push([i,s,a])},e.__SV=1)}(document,window.posthog||[]);

  window.posthog.init(TOKEN, {
    api_host: API_HOST,
    ui_host: "https://us.posthog.com",
    defaults: "2026-08-30",
    cookieless_mode: "always",
    persistence: "memory",
    person_profiles: "never",
    disable_session_recording: true,
    autocapture: {capture_copied_text: false},
    capture_pageview: true,
    capture_pageleave: true,
    capture_exceptions: true,
    respect_dnt: true,
    mask_personal_data_properties: true,
    before_send: beforeSend,
    loaded: function (instance) {
      instance.register({product: "seiche", surface: "web"});
    }
  });
}());
