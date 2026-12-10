(function(){
  var TOKEN_KEY = "lockin_player_token";
  var token = localStorage.getItem(TOKEN_KEY) || "";
  var selectedAbility = null;
  var evidenceCache = [];
  var evidenceFilter = "all";

  function $(id){ return document.getElementById(id); }
  function toast(msg){
    var t = $("toast");
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(toast._t);
    toast._t = setTimeout(function(){ t.hidden = true; }, 2200);
  }
  async function api(path, opts){
    opts = opts || {};
    var headers = Object.assign({"Content-Type":"application/json"}, opts.headers || {});
    if (token) headers.Authorization = "Bearer " + token;
    var r = await fetch(path, Object.assign({}, opts, { headers: headers }));
    var j;
    try { j = await r.json(); } catch (e) { j = { detail: "Bad response" }; }
    if (!r.ok) throw new Error(j.detail || j.message || ("Error " + r.status));
    return j;
  }
  function skeleton(kind){
    if (kind === "card") return '<div class="card skel-card"><div class="skel skel-line w40"></div><div class="skel skel-line w90"></div><div class="skel skel-line w60"></div></div>';
    if (kind === "stack") return skeleton("card") + skeleton("card");
    return '<div class="skel skel-line w60"></div>';
  }
  function esc(s){
    return String(s == null ? "" : s)
      .split("&").join("&"+"amp;")
      .split("<").join("&"+"lt;")
      .split(">").join("&"+"gt;")
      .split('"').join("&"+"quot;");
  }

  function cleanPlayerText(raw){
    var s = String(raw == null ? "" : raw);
    s = s.replace(/Use:\s*DM the Archivist[`\s]*ABILITY\s+[\w]+[`\s]*/gi, "Use from the Powers tab.");
    s = s.replace(/Use:\s*DM the Archivist[^.]*\.?/gi, "Use from the Powers tab.");
    s = s.replace(/\*?WHAT YOU WANT:\*?/gi, " ");
    s = s.replace(/\*?IN ONE LINE:\*?/gi, " ");
    s = s.replace(/\s+/g, " ").trim();
    return s;
  }

  function formatInline(raw){
    var s = esc(cleanPlayerText(raw));
    s = s.replace(/\*([^*\n]+)\*/g, "<strong>$1</strong>");
    s = s.replace(/`([^`]+)`/g, '<span class="code-chip">$1</span>');
    s = s.replace(/\b(\d{2}:\d{2}(?:[–-]\d{2}:\d{2})?)\b/g, '<span class="time-chip">$1</span>');
    s = s.replace(/(#[A-Z0-9]{1,4}\b)/g, '<span class="id-chip">$1</span>');
    s = s.replace(/\bID\s*(#[A-Z0-9]{1,4})\b/gi, '<span class="id-chip">$1</span>');
    return s;
  }

  function formatLockId(raw){
    var s = String(raw || "").trim();
    var m = s.match(/#\s*([A-Z0-9]{1,4})/i) || s.match(/\b([0-9]{1,4})\b/);
    if (m) return "#" + m[1].replace(/^#/, "");
    return s || "—";
  }

  function stripBullet(line){
    return line.replace(/^[•\-\*]\s*/, "").trim();
  }

  function parseDossierText(raw){
    var text = String(raw || "").trim();
    var out = {
      roleHeader: "", lockId: "", lockNote: "", oneLine: "", objective: "",
      knows: [], did: [], secret: [], abilities: [], archivistNote: "", scoring: [], rawFallback: text
    };
    if (!text) return out;
    var blocks = text.split(/\n{2,}/);
    blocks.forEach(function(block){
      var b = block.trim();
      if (!b) return;
      if (b.indexOf("*YOUR SECRET ROLE:*") === 0 || b.indexOf("*YOUR PRIVATE SMART-LOCK ID:*") !== -1) {
        b.split("\n").forEach(function(line){
          if (line.indexOf("*YOUR SECRET ROLE:*") === 0) out.roleHeader = line.replace("*YOUR SECRET ROLE:*", "").trim();
          else if (line.indexOf("*YOUR PRIVATE SMART-LOCK ID:*") === 0) {
            var rest = line.replace("*YOUR PRIVATE SMART-LOCK ID:*", "").trim();
            var m = rest.match(/^([^\s(]+)\s*(?:\*\(([^)]+)\)\*)?/);
            if (m) { out.lockId = m[1]; out.lockNote = m[2] || ""; }
            else out.lockId = rest;
          }
        });
        return;
      }
      if (b.indexOf("*IN ONE LINE:*") === 0) { out.oneLine = b.replace("*IN ONE LINE:*", "").trim(); return; }
      if (b.indexOf("*YOUR OBJECTIVE:*") === 0 || b.indexOf("*WHAT YOU WANT:*") === 0) {
        out.objective = b.replace(/\*YOUR OBJECTIVE:\*/i, "").replace(/\*WHAT YOU WANT:\*/i, "").trim(); return;
      }
      if (b.indexOf("*WHAT YOU KNOW:*") === 0) { out.knows = b.split("\n").slice(1).map(stripBullet).filter(Boolean); return; }
      if (b.indexOf("*WHAT YOU DID:*") === 0) { out.did = b.split("\n").slice(1).map(stripBullet).filter(Boolean); return; }
      if (b.indexOf("*YOUR SECRET:*") === 0) {
        out.secret = b.split("\n").slice(1).map(stripBullet).filter(Boolean);
        if (!out.secret.length) out.secret = [b.replace("*YOUR SECRET:*", "").trim()].filter(Boolean);
        return;
      }
      if (b.indexOf("*YOUR ABILITIES:*") === 0 || b.indexOf("*ABILITIES:*") === 0) {
        out.abilities = b.split("\n").slice(1).map(stripBullet).filter(Boolean); return;
      }
      if (b.indexOf("*HOW YOU SCORE:*") === 0 || b.indexOf("*SCORING:*") === 0) {
        b.split("\n").slice(1).forEach(function(line){
          var s = stripBullet(line);
          var mm = s.match(/^([+−\-]?\d+)\s*[—\-:]\s*(.+)$/);
          if (mm) out.scoring.push({ pts: mm[1], desc: mm[2] });
          else if (s) out.scoring.push({ pts: "", desc: s });
        });
        return;
      }
      if (/archivist/i.test(b) && /note|caution|warning|testimony/i.test(b)) {
        out.archivistNote = b.replace(/^\*?[^*]*\*:?\s*/, "").trim() || b;
      }
    });
    return out;
  }

  function renderDossierCards(d){
    var src = d && d.dossier ? d.dossier : null;
    var parsed = src ? {
      roleHeader: src.is_killer ? "THE KILLER" : ((src.role_name || "") + (src.category ? " (" + src.category + ")" : "")),
      lockId: src.lockId || src.lock_id || "",
      lockNote: src.lockNote || src.lock_note || "Keep private unless you choose to reveal it",
      oneLine: cleanPlayerText(src.oneline || ""),
      objective: cleanPlayerText(src.objective || ""),
      knows: src.knows || [],
      did: src.did || [],
      secret: src.secret || [],
      abilities: src.abilities || [],
      archivistNote: src.archivistNote || src.archivist_note || "",
      scoring: (src.scoring || []).map(function(x){ return { pts: x.pts, desc: x.label || x.desc }; }),
      rawFallback: d.text || ""
    } : parseDossierText(d.text);

    var isKiller = !!(src ? src.is_killer : /KILLER/i.test(parsed.roleHeader || d.role_name || ""));
    var catMatch = (parsed.roleHeader || "").match(/\(([^)]+)\)/);
    var category = isKiller ? "KILLER" : ((src && src.category) || (catMatch ? catMatch[1] : "")).toUpperCase();

    var badge = $("dossierCategoryBadge");
    if (badge) {
      if (category) {
        badge.textContent = category;
        badge.className = "pill " + (isKiller ? "pill-danger" : "pill-neutral");
        badge.hidden = false;
      } else {
        badge.hidden = true;
      }
    }

    if (!parsed.objective && !parsed.did.length && !parsed.knows.length && !parsed.oneLine) {
      $("dossierStructured").innerHTML = '<div class="body-block">' + esc(d.text || "") + '</div>';
      return;
    }

    var html = [];
    html.push(
      '<section class="card dossier-hero ' + (isKiller ? 'is-killer' : '') + '">' +
        (parsed.lockId
          ? '<div class="lock-strip">' +
              '<div><div class="eyebrow">PRIVATE SMART-LOCK ID</div><div class="muted small">' + esc(parsed.lockNote) + '</div></div>' +
              '<div class="lock-id-box">' + esc(formatLockId(parsed.lockId)) + '</div>' +
            '</div>'
          : '') +
        '<div class="eyebrow">IDENTITY</div>' +
        '<h2 class="card-title">' + esc((d.role_name || parsed.roleHeader || "Your role").replace(/\s*\([^)]*\)\s*$/, "")) + '</h2>' +
        (parsed.oneLine ? '<p class="dossier-hook">' + formatInline(parsed.oneLine) + '</p>' : '') +
      '</section>'
    );

    if (parsed.objective) {
      html.push(
        '<section class="card">' +
          '<div class="eyebrow red">OBJECTIVE</div>' +
          '<h2 class="card-title">What you are trying to do</h2>' +
          '<div class="objective-text">' + formatInline(parsed.objective) + '</div>' +
        '</section>'
      );
    }

    if (parsed.secret.length) {
      html.push(
        '<section class="card secret-card">' +
          '<div class="row-between">' +
            '<div class="eyebrow red">PRIVATE SECRET</div>' +
            '<button type="button" class="btn ghost small-btn" id="btnToggleSecret">Reveal</button>' +
          '</div>' +
          '<div id="secretBox" data-revealed="0">' +
            '<div id="secretMask" class="secret-mask">••••••••••••••••</div>' +
            '<div id="secretContent" class="secret-content" hidden>' +
              parsed.secret.map(function(item){ return '<p style="margin:.35rem 0">' + formatInline(item) + '</p>'; }).join("") +
            '</div>' +
          '</div>' +
        '</section>'
      );
    }

    if (parsed.knows.length) {
      html.push(
        '<section class="card">' +
          '<div class="eyebrow">INTEL &amp; CLUES</div>' +
          '<h2 class="card-title">What you know</h2>' +
          '<ul class="dossier-list">' +
            parsed.knows.map(function(item){ return '<li>' + formatInline(item) + '</li>'; }).join("") +
          '</ul>' +
        '</section>'
      );
    }

    if (parsed.did.length) {
      html.push(
        '<section class="card">' +
          '<div class="eyebrow">YOUR MOVEMENTS</div>' +
          '<h2 class="card-title">What you did</h2>' +
          '<ul class="dossier-timeline">' +
            parsed.did.map(function(item){ return '<li>' + formatInline(item) + '</li>'; }).join("") +
          '</ul>' +
        '</section>'
      );
    }

    if (parsed.abilities.length) {
      html.push(
        '<section class="card">' +
          '<div class="row-between">' +
            '<div><div class="eyebrow">ACTIVE POWERS (FROM DAY 2)</div><h2 class="card-title">Your abilities</h2></div>' +
            '<button type="button" class="btn ghost small-btn" data-go-dossier="abilities">Open tab</button>' +
          '</div>' +
          '<div class="ability-mini-stack">' +
            parsed.abilities.map(function(item){
              var t = cleanPlayerText(item).replace(/^[•\-\*]\s*/, "");
              var name = "";
              var rest = t;
              var m = t.match(/^\*?([^*:(]+)\*?\s*(\([^)]+\))?\s*:?\s*(.*)$/);
              if (m) { name = (m[1] || "").trim(); rest = ((m[2] || "") + " " + (m[3] || "")).trim(); }
              return '<div class="ability-mini"><div class="ability-mini-name">' + esc(name || "Ability") + '</div><div class="ability-mini-body">' + formatInline(rest || t) + '</div></div>';
            }).join("") +
          '</div>' +
        '</section>'
      );
    }

    if (parsed.scoring.length) {
      html.push(
        '<section class="card">' +
          '<div class="eyebrow">ENDGAME</div>' +
          '<h2 class="card-title">How you score</h2>' +
          '<div class="score-grid">' +
            parsed.scoring.map(function(s){
              return '<div class="score-item"><span class="score-pts">' + esc(s.pts) + '</span><span>' + esc(s.desc) + '</span></div>';
            }).join("") +
          '</div>' +
        '</section>'
      );
    }

    if (parsed.archivistNote) {
      html.push('<div class="archivist-note"><strong>Archivist caution:</strong> ' + esc(parsed.archivistNote) + '</div>');
    }

    if (d.text) {
      html.push(
        '<details class="card raw-sheet-details">' +
          '<summary class="muted small">View unformatted sheet</summary>' +
          '<div class="body-block">' + esc(d.text) + '</div>' +
        '</details>'
      );
    }

    $("dossierStructured").innerHTML = html.join("");

    var toggleBtn = $("btnToggleSecret");
    if (toggleBtn) {
      toggleBtn.addEventListener("click", function(){
        var box = $("secretBox");
        var revealed = box.getAttribute("data-revealed") === "1";
        box.setAttribute("data-revealed", revealed ? "0" : "1");
        $("secretMask").hidden = !revealed;
        $("secretContent").hidden = revealed;
        toggleBtn.textContent = revealed ? "Reveal" : "Hide";
      });
    }
    var abBtn = $("dossierStructured").querySelector("[data-go-dossier]");
    if (abBtn) abBtn.addEventListener("click", function(){ tab("abilities"); });
  }

  function showJoin(err){
    $("view-join").hidden = false;
    $("view-app").hidden = true;
    if (err) { $("joinErr").hidden = false; $("joinErr").textContent = err; }
  }
  function prefillFromQuery(){
    var params = new URLSearchParams(location.search);
    var code = params.get("code") || params.get("case_code") || "";
    var name = params.get("name") || "";
    var pin = params.get("pin") || "";
    if (code && $("caseCode")) $("caseCode").value = code;
    if (name && $("joinName")) $("joinName").value = name;
    if (pin && $("joinPin")) $("joinPin").value = pin;
    return !!(code && name && pin);
  }
  function showApp(){
    $("view-join").hidden = true;
    $("view-app").hidden = false;
  }

  var TABS = ["home","dossier","evidence","ask","abilities","moments"];

  function applyMomentFocus(day){
    day = Number(day) || 1;
    var cards = document.querySelectorAll("#tab-moments .moment-card");
    if (!cards.length) return;
    var focusIdx = day >= 5 ? 2 : (day >= 4 ? 1 : (day >= 3 ? 0 : -1));
    cards.forEach(function(card, idx){
      card.classList.remove("is-focus", "is-dim");
      var lock = card.querySelector(".moment-lock");
      if (lock) lock.remove();
      if (focusIdx < 0) {
        card.classList.add("is-dim");
        var p = document.createElement("p");
        p.className = "moment-lock";
        p.textContent = "Opens from Day 3.";
        card.appendChild(p);
        return;
      }
      if (idx === focusIdx) card.classList.add("is-focus");
      else if (idx > focusIdx) {
        card.classList.add("is-dim");
        var p2 = document.createElement("p");
        p2.className = "moment-lock";
        p2.textContent = idx === 1 ? "Typically Day 4." : "Typically Day 5.";
        card.appendChild(p2);
      }
    });
  }

  function tab(name){
    TABS.forEach(function(t){
      $("tab-" + t).hidden = t !== name;
      var b = document.querySelector('.tab[data-tab="'+t+'"]');
      if (b) {
        b.classList.toggle("active", t === name);
        b.setAttribute("aria-selected", t === name ? "true" : "false");
      }
    });
    if (name === "dossier") loadDossier();
    if (name === "evidence") loadEvidence();
    if (name === "moments") { loadPlayers(); loadFinalVote(); applyMomentFocus(window.__lockinDay || 1); }
    if (name === "home") loadHome();
    if (name === "ask") loadAsk();
    if (name === "abilities") loadAbilities();
  }

  async function consumeMagic(){
    var params = new URLSearchParams(location.search);
    var t = params.get("token") || params.get("t");
    if (!t) return false;
    try {
      var res = await api("/api/auth/magic?token=" + encodeURIComponent(t));
      token = res.token;
      localStorage.setItem(TOKEN_KEY, token);
      history.replaceState({}, "", "/player");
      return true;
    } catch (e) {
      showJoin(e.message);
      return false;
    }
  }

  async function join(){
    $("joinErr").hidden = true;
    try {
      var res = await api("/api/auth/join", {
        method: "POST",
        body: JSON.stringify({
          case_code: $("caseCode").value.trim(),
          name: $("joinName").value.trim(),
          pin: $("joinPin").value.trim()
        })
      });
      token = res.token;
      localStorage.setItem(TOKEN_KEY, token);
      history.replaceState({}, "", "/player");
      await bootApp();
      toast("Welcome, " + res.player.name);
    } catch (e) {
      $("joinErr").hidden = false;
      $("joinErr").textContent = e.message;
    }
  }

  function logout(){
    token = "";
    localStorage.removeItem(TOKEN_KEY);
    showJoin();
  }

  async function bootApp(){
    var me = await api("/api/me");
    var cn = me.case_name || "CASE";
    $("caseLabel").textContent = cn.length > 28 ? cn.slice(0, 26) + "…" : cn;
    $("caseLabel").title = cn;
    $("whoLabel").textContent = me.name + (me.is_archivist ? " · Archivist" : "");
    showApp();
    tab("home");
  }

  async function loadHome(){
    try {
      var data = await api("/api/public/today");
      var day = data.current_day || 1;
      window.__lockinDay = day;
      var total = data.total_days || 5;
      $("homeDay").textContent = "Day " + day + " of " + total;
      $("homeDayBadge").textContent = "DAY " + day;
      $("homeSub").textContent = (data.case_name || "") + (data.date ? " · " + data.date : "");
      var track = [];
      for (var d = 1; d <= total; d++) {
        var cls = "day-step" + (d < day ? " done" : (d === day ? " now" : ""));
        track.push('<div class="'+cls+'">D'+d+'</div>');
      }
      if ($("homeDayTrack")) $("homeDayTrack").innerHTML = track.join("");
      var guides = {
        1: "Start with My file. Learn your role and secret. Public evidence usually begins on Day 2.",
        2: "Check Evidence for new public items. Talk to the group. Ask the Archivist only if you are stuck.",
        3: "More evidence lands. When the group is ready, open Votes and submit your top two suspects.",
        4: "Late evidence and the challenge. Name one evidence item you want pressure on.",
        5: "Final day. Open Votes and submit your Killer vote before the reveal. You can update it until the GM locks scores."
      };
      if ($("homeGuide")) { $("homeGuide").hidden = false; $("homeGuide").textContent = guides[day] || guides[1]; }
      var actions = [];
      actions.push({ title: "Read your private file", sub: "Role, secret, and what only you know", tab: "dossier" });
      actions.push({ title: "Open the evidence board", sub: day < 2 ? "Usually empty until Day 2" : "Public facts released so far", tab: "evidence" });
      if ((data.office_hours_left || 0) > 0) actions.push({ title: "Ask the Archivist", sub: data.office_hours_left + " question(s) left today", tab: "ask" });
      actions.push({ title: "Role powers", sub: "Preview safely, then spend if you need to", tab: "abilities" });
      if (day >= 3) actions.push({ title: "Group votes", sub: data.moments_hint || "Day 3 suspects · Day 4 challenge · Day 5 final", tab: "moments" });
      if (day >= 5) actions.push({ title: "Final Killer vote", sub: "Name the Killer and any secrets you can prove", tab: "moments" });
      $("homeActions").innerHTML = actions.map(function(a){
        return '<div class="card action"><div><strong>'+esc(a.title)+'</strong><div class="muted small">'+esc(a.sub)+'</div></div><button class="btn" data-go="'+a.tab+'">Open</button></div>';
      }).join("");
      applyMomentFocus(day);
      $("homeFeed").innerHTML = (data.public_items || []).map(function(i){
        return '<article class="feed-card"><div class="meta">'+esc(i.time||"")+'</div><h3>'+esc(i.title)+'</h3><p>'+formatInline(i.preview||"")+'</p></article>';
      }).join("") || '<div class="card muted">Nothing posted to the group for this day yet. Check again after the GM sends updates.</div>';
    } catch (e) {
      $("homeFeed").innerHTML = '<div class="card error">'+esc(e.message)+'</div>';
    }
  }

  async function loadDossier(){
    $("dossierStructured").innerHTML = skeleton("stack");
    try {
      var d = await api("/api/me/dossier");
      $("dossierTitle").textContent = d.role_name || "Your dossier";
      $("dossierRole").textContent = d.name || "";
      renderDossierCards(d);
    } catch (e) {
      $("dossierStructured").innerHTML = '<div class="card error">' + esc(e.message) + '</div>';
    }
  }

  function renderFilteredEvidence(){
    var filtered = evidenceCache.filter(function(e){
      if (evidenceFilter === "all") return true;
      return String(e.reliability || "").toLowerCase() === evidenceFilter;
    });
    $("evidenceCountBadge").textContent = filtered.length + (filtered.length === 1 ? " ITEM" : " ITEMS");
    if (!filtered.length) {
      $("evidenceList").innerHTML = '<div class="card muted">No evidence matches this filter yet. Check back as the case develops.</div>';
      return;
    }
    $("evidenceList").innerHTML = filtered.map(function(e){
      var rel = String(e.reliability || "").toLowerCase();
      var relPill = rel ? '<span class="pill ' + (rel === "solid" ? "pill-accent" : "pill-neutral") + '">' + esc(e.reliability) + '</span>' : '';
      return '<article class="card evidence-card"><div class="ev-header"><div class="evidence-title"><span class="ev-no">E'+esc(e.no)+'</span> '+esc(e.title)+'</div><div style="display:flex;gap:.35rem;flex-shrink:0"><span class="pill pill-neutral">DAY '+esc(e.day)+'</span>'+relPill+'</div></div><p class="evidence-body">'+formatInline(e.text||"")+'</p></article>';
    }).join("");
  }

  async function loadEvidence(){
    $("evidenceList").innerHTML = skeleton("stack");
    try {
      evidenceCache = await api("/api/public/evidence");
      renderFilteredEvidence();
    } catch (e) {
      $("evidenceCountBadge").textContent = "0 ITEMS";
      $("evidenceList").innerHTML = '<div class="card error">'+esc(e.message)+'</div>';
    }
  }

  async function loadAsk(){
    try {
      var s = await api("/api/me/office-hours");
      var rem = s.remaining || 0;
      var max = s.max || 0;
      $("askLeft").textContent = rem + " of " + max + " questions left today";
      if ($("askQuotaBadge")) $("askQuotaBadge").textContent = rem + " LEFT";
      $("askHistory").innerHTML = (s.history || []).slice().reverse().map(function(h){
        return '<div class="card"><div class="meta">'+esc(h.at||"")+' · '+esc(h.status||"")+'</div><p>'+esc(h.question||"")+'</p>'+(h.answer ? '<p class="muted"><b>Answer:</b> '+esc(h.answer)+'</p>' : '<p class="muted small">Waiting for the Archivist…</p>') + '</div>';
      }).join("") || '<div class="card muted">No questions yet.</div>';
    } catch (e) {
      $("askLeft").textContent = e.message;
    }
  }

  async function sendAsk(){
    $("askStatus").textContent = "Sending…";
    try {
      var r = await api("/api/me/office-hours", { method: "POST", body: JSON.stringify({ question: $("askQ").value }) });
      $("askStatus").textContent = r.message || "Sent.";
      $("askQ").value = "";
      toast("Question sent");
      loadAsk();
    } catch (e) {
      $("askStatus").textContent = e.message;
    }
  }

  async function loadAbilities(){
    $("abilityList").innerHTML = skeleton("stack");
    $("abilityRunner").hidden = true;
    selectedAbility = null;
    try {
      var r = await api("/api/me/abilities");
      var list = r.abilities || [];
      if ($("abilityCountBadge")) $("abilityCountBadge").textContent = list.length + (list.length === 1 ? " POWER" : " POWERS");
      $("abilityList").innerHTML = list.map(function(a){
        return '<div class="ability-row"><div><b>'+esc(a.name)+'</b><small>'+esc(a.blurb||"")+'</small><small>'+(a.used ? "Already used" : ("Limit: " + a.limit))+'</small></div><button class="btn secondary" data-ability="'+esc(a.key)+'" data-name="'+esc(a.name)+'" data-blurb="'+esc(a.blurb||"")+'" '+(a.used?"disabled":"")+'>Select</button></div>';
      }).join("") || '<div class="card muted">This role has no active abilities — your edge is private knowledge.</div>';
    } catch (e) {
      $("abilityList").innerHTML = '<div class="card error">'+esc(e.message)+'</div>';
    }
  }

  function selectAbility(btn){
    selectedAbility = btn.getAttribute("data-ability");
    $("abilityTitle").textContent = btn.getAttribute("data-name");
    $("abilityBlurb").textContent = btn.getAttribute("data-blurb");
    $("abilityArg").value = "";
    $("abilityResult").hidden = true;
    $("abilityRunner").hidden = false;
  }

  async function runAbility(preview){
    if (!selectedAbility) return;
    try {
      var r = await api("/api/me/abilities/use", { method: "POST", body: JSON.stringify({ key: selectedAbility, arg: $("abilityArg").value || null, preview: preview }) });
      var lines = [];
      if (r.reply) lines.push("FOR YOU\n" + r.reply);
      if (r.public) lines.push("PUBLIC (if GM posts)\n" + r.public);
      (r.tips || []).forEach(function(t){ lines.push("TIP TO " + t.name + "\n" + t.message); });
      $("abilityResult").textContent = (preview ? "PREVIEW — not spent\n\n" : "USED\n\n") + lines.join("\n\n");
      $("abilityResult").hidden = false;
      if (!preview) loadAbilities();
      toast(preview ? "Preview ready" : "Ability used");
    } catch (e) {
      $("abilityResult").textContent = e.message;
      $("abilityResult").hidden = false;
    }
  }

  async function loadPlayers(){
    try {
      var r = await api("/api/me/players");
      var opts = (r.players || []).map(function(n){ return '<option value="'+esc(n)+'">'+esc(n)+'</option>'; }).join("");
      $("susA").innerHTML = opts;
      $("susB").innerHTML = opts;
    } catch (e) {
      $("susStatus").textContent = e.message;
    }
  }

  async function loadFinalVote(){
    try {
      var st = await api("/api/me/final-vote");
      var players = await api("/api/me/players");
      var names = players.players || [];
      var opts = '<option value="">Choose the Killer…</option>' + names.map(function(n){
        return '<option value="'+esc(n)+'">'+esc(n)+'</option>';
      }).join("");
      $("finalVote").innerHTML = opts;
      $("finalExposed").innerHTML = names.map(function(n){
        return '<option value="'+esc(n)+'">'+esc(n)+'</option>';
      }).join("");
      if (st.needs_lookout_path) $("lookoutPathWrap").hidden = false;
      else $("lookoutPathWrap").hidden = true;
      $("finalBonusText").textContent = st.bonus_text ? ("Scenario bonus: " + st.bonus_text) : "";
      var sub = st.submission || {};
      if (sub.vote) $("finalVote").value = sub.vote;
      if (sub.exposed && sub.exposed.length) {
        Array.prototype.forEach.call($("finalExposed").options, function(o){
          o.selected = sub.exposed.indexOf(o.value) >= 0;
        });
      }
      $("finalBonus").checked = !!sub.mentions_bonus;
      $("finalRumour").checked = !!sub.rumour_influenced;
      $("finalPlant").checked = !!sub.treated_plant_as_real;
      if (sub.lookout_path) $("finalLookoutPath").value = sub.lookout_path;
      $("finalStatus").textContent = st.submitted
        ? ("Saved — currently voting for " + (sub.vote || "—") + ". You can update until scores are locked.")
        : ("Majority needs " + (st.majority || "?") + " of " + (st.voters || "?") + " votes.");
    } catch (e) {
      if ($("finalStatus")) $("finalStatus").textContent = e.message;
    }
  }

  async function submitFinalVote(){
    $("finalStatus").textContent = "Saving…";
    try {
      var exposed = Array.prototype.filter.call($("finalExposed").selectedOptions, function(){return true;}).map(function(o){ return o.value; });
      var payload = {
        vote: $("finalVote").value,
        exposed: exposed,
        mentions_bonus: $("finalBonus").checked,
        rumour_influenced: $("finalRumour").checked,
        treated_plant_as_real: $("finalPlant").checked,
        lookout_path: $("lookoutPathWrap").hidden ? null : ($("finalLookoutPath").value || null)
      };
      var r = await api("/api/me/final-vote", { method: "POST", body: JSON.stringify(payload) });
      $("finalStatus").textContent = r.message || "Saved.";
      toast("Final vote saved");
      loadFinalVote();
    } catch (e) {
      $("finalStatus").textContent = e.message;
    }
  }

  async function submitSuspects(){
    $("susStatus").textContent = "Submitting…";
    try {
      var r = await api("/api/me/suspects", { method: "POST", body: JSON.stringify({ suspect_a: $("susA").value, suspect_b: $("susB").value }) });
      $("susStatus").textContent = r.message || "Recorded.";
      toast("Suspects submitted");
    } catch (e) {
      $("susStatus").textContent = e.message;
    }
  }

  async function submitChallenge(){
    $("chStatus").textContent = "Submitting…";
    try {
      var r = await api("/api/me/challenge", { method: "POST", body: JSON.stringify({ evidence_no: Number($("chNo").value) }) });
      $("chStatus").textContent = r.message || "Recorded.";
      toast("Challenge submitted");
    } catch (e) {
      $("chStatus").textContent = e.message;
    }
  }

  function bind(){
    $("btnJoin").addEventListener("click", join);
    $("btnLogout").addEventListener("click", logout);
    document.querySelectorAll(".tab").forEach(function(b){
      b.addEventListener("click", function(){ tab(b.getAttribute("data-tab")); });
    });
    $("homeActions").addEventListener("click", function(e){
      var b = e.target.closest("[data-go]");
      if (b) tab(b.getAttribute("data-go"));
    });
    document.querySelectorAll("[data-ev-filter]").forEach(function(btn){
      btn.addEventListener("click", function(){
        evidenceFilter = btn.getAttribute("data-ev-filter") || "all";
        document.querySelectorAll("[data-ev-filter]").forEach(function(x){ x.classList.toggle("active", x === btn); });
        renderFilteredEvidence();
      });
    });
    $("btnSuspects").addEventListener("click", submitSuspects);
    $("btnChallenge").addEventListener("click", submitChallenge);
    if ($("btnFinalVote")) $("btnFinalVote").addEventListener("click", submitFinalVote);
    $("btnAsk").addEventListener("click", sendAsk);
    $("abilityList").addEventListener("click", function(e){
      var b = e.target.closest("[data-ability]");
      if (b && !b.disabled) selectAbility(b);
    });
    $("btnPreviewAbility").addEventListener("click", function(){ runAbility(true); });
    $("btnUseAbility").addEventListener("click", function(){ runAbility(false); });
  }

  async function init(){
    bind();
    var filled = prefillFromQuery();
    if (await consumeMagic()) {
      try { await bootApp(); return; } catch (e) { logout(); showJoin(e.message); return; }
    }
    if (token) {
      try { await bootApp(); return; }
      catch (e) { logout(); return; }
    }
    showJoin();
    if (filled) {
      try { await join(); } catch (e) {}
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
