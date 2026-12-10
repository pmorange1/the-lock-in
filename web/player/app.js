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
  function esc(s){
    return String(s == null ? "" : s)
      .split("&").join("&"+"amp;")
      .split("<").join("&"+"lt;")
      .split(">").join("&"+"gt;")
      .split('"').join("&"+"quot;");
  }

  function formatInline(raw){
    var s = esc(raw);
    s = s.replace(/\b(\d{2}:\d{2}(?:[–-]\d{2}:\d{2})?)\b/g, '<span class="time-chip">$1</span>');
    s = s.replace(/(#[A-Z0-9]{1,4}\b)/g, '<span class="id-chip">$1</span>');
    return s;
  }

  function stripBullet(line){
    return line.replace(/^[•\-\*]\s*/, "").trim();
  }

  function parseDossierText(raw){
    var text = String(raw || "").trim();
    var out = {
      roleHeader: "",
      lockId: "",
      lockNote: "",
      oneLine: "",
      objective: "",
      knows: [],
      did: [],
      secret: [],
      abilities: [],
      archivistNote: "",
      scoring: [],
      rawFallback: text
    };
    if (!text) return out;

    var blocks = text.split(/\n{2,}/);
    blocks.forEach(function(block){
      var b = block.trim();
      if (!b) return;

      if (b.indexOf("*YOUR SECRET ROLE:*") === 0 || b.indexOf("*YOUR PRIVATE SMART-LOCK ID:*") !== -1) {
        b.split("\n").forEach(function(line){
          if (line.indexOf("*YOUR SECRET ROLE:*") === 0) {
            out.roleHeader = line.replace("*YOUR SECRET ROLE:*", "").trim();
          } else if (line.indexOf("*YOUR PRIVATE SMART-LOCK ID:*") === 0) {
            var rest = line.replace("*YOUR PRIVATE SMART-LOCK ID:*", "").trim();
            var m = rest.match(/^([^\s(]+)\s*(?:\*\(([^)]+)\)\*)?/);
            if (m) {
              out.lockId = m[1];
              out.lockNote = m[2] || "Keep private unless you choose to reveal it";
            } else {
              out.lockId = rest;
            }
          }
        });
      } else if (b.indexOf("*IN ONE LINE:*") === 0 || b.indexOf("*WHAT YOU WANT:*") !== -1) {
        b.split("\n").forEach(function(line){
          if (line.indexOf("*IN ONE LINE:*") === 0) {
            out.oneLine = line.replace("*IN ONE LINE:*", "").trim();
          } else if (line.indexOf("*WHAT YOU WANT:*") === 0) {
            out.objective = line.replace("*WHAT YOU WANT:*", "").trim();
          }
        });
      } else if (b.indexOf("*WHAT YOU KNOW:*") === 0) {
        out.knows = b.split("\n").slice(1).map(stripBullet).filter(Boolean);
      } else if (b.indexOf("*WHAT YOU DID:*") === 0) {
        out.did = b.split("\n").slice(1).map(stripBullet).filter(Boolean);
      } else if (b.indexOf("*YOUR SECRET:*") === 0) {
        out.secret = b.split("\n").slice(1).map(stripBullet).filter(Boolean);
      } else if (b.indexOf("*YOUR ABILITIES:*") === 0) {
        out.abilities = b.split("\n").slice(1).map(stripBullet).filter(Boolean);
      } else if (b.indexOf("*HOW YOU SCORE:*") === 0) {
        var scoreBody = b.replace("*HOW YOU SCORE:*", "").trim();
        out.scoring = scoreBody.split("|").map(function(part){
          var p = part.trim().replace(/\.$/, "");
          var m = p.match(/^(\+\d+)\s+(.+)$/);
          return m ? { pts: m[1], desc: m[2] } : { pts: "PTS", desc: p };
        }).filter(function(x){ return x.desc; });
      } else if (b.indexOf("the Archivist") !== -1 || b.indexOf("Treat their word") !== -1) {
        out.archivistNote = b;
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
      oneLine: src.oneline || "",
      objective: src.objective || "",
      knows: src.knows || [],
      did: src.did || [],
      secret: src.secret || [],
      abilities: src.abilities || [],
      archivistNote: src.archivistNote || src.archivist_note || "",
      scoring: (src.scoring || []).map(function(x){ return { pts: x.pts, desc: x.label || x.desc }; }),
      rawFallback: d.text || ""
    } : parseDossierText(d.text);

    var isKiller = !!(src ? src.is_killer : /KILLER/i.test(parsed.roleHeader || d.role_name || ""));
    var catMatch = parsed.roleHeader.match(/\(([^)]+)\)/);
    var category = isKiller ? "KILLER" : ((src && src.category) || (catMatch ? catMatch[1] : "")).toUpperCase();

    var badge = $("dossierCategoryBadge");
    if (category) {
      badge.textContent = category;
      badge.className = "pill " + (isKiller ? "pill-danger" : "pill-neutral");
      badge.hidden = false;
    } else {
      badge.hidden = true;
    }

    if (!parsed.objective && !parsed.did.length && !parsed.knows.length) {
      $("dossierStructured").innerHTML = '<div class="body-block">' + esc(d.text || "") + '</div>';
      return;
    }

    var html = [];

    html.push(
      '<section class="card dossier-hero ' + (isKiller ? 'is-killer' : '') + '">' +
        (parsed.lockId
          ? '<div class="lock-strip">' +
              '<div><div class="eyebrow">PRIVATE SMART-LOCK ID</div><div class="muted small">' + esc(parsed.lockNote) + '</div></div>' +
              '<div class="lock-id-box">' + esc(parsed.lockId) + '</div>' +
            '</div>'
          : '') +
        (parsed.oneLine ? '<p class="dossier-hook">' + formatInline(parsed.oneLine) + '</p>' : '') +
        (parsed.objective
          ? '<div class="objective-box">' +
              '<div class="eyebrow red">YOUR OBJECTIVE</div>' +
              '<div class="objective-text">' + formatInline(parsed.objective) + '</div>' +
            '</div>'
          : '') +
      '</section>'
    );

    if (parsed.secret.length) {
      html.push(
        '<section class="card secret-card" id="secretBox" data-revealed="0">' +
          '<div class="row-between">' +
            '<div><div class="eyebrow red">YOUR SECRET</div><h2 class="card-title">Personal Liability</h2></div>' +
            '<button type="button" class="btn ghost small-btn" id="btnToggleSecret">Reveal</button>' +
          '</div>' +
          '<div id="secretMask" class="secret-mask">Hidden to prevent table peeking. Tap <strong>Reveal</strong> to view.</div>' +
          '<ul id="secretContent" class="dossier-list" hidden>' +
            parsed.secret.map(function(item){ return '<li>' + formatInline(item) + '</li>'; }).join("") +
          '</ul>' +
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
          '<ul class="dossier-list">' +
            parsed.abilities.map(function(item){ return '<li>' + formatInline(item) + '</li>'; }).join("") +
          '</ul>' +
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
      html.push(
        '<div class="archivist-note">' +
          '<strong>Archivist Caution:</strong> ' + esc(parsed.archivistNote) +
        '</div>'
      );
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
    if (abBtn) {
      abBtn.addEventListener("click", function(){ tab("abilities"); });
    }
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
  function tab(name){
    TABS.forEach(function(t){
      $("tab-" + t).hidden = t !== name;
      var b = document.querySelector('.tab[data-tab="'+t+'"]');
      if (b) b.classList.toggle("active", t === name);
    });
    if (name === "dossier") loadDossier();
    if (name === "evidence") loadEvidence();
    if (name === "moments") loadPlayers();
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
      if (!res || !res.token) throw new Error("Invalid magic link response");
      token = res.token;
      localStorage.setItem(TOKEN_KEY, token);
      history.replaceState({}, "", "/player");
      return true;
    } catch (e) {
      token = "";
      localStorage.removeItem(TOKEN_KEY);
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
      if (!res || !res.token) throw new Error("Missing session token");
      token = res.token;
      localStorage.setItem(TOKEN_KEY, token);
      history.replaceState({}, "", "/player");
      await bootApp();
      var who = (res.player && res.player.name) || $("joinName").value.trim();
      if (who) toast("Welcome, " + who);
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
    $("caseLabel").textContent = me.case_name || "CASE";
    $("whoLabel").textContent = me.name + (me.is_archivist ? " · Archivist" : "");
    showApp();
    tab("home");
  }

  async function loadHome(){
    try {
      var data = await api("/api/public/today");
      var dayNum = data.current_day || 1;
      var total = data.total_days || 5;
      $("homeDay").textContent = "Day " + dayNum + " of " + total;
      $("homeDayBadge").textContent = "DAY " + dayNum + "/" + total;
      $("homeSub").textContent = (data.case_name || "") + (data.date ? " · " + data.date : "");
      var actions = [];
      actions.push({ tag: "PRIVATE", title: "Review your dossier", sub: "Role, objective, secret & timeline", tab: "dossier" });
      actions.push({ tag: "SHARED", title: "Evidence board", sub: "Public facts the group shares", tab: "evidence" });
      if ((data.office_hours_left || 0) > 0) {
        actions.push({ tag: "INTEL", title: "Ask the Archivist", sub: data.office_hours_left + " question(s) left today", tab: "ask" });
      }
      actions.push({ tag: "POWER", title: "Role abilities", sub: "Preview or spend a power", tab: "abilities" });
      actions.push({ tag: "VOTE", title: "Group moments", sub: data.moments_hint || "Day 3 suspects · Day 4 challenge", tab: "moments" });
      $("homeActions").innerHTML = actions.map(function(a){
        return '<div class="card action" data-go="'+a.tab+'">' +
          '<div><span class="pill pill-neutral" style="margin-bottom:.3rem">'+esc(a.tag)+'</span>' +
          '<div><strong>'+esc(a.title)+'</strong></div><div class="muted small">'+esc(a.sub)+'</div></div>' +
          '<span class="action-arrow">→</span></div>';
      }).join("");
      $("homeFeed").innerHTML = (data.public_items || []).map(function(i){
        return '<article class="feed-card">' +
          '<div class="row-between"><span class="pill pill-neutral">DISPATCH</span><span class="meta">'+esc(i.time||"")+'</span></div>' +
          '<h3>'+esc(i.title)+'</h3><p>'+formatInline(i.preview||"")+'</p></article>';
      }).join("") || '<div class="card muted">No public updates for this day yet.</div>';
    } catch (e) {
      $("homeFeed").innerHTML = '<div class="card error">'+esc(e.message)+'</div>';
    }
  }

  async function loadDossier(){
    $("dossierStructured").innerHTML = '<div class="card muted">Loading file…</div>';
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
      var relPill = rel
        ? '<span class="pill ' + (rel === "solid" ? "pill-accent" : "pill-neutral") + '">' + esc(e.reliability) + '</span>'
        : '';
      return '<article class="card evidence-card">' +
        '<div class="ev-header">' +
          '<div class="evidence-title"><span class="ev-no">E'+esc(e.no)+'</span> '+esc(e.title)+'</div>' +
          '<div style="display:flex;gap:.35rem;flex-shrink:0"><span class="pill pill-neutral">DAY '+esc(e.day)+'</span>'+relPill+'</div>' +
        '</div>' +
        '<p class="evidence-body">'+formatInline(e.text||"")+'</p>' +
      '</article>';
    }).join("");
  }

  async function loadEvidence(){
    $("evidenceList").innerHTML = '<div class="card muted">Loading…</div>';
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
      $("askQuotaBadge").textContent = rem + "/" + max + " LEFT";
      $("askQuotaBadge").className = "pill " + (rem > 0 ? "pill-accent" : "pill-neutral");
      $("askHistory").innerHTML = (s.history || []).slice().reverse().map(function(h){
        var st = String(h.status || "logged");
        return '<div class="card">' +
          '<div class="row-between"><span class="meta">'+esc(h.at||"")+'</span><span class="pill pill-neutral">'+esc(st)+'</span></div>' +
          '<p style="margin:.45rem 0 0;font-weight:500">'+esc(h.question||"")+'</p>' +
          (h.answer ? '<div class="answer-box"><div class="eyebrow" style="margin-bottom:.2rem">ARCHIVIST REPLY</div>'+formatInline(h.answer)+'</div>' : '') +
        '</div>';
      }).join("") || '<div class="card muted">No questions yet.</div>';
    } catch (e) {
      $("askLeft").textContent = e.message;
      $("askQuotaBadge").textContent = "—";
    }
  }

  async function sendAsk(){
    $("askStatus").textContent = "Sending…";
    try {
      var r = await api("/api/me/office-hours", {
        method: "POST",
        body: JSON.stringify({ question: $("askQ").value })
      });
      $("askStatus").textContent = r.message || "Sent.";
      $("askQ").value = "";
      toast("Question sent");
      loadAsk();
    } catch (e) {
      $("askStatus").textContent = e.message;
    }
  }

  async function loadAbilities(){
    $("abilityList").innerHTML = '<div class="card muted">Loading…</div>';
    $("abilityRunner").hidden = true;
    selectedAbility = null;
    try {
      var r = await api("/api/me/abilities");
      var list = r.abilities || [];
      var avail = list.filter(function(a){ return !a.used; }).length;
      $("abilityCountBadge").textContent = avail + " OF " + list.length + " READY";
      $("abilityList").innerHTML = list.map(function(a){
        return '<div class="ability-row '+(a.used?'is-used':'')+'">' +
          '<div>' +
            '<div class="row-between" style="justify-content:flex-start;gap:.45rem;flex-wrap:wrap">' +
              '<b>'+esc(a.name)+'</b>' +
              '<span class="pill '+(a.used?'pill-neutral':'pill-accent')+'">'+(a.used ? "Used" : ("Limit: " + a.limit))+'</span>' +
            '</div>' +
            '<small>'+esc(a.blurb||"")+'</small>' +
          '</div>' +
          '<button class="btn secondary small-btn" data-ability="'+esc(a.key)+'" data-name="'+esc(a.name)+'" data-blurb="'+esc(a.blurb||"")+'" '+(a.used?"disabled":"")+'>Select</button>' +
        '</div>';
      }).join("") || '<div class="card muted">This role has no active abilities — your edge is private knowledge.</div>';
    } catch (e) {
      $("abilityCountBadge").textContent = "0 POWERS";
      $("abilityList").innerHTML = '<div class="card error">'+esc(e.message)+'</div>';
    }
  }

  function selectAbility(btn){
    selectedAbility = btn.getAttribute("data-ability");
    $("abilityTitle").textContent = btn.getAttribute("data-name");
    $("abilityBlurb").textContent = btn.getAttribute("data-blurb");
    $("abilityArg").value = "";
    $("abilityResult").hidden = true;
    $("abilityResult").innerHTML = "";
    $("abilityRunner").hidden = false;
    $("abilityRunner").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  async function runAbility(preview){
    if (!selectedAbility) return;
    try {
      var r = await api("/api/me/abilities/use", {
        method: "POST",
        body: JSON.stringify({ key: selectedAbility, arg: $("abilityArg").value || null, preview: preview })
      });
      var blocks = [];
      if (r.reply) {
        blocks.push('<div class="result-block"><div class="eyebrow red">FOR YOU</div><div class="result-body">' + formatInline(r.reply) + '</div></div>');
      }
      if (r.public) {
        blocks.push('<div class="result-block"><div class="eyebrow">PUBLIC (IF GM POSTS)</div><div class="result-body">' + formatInline(r.public) + '</div></div>');
      }
      (r.tips || []).forEach(function(t){
        blocks.push('<div class="result-block"><div class="eyebrow">TIP TO ' + esc(t.name) + '</div><div class="result-body">' + formatInline(t.message) + '</div></div>');
      });
      var headerPill = preview
        ? '<span class="pill pill-accent">PREVIEW · NOT SPENT</span>'
        : '<span class="pill pill-danger">SPENT &amp; RECORDED</span>';
      $("abilityResult").innerHTML =
        '<div class="row-between" style="margin-bottom:.45rem"><span class="eyebrow">OUTCOME</span>' + headerPill + '</div>' +
        (blocks.join("") || '<div class="muted small">No additional output returned.</div>');
      $("abilityResult").hidden = false;
      if (!preview) loadAbilities();
      toast(preview ? "Preview ready" : "Ability used");
    } catch (e) {
      $("abilityResult").innerHTML = '<div class="error" style="margin-top:0">' + esc(e.message) + '</div>';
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

  async function submitSuspects(){
    $("susStatus").textContent = "Submitting…";
    try {
      var r = await api("/api/me/suspects", {
        method: "POST",
        body: JSON.stringify({ suspect_a: $("susA").value, suspect_b: $("susB").value })
      });
      $("susStatus").textContent = r.message || "Recorded.";
      toast("Suspects submitted");
    } catch (e) {
      $("susStatus").textContent = e.message;
    }
  }

  async function submitChallenge(){
    $("chStatus").textContent = "Submitting…";
    try {
      var r = await api("/api/me/challenge", {
        method: "POST",
        body: JSON.stringify({ evidence_no: Number($("chNo").value) })
      });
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
        document.querySelectorAll("[data-ev-filter]").forEach(function(x){
          x.classList.toggle("active", x === btn);
        });
        renderFilteredEvidence();
      });
    });
    $("btnSuspects").addEventListener("click", submitSuspects);
    $("btnChallenge").addEventListener("click", submitChallenge);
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
