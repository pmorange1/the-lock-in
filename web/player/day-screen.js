(function () {
  "use strict";

  function $(id) { return document.getElementById(id); }

  function ensureDayBrief() {
    var home = $("tab-home");
    if (!home || $("dayBrief")) return;
    var hero = $("caseHero");
    var brief = document.createElement("div");
    brief.className = "day-brief";
    brief.id = "dayBrief";
    brief.innerHTML =
      '<p class="day-label">DAY <span id="homeDayNum">—</span></p>' +
      '<h1 class="serif" id="homeDayTitle">Day —</h1>' +
      '<section class="know-so-far">' +
      "<h2>What we know so far</h2>" +
      '<div id="homeSummary"><p class="muted">Loading the brief…</p></div>' +
      "</section>" +
      '<details class="play-guide">' +
      "<summary>How to play & this scenario</summary>" +
      '<div class="play-guide-body" id="homeScenarioBody">' +
      "<h3>How to play</h3>" +
      "<p>Each day the house releases evidence and private intel. Read your dossier, examine the board, use your powers carefully, and note what does not add up.</p>" +
      "<ul>" +
      "<li><b>My Story</b> — your private role file.</li>" +
      "<li><b>Evidence</b> — house exhibits and sealed private files.</li>" +
      "<li><b>More</b> — abilities, Archivist questions, votes, notebook.</li>" +
      "</ul>" +
      "<h3>This scenario</h3>" +
      '<p id="scenarioBlurb">The brief will appear once the case is loaded.</p>' +
      "</div></details>";
    if (hero && hero.parentNode === home) {
      hero.insertAdjacentElement("afterend", brief);
    } else {
      home.insertBefore(brief, home.firstChild);
    }
  }

  function escapeHtml(s) {
    return String(s || "")
      .replace(/&/g, "&")
      .replace(/</g, "<")
      .replace(/>/g, ">")
      .replace(/"/g, """);
  }

  function syncDayFromLegacy() {
    ensureDayBrief();
    var dayEl = $("homeDay");
    var badge = $("homeDayBadge");
    var sub = $("homeSub");
    var title = $("homeDayTitle");
    var num = $("homeDayNum");
    var summary = $("homeSummary");
    if (dayEl && title) {
      var t = (dayEl.textContent || "").trim();
      title.textContent = t || "Day —";
      var m = t.match(/(\d+)/);
      if (num) num.textContent = m ? m[1] : "—";
    }
    if (badge && num && !num.textContent.replace(/[—\s]/g, "")) {
      var b = (badge.textContent || "").replace(/DAY/i, "").trim();
      if (b) num.textContent = b;
    }
    if (summary) {
      var parts = [];
      if (sub && sub.textContent.trim()) parts.push("<p>" + escapeHtml(sub.textContent.trim()) + "</p>");
      var whisper = $("homeWhisper");
      if (whisper && !whisper.hidden && whisper.textContent.trim()) {
        parts.push("<p><em>" + escapeHtml(whisper.textContent.trim()) + "</em></p>");
      }
      var feed = $("homeFeed");
      if (feed) {
        var cards = feed.querySelectorAll(".card");
        if (cards.length) {
          var lis = [];
          cards.forEach(function (c, i) {
            if (i > 4) return;
            var h = c.querySelector("h3, .card-title, strong");
            var p = c.querySelector("p");
            var line = (h && h.textContent) || (p && p.textContent) || c.textContent;
            line = (line || "").replace(/\s+/g, " ").trim().slice(0, 120);
            if (line) lis.push("<li>" + escapeHtml(line) + "</li>");
          });
          if (lis.length) parts.push("<p><b>On the board today</b></p><ul>" + lis.join("") + "</ul>");
        }
      }
      if (!parts.length) {
        parts.push("<p>No public brief yet for this day. Check Evidence when the house posts, and keep your sealed files private.</p>");
      }
      summary.innerHTML = parts.join("");
    }
  }

  function stampPrivateCards() {
    document.querySelectorAll(".ev-card, button.ev-card").forEach(function (card) {
      var src = (card.getAttribute("data-source") || "").toLowerCase();
      var txt = (card.textContent || "").toLowerCase();
      var isPriv =
        src === "private" ||
        card.classList.contains("is-private") ||
        card.classList.contains("envelope") ||
        txt.indexOf("sealed") !== -1 ||
        txt.indexOf("private") !== -1;
      if (!isPriv) return;
      card.classList.add("is-private");
      card.setAttribute("data-source", "private");
      if (!card.querySelector(".top-secret-stamp")) {
        var st = document.createElement("span");
        st.className = "top-secret-stamp";
        st.textContent = "Top Secret";
        card.appendChild(st);
      }
      var thumb = card.querySelector(".exhibit-thumb");
      if (thumb) {
        var img = thumb.querySelector("img");
        if (img) {
          img.style.display = "none";
          img.removeAttribute("src");
        }
      }
    });
  }

  function wireScenarioBlurb() {
    var blurb = $("scenarioBlurb");
    if (!blurb) return;
    var venue = $("caseHeroVenue");
    var caseName = (venue && venue.textContent) || "";
    var me = window.ME || {};
    if (me.case_name) caseName = me.case_name;
    if (caseName) {
      blurb.textContent =
        "You are locked into " +
        caseName +
        ". A death occurred overnight. Someone in the house is the Killer. Gather evidence, pressure suspects, and vote before the final day.";
    }
  }

  function observeEvidence() {
    var list = $("evidenceList");
    if (!list || list._lockinObs) return;
    var obs = new MutationObserver(function () { stampPrivateCards(); });
    obs.observe(list, { childList: true, subtree: true });
    list._lockinObs = obs;
  }

  function refresh() {
    ensureDayBrief();
    syncDayFromLegacy();
    stampPrivateCards();
    wireScenarioBlurb();
  }

  function boot() {
    refresh();
    observeEvidence();
    setInterval(function () {
      syncDayFromLegacy();
      stampPrivateCards();
      wireScenarioBlurb();
    }, 2000);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
  window.LOCKIN_DAY_SCREEN = { refresh: refresh, stamp: stampPrivateCards };
})();
