(function(){
  var TOKEN_KEY = "lockin_player_token";
  var token = localStorage.getItem(TOKEN_KEY) || "";
  var selectedAbility = null;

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
      var total = data.total_days || 5;
      $("homeDay").textContent = "Day " + (data.current_day || 1) + " of " + total;
      $("homeSub").textContent = (data.case_name || "") + (data.date ? " · " + data.date : "");
      var actions = [];
      actions.push({ title: "Review your private dossier", sub: "Role, secret, and what only you know", tab: "dossier" });
      actions.push({ title: "Open the evidence board", sub: "Public facts the group shares", tab: "evidence" });
      if ((data.office_hours_left || 0) > 0) {
        actions.push({ title: "Ask the Archivist", sub: data.office_hours_left + " question(s) left today", tab: "ask" });
      }
      actions.push({ title: "Role abilities", sub: "Preview or spend a power", tab: "abilities" });
      actions.push({ title: "Group moments", sub: data.moments_hint || "Day 3 suspects · Day 4 challenge", tab: "moments" });
      $("homeActions").innerHTML = actions.map(function(a){
        return '<div class="card action"><div><strong>'+esc(a.title)+'</strong><div class="muted small">'+esc(a.sub)+'</div></div>'+
          '<button class="btn" data-go="'+a.tab+'">Open</button></div>';
      }).join("");
      $("homeFeed").innerHTML = (data.public_items || []).map(function(i){
        return '<article class="feed-card"><div class="meta">'+esc(i.time||"")+'</div><h3>'+esc(i.title)+'</h3><p>'+esc(i.preview||"")+'</p></article>';
      }).join("") || '<p class="muted">No public updates for this day yet.</p>';
    } catch (e) {
      $("homeFeed").innerHTML = '<p class="error">'+esc(e.message)+'</p>';
    }
  }

  async function loadDossier(){
    $("dossierBody").textContent = "Loading…";
    try {
      var d = await api("/api/me/dossier");
      $("dossierTitle").textContent = d.role_name || "Your dossier";
      $("dossierRole").textContent = d.name || "";
      $("dossierBody").textContent = d.text || "";
    } catch (e) {
      $("dossierBody").textContent = e.message;
    }
  }

  async function loadEvidence(){
    $("evidenceList").innerHTML = '<p class="muted">Loading…</p>';
    try {
      var list = await api("/api/public/evidence");
      $("evidenceList").innerHTML = list.map(function(e){
        return '<details class="card"><summary><strong>E'+e.no+' · '+esc(e.title)+'</strong> <span class="muted small">'+(e.reliability?esc(e.reliability)+' · ':'')+'Day '+e.day+'</span></summary>'+
          '<p style="margin:.6rem 0 0;line-height:1.45">'+esc(e.text||"")+'</p></details>';
      }).join("") || '<p class="muted">No evidence has been released for today yet. Check back as the case develops.</p>';
    } catch (e) {
      $("evidenceList").innerHTML = '<p class="error">'+esc(e.message)+'</p>';
    }
  }

  async function loadAsk(){
    try {
      var s = await api("/api/me/office-hours");
      $("askLeft").textContent = s.remaining + " of " + s.max + " questions left today";
      $("askHistory").innerHTML = (s.history || []).slice().reverse().map(function(h){
        return '<div class="card"><div class="meta">'+esc(h.at||"")+' · '+esc(h.status||"")+'</div><p>'+esc(h.question||"")+'</p>'+
          (h.answer ? '<p class="muted">'+esc(h.answer)+'</p>' : '') + '</div>';
      }).join("") || '<p class="muted">No questions yet.</p>';
    } catch (e) {
      $("askLeft").textContent = e.message;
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
    $("abilityList").innerHTML = '<p class="muted">Loading…</p>';
    $("abilityRunner").hidden = true;
    selectedAbility = null;
    try {
      var r = await api("/api/me/abilities");
      $("abilityList").innerHTML = (r.abilities || []).map(function(a){
        return '<div class="ability-row"><div><b>'+esc(a.name)+'</b><small>'+esc(a.blurb||"")+'</small>'+
          '<small>'+(a.used ? "Already used" : ("Limit: " + a.limit))+'</small></div>'+
          '<button class="btn secondary" data-ability="'+esc(a.key)+'" data-name="'+esc(a.name)+'" data-blurb="'+esc(a.blurb||"")+'" '+(a.used?"disabled":"")+'>Select</button></div>';
      }).join("") || '<p class="muted">This role has no active abilities — your edge is private knowledge.</p>';
    } catch (e) {
      $("abilityList").innerHTML = '<p class="error">'+esc(e.message)+'</p>';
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
      var r = await api("/api/me/abilities/use", {
        method: "POST",
        body: JSON.stringify({ key: selectedAbility, arg: $("abilityArg").value || null, preview: preview })
      });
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
      catch (e) { logout(); }
    }
    showJoin();
    if (filled) {
      try { await join(); } catch (e) {}
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
