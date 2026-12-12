(function () {
  "use strict";

  var MEASUREMENT_ID = "G-TKKZS8E7BN";
  var APP_NAME = "pitwall";
  var CONSENT_COOKIE = "ak_consent";
  var CONSENT_MAX_AGE = 15552000;
  var EEA_UK_REGIONS = [
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR",
    "DE", "GR", "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL",
    "PL", "PT", "RO", "SK", "SI", "ES", "SE", "IS", "LI", "NO", "GB"
  ];
  var EEA_UK_TIMEZONES = new Set([
    "Europe/London", "Europe/Belfast", "Europe/Dublin", "Europe/Paris",
    "Europe/Berlin", "Europe/Busingen", "Europe/Amsterdam", "Europe/Brussels",
    "Europe/Luxembourg", "Europe/Madrid", "Europe/Lisbon", "Europe/Rome",
    "Europe/Vatican", "Europe/San_Marino", "Europe/Vienna", "Europe/Prague",
    "Europe/Warsaw", "Europe/Budapest", "Europe/Bucharest", "Europe/Sofia",
    "Europe/Athens", "Europe/Helsinki", "Europe/Mariehamn", "Europe/Stockholm",
    "Europe/Oslo", "Europe/Copenhagen", "Europe/Tallinn", "Europe/Riga",
    "Europe/Vilnius", "Europe/Bratislava", "Europe/Ljubljana", "Europe/Zagreb",
    "Europe/Malta", "Europe/Nicosia", "Asia/Nicosia", "Europe/Vaduz",
    "Europe/Gibraltar", "Europe/Jersey", "Europe/Guernsey", "Europe/Isle_of_Man",
    "Atlantic/Reykjavik", "Atlantic/Canary", "Atlantic/Madeira", "Atlantic/Azores",
    "Atlantic/Faroe", "Arctic/Longyearbyen",
    "GB", "GB-Eire", "Eire", "CET", "MET", "WET", "EET",
    "Poland", "Portugal", "Iceland"
  ]);

  var currentScript = document.currentScript;
  var dataset = (currentScript && currentScript.dataset) || {};
  var manualPageview = dataset.manualPageview === "true";
  var docSection = dataset.docSection || "";
  var pathTail = "";
  try {
    pathTail = (location.pathname || "").split("/").pop() || "";
  } catch (_) {}
  var mockupName = dataset.mockupName || (docSection === "mockup" ? pathTail.replace(/\.html$/i, "") : "");

  var proto = "";
  var hostname = "";
  try {
    proto = location.protocol || "";
    hostname = (location.hostname || "").toLowerCase();
  } catch (_) {}

  var gaDisabledFlag = false;
  try {
    gaDisabledFlag = localStorage.getItem("ga_disable") === "1";
  } catch (_) {}

  var isLocal =
    proto === "file:" ||
    hostname === "" ||
    hostname === "localhost" ||
    hostname === "127.0.0.1" ||
    hostname === "[::1]" ||
    hostname === "::1" ||
    hostname.endsWith(".local") ||
    gaDisabledFlag;

  var isArthurku = hostname === "arthurku.com" || hostname.endsWith(".arthurku.com");

  var debugMode = false;
  var forceShowConsent = false;
  try {
    var searchParams = new URLSearchParams(location.search || "");
    debugMode = searchParams.get("ga_debug") === "1";
    forceShowConsent = searchParams.get("show_consent") === "1";
  } catch (_) {}

  function readConsentCookie() {
    try {
      var raw = document.cookie || "";
      if (!raw) return "";
      var parts = raw.split(";");
      for (var i = 0; i < parts.length; i++) {
        var part = parts[i].trim();
        if (part.indexOf(CONSENT_COOKIE + "=") === 0) {
          var val = decodeURIComponent(part.slice(CONSENT_COOKIE.length + 1));
          if (val === "granted" || val === "denied") return val;
        }
      }
    } catch (_) {}
    return "";
  }

  function writeConsentCookie(value) {
    if (value !== "granted" && value !== "denied") return;
    try {
      var cookie = CONSENT_COOKIE + "=" + value + "; Max-Age=" + CONSENT_MAX_AGE + "; Path=/; SameSite=Lax";
      if (proto === "https:") {
        cookie += "; Secure";
      }
      if (isArthurku) {
        cookie += "; Domain=.arthurku.com";
      }
      document.cookie = cookie;
    } catch (_) {}
  }

  function isEeaUkTimezone() {
    try {
      var tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
      return Boolean(tz && EEA_UK_TIMEZONES.has(tz));
    } catch (_) {
      return false;
    }
  }

  if (isLocal) {
    window["ga-disable-" + MEASUREMENT_ID] = true;
  }

  window.dataLayer = window.dataLayer || [];
  function gtag() {
    window.dataLayer.push(arguments);
  }
  window.gtag = window.gtag || gtag;

  window.gtag("consent", "default", {
    ad_storage: "denied",
    ad_user_data: "denied",
    ad_personalization: "denied",
    analytics_storage: "granted"
  });

  window.gtag("consent", "default", {
    ad_storage: "denied",
    ad_user_data: "denied",
    ad_personalization: "denied",
    analytics_storage: "denied",
    region: EEA_UK_REGIONS,
    wait_for_update: 500
  });

  var savedConsent = readConsentCookie();
  if (savedConsent) {
    window.gtag("consent", "update", {
      ad_storage: "denied",
      ad_user_data: "denied",
      ad_personalization: "denied",
      analytics_storage: savedConsent
    });
  }

  if (!isLocal) {
    window.gtag("set", "ads_data_redaction", true);
    window.gtag("js", new Date());
    window.gtag("set", { app_name: APP_NAME });

    var config = {
      app_name: APP_NAME,
      cookie_flags: "SameSite=Lax;Secure",
      allow_google_signals: false,
      allow_ad_personalization_signals: false
    };
    if (isArthurku) config.cookie_domain = "arthurku.com";
    if (debugMode) config.debug_mode = true;
    if (manualPageview) config.send_page_view = false;
    if (docSection) config.doc_section = docSection;
    if (mockupName) config.mockup_name = mockupName;

    window.gtag("config", MEASUREMENT_ID, config);

    var gtagScript = document.createElement("script");
    gtagScript.async = true;
    gtagScript.src = "https://www.googletagmanager.com/gtag/js?id=" + MEASUREMENT_ID;
    (document.head || document.documentElement).appendChild(gtagScript);
  }

  function injectConsentStyle() {
    if (document.getElementById("ak-consent-style")) return;
    var style = document.createElement("style");
    style.id = "ak-consent-style";
    style.textContent =
      "#ak-consent-banner{position:fixed;right:16px;bottom:16px;z-index:2147483000;max-width:380px;width:calc(100vw - 32px);padding:14px 16px;border-radius:10px;border:1px solid #d0d7de;background:#fff;color:#1a1d21;box-shadow:0 12px 32px rgba(0,0,0,.16);font:13px/1.45 system-ui,-apple-system,\"Segoe UI\",Roboto,sans-serif;box-sizing:border-box}" +
      "#ak-consent-banner *{box-sizing:border-box}" +
      "#ak-consent-banner p{margin:0 0 12px;font-size:13px;line-height:1.45;color:inherit}" +
      "#ak-consent-banner strong{display:block;margin-bottom:4px;font-size:14px;font-weight:700}" +
      "#ak-consent-banner .ak-consent-actions{display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap}" +
      "#ak-consent-banner button{font:600 13px/1.2 system-ui,-apple-system,\"Segoe UI\",Roboto,sans-serif;padding:7px 13px;border-radius:6px;cursor:pointer;border:1px solid #d0d7de;background:transparent;color:inherit}" +
      "#ak-consent-banner button:hover{border-color:currentColor}" +
      "#ak-consent-banner button.ak-consent-accept{background:#1a1d21;border-color:#1a1d21;color:#fff}" +
      "#ak-consent-banner button.ak-consent-accept:hover{opacity:.9}" +
      "@media (prefers-color-scheme:dark){" +
      "#ak-consent-banner{background:#1a1d21;color:#e6e8eb;border-color:#2a2f35;box-shadow:0 12px 32px rgba(0,0,0,.5)}" +
      "#ak-consent-banner button{border-color:#3a4149;color:#e6e8eb}" +
      "#ak-consent-banner button.ak-consent-accept{background:#e6e8eb;border-color:#e6e8eb;color:#121417}" +
      "}" +
      "@media (max-width:480px){#ak-consent-banner{left:12px;right:12px;bottom:12px;width:auto;max-width:none}}";
    (document.head || document.documentElement).appendChild(style);
  }

  function closeBanner() {
    var existing = document.getElementById("ak-consent-banner");
    if (existing && existing.parentNode) {
      existing.parentNode.removeChild(existing);
    }
  }

  function applyConsent(choice) {
    writeConsentCookie(choice);
    savedConsent = choice;
    window.gtag("consent", "update", {
      ad_storage: "denied",
      ad_user_data: "denied",
      ad_personalization: "denied",
      analytics_storage: choice
    });
    closeBanner();
  }

  function renderBanner() {
    if (!document.body) return;
    injectConsentStyle();
    closeBanner();

    var banner = document.createElement("div");
    banner.id = "ak-consent-banner";
    banner.setAttribute("role", "dialog");
    banner.setAttribute("aria-label", "Analytics preferences");

    var p = document.createElement("p");
    var title = document.createElement("strong");
    title.textContent = "Analytics preferences";
    p.appendChild(title);
    p.appendChild(document.createTextNode(
      "This site uses Google Analytics to understand page visits and documentation usage. No advertising or cross-site tracking is enabled."
    ));

    var actions = document.createElement("div");
    actions.className = "ak-consent-actions";

    var declineBtn = document.createElement("button");
    declineBtn.type = "button";
    declineBtn.className = "ak-consent-decline";
    declineBtn.textContent = "Decline";
    declineBtn.addEventListener("click", function () {
      applyConsent("denied");
    });

    var acceptBtn = document.createElement("button");
    acceptBtn.type = "button";
    acceptBtn.className = "ak-consent-accept";
    acceptBtn.textContent = "Accept";
    acceptBtn.addEventListener("click", function () {
      applyConsent("granted");
    });

    actions.appendChild(declineBtn);
    actions.appendChild(acceptBtn);
    banner.appendChild(p);
    banner.appendChild(actions);
    document.body.appendChild(banner);
  }

  function onReady(fn) {
    if (document.readyState === "interactive" || document.readyState === "complete") {
      fn();
    } else {
      document.addEventListener("DOMContentLoaded", fn, { once: true });
    }
  }

  function openConsentPreferences() {
    onReady(renderBanner);
  }

  function track(name, params) {
    if (isLocal || !name) return;
    var payload = params && typeof params === "object" ? Object.assign({}, params) : {};
    window.gtag("event", name, payload);
  }

  function pageView(params) {
    if (isLocal) return;
    var opts = params && typeof params === "object" ? params : {};
    var pagePath = opts.page_path || "/";
    var origin = "";
    try {
      origin = location.origin || "";
    } catch (_) {}
    var payload = Object.assign({}, opts, {
      page_path: pagePath,
      page_location: origin + pagePath,
      page_title: opts.page_title || document.title
    });
    window.gtag("event", "page_view", payload);
  }

  window.pitwallAnalytics = {
    track: track,
    pageView: pageView,
    openConsentPreferences: openConsentPreferences
  };

  document.addEventListener("click", function (event) {
    var target = event.target && event.target.closest ? event.target.closest("[data-consent-open]") : null;
    if (!target) return;
    event.preventDefault();
    openConsentPreferences();
  });

  if ((!isLocal && !savedConsent && isEeaUkTimezone()) || forceShowConsent) {
    onReady(renderBanner);
  }
})();
