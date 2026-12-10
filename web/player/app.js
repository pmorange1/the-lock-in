(function(){
  var TOKEN_KEY = "lockin_player_token";
  var token = localStorage.getItem(TOKEN_KEY) || "";
  var me = null;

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

  function showJoin(err){
    $("view-join").hidden = false;
    $("view-app").hidden = true;
    if (err) { $("joinErr").hidden = false; $("joinErr").textContent = err; }
  }
  function showApp(){
    $("view-join").hidden = true;
    $("view-app").hidden = false;
  }

  function tab(name){
    ["home","dossier","evidence","moments"].forEach(function(t){
      $( "tab-" + t).hidden = t !== name;
      document.querySelector('.tab[data-tab="'+t+'"]').classList.toggle("active", t === name);
    });
    if (name === "dossier") loadDossier();
    if (name === "evidence") loadEvidence();
    if (name === "moments") loadPlayers();
    if (name === "home") loadHome();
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
      me = res;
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
    me = null;
    showJoin();
  }

  async function bootApp(){
    me = await api("/api/me");
    $("caseLabel").textContent = me.case_name || "CASE";
    $("whoLabel").textContent = me.name + (me.is_archivist ? " · Archivist" : "");
    showApp();
    tab("home");
  }

  async function loadHome(){
    try {
      var data = await api("/api/public/today");
      $("homeDay").textContent = "Day " + (data.current_day || 1) + " of 5";
      $("homeSub").textContent = (data.case_name || "") + (data.date ? " · " + data.date : "");
      var actions = [];
      actions.push({ title: "Review your private dossier", sub: "Role, secret, and what only you know", tab: "dossier" });
      actions.push({ title: "Open the evidence board", sub: "Public facts the group shares", tab: "evidence" });
      actions.push({ title: "Group moments", sub: "Day 3 suspects · Day 4 challenge", tab: "moments" });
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
        return '<details class="card"><summary><strong>E'+e.no+' · '+esc(e.title)+'</strong> <span class="muted small">'+esc(e.reliability||"")+' · Day '+e.day+'</span></summary>'+
          '<p style="margin:.6rem 0 0;line-height:1.45">'+esc(e.text||"")+'</p></details>';
      }).join("") || '<p class="muted">No evidence published yet.</p>';
    } catch (e) {
      $("evidenceList").innerHTML = '<p class="error">'+esc(e.message)+'</p>';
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

  function esc(s){
    return String(s == null ? "" : s)
      .split("&").join("&"+"amp;")
      .split("<").join("&"+"lt;")
      .split(">").join("&"+"gt;")
      .split('"').join("&"+"quot;");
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
  }

  async function init(){
    bind();
    if (!token) { showJoin(); return; }
    try { await bootApp(); }
    catch (e) { logout(); showJoin(e.message); }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
