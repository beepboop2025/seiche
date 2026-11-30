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
 * Before an event leaves the page, every URL in it loses its query string and fragment, except
 * utm_* parameters, and a referrer keeps only its origin. On the desk's account view (#account),
 * where a signed-in reader's access token is shown, clicks are not sent at all.
 */
(function () {
  "use strict";

  var TOKEN = "phc_wk8NjBv9sbEGzYXwmqY8RX3qmEdLeFyz4PFUpjPMZpwM";
  var API_HOST = "/e";
  var CLICK_EVENTS = ["$autocapture", "$rageclick", "$dead_click", "$copy_autocapture"];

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

  // The desk keeps its views in the fragment; #account holds the sign-in form and the token.
  function quietView() {
    return here.pathname === "/" && /^#account(?:\/|$)/i.test(here.hash);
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

  // Every string, array item and object key in an event, including the heatmap data keyed by URL.
  function scrub(value) {
    if (value === null || typeof value !== "object") return cleanUrl(value);
    if (Array.isArray(value)) return value.map(scrub);
    var out = {};
    Object.keys(value).forEach(function (key) {
      out[cleanUrl(key)] = scrub(value[key]);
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
      if (!event) return null;
      if (quietView() && CLICK_EVENTS.indexOf(event.event) !== -1) return null;
      event.properties = keepReferrerOrigins(scrub(event.properties || {}));
      if (typeof event.properties.$elements_chain === "string") {
        event.properties.$elements_chain = cleanChain(event.properties.$elements_chain);
      }
      if (event.$set) event.$set = keepReferrerOrigins(scrub(event.$set));
      if (event.$set_once) event.$set_once = keepReferrerOrigins(scrub(event.$set_once));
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
    autocapture: true,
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
