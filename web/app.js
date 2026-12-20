(function(){
"use strict";
var DATA=null, cases=[], currentDay=1, selectedAbility=null, selectedPlayer="", sent={}, released={};
var OWNER_GAMES = [];
var ACTIVE_GAME = null;
var ACTIVE_GAME_READY = Promise.resolve(null);
var houseChatTimer = null;
var houseChatLoading = false;
var houseChatFirstLoad = true;
try{JSON.parse(localStorage.getItem("lockin_sent")||"[]").forEach(function(x){sent[x]=1;});}catch(e){}
var $=function(id){return document.getElementById(id);};
function esc(v){return String(v==null?"":v).split("&").join("&"+"amp;").split("<").join("&"+"lt;").split(">").join("&"+"gt;").split('"').join("&"+"quot;").split("'").join("&#39;");}
function toast(msg){var n=$("notice");if(!n)return;n.textContent=msg;n.hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(function(){n.hidden=true;},2800);}
async function api(path,opts){
  opts=opts||{};
  var headers=Object.assign({"Content-Type":"application/json"},opts.headers||{});
  var r=await fetch(path,Object.assign({},opts,{headers:headers}));
  var j;try{j=await r.json();}catch(e){j={detail:"Bad response"};}
  if (!r.ok) {
    var detail = j.detail || j.message || ("Error " + r.status);
    throw new Error(
      typeof detail === "string" ? detail : JSON.stringify(detail)
    );
  }
    return j;
}

async function loadOwnerGames() {
  var result = await api("/api/gm/active-game");

  ACTIVE_GAME = result && result.game ? result : null;

  return ACTIVE_GAME;
}
function view(name){
  document.querySelectorAll(".view").forEach(function(v){
    v.hidden = true;
  });

  var el = $("view-" + name);
  if (el) el.hidden = false;

  document.querySelectorAll(".nav-item,.bottom-nav button").forEach(function(b){
    b.classList.toggle("active", b.dataset.view === name);
  });

  if (name !== "communications") {
    stopHouseChatPolling();
  }

  if (name === "journey") renderJourney();

  if (name === "communications") {
    showCommunicationsTab("house");
  }

  if (name === "players") loadPlayerAccounts();

  if (window.GMTools && typeof window.GMTools.onView === "function") window.GMTools.onView(name);

  if (name === "setup") {
    try { loadInvites(); } catch(e) {}
    try { loadRoster(); } catch(e) {}
  }
}

function players(){return (DATA&&DATA.players)||[];}
function itemsForDay(d){var date=(DATA.dates||[])[d-1];return (DATA.items||[]).filter(function(x){return x.date===date;}).sort(function(a,b){return (a.time||"").localeCompare(b.time||"");});}
function itemCard(i){
  var dynamic=!!i.dynamic;
  var done=!!(sent[i.id]||i.sent||released[i.id]);
  var isDm=i.target_type==="dm";
  var who=isDm?("Private → "+esc(i.recipient||"player")):"Group · everyone";
  var dest=isDm?("Posts to <b>"+esc(i.recipient||"")+"</b> only (For you feed)"):"Posts to every player's Today feed";
  var html="<article class=\"message-card"+(done?" is-posted":"")+"\">";
  html+="<div class=\"msg-top\"><span class=\"msg-who\">"+who+"</span><span class=\"msg-time\">"+esc(i.time||"")+"</span></div>";
  html+="<h3 class=\"msg-title\">"+esc(i.title||"Message")+"</h3>";
  var plain=(i.body||"").replace(/\*/g,"").replace(/_/g,"").trim();
  var ttl=(i.title||"").replace(/\*/g,"").replace(/_/g,"").trim();
  if(ttl&&plain.toLowerCase().indexOf(ttl.toLowerCase())===0)plain=plain.slice(ttl.length).replace(/^[\s:—–-]+/,"");
  html+="<p class=\"msg-body\">"+esc(plain.length>220?plain.slice(0,217).replace(/\s+\S*$/,"")+"…":plain)+"</p>";
  html+="<p class=\"msg-dest muted small\">"+dest+"</p>";
  html+="<div class=\"button-row\">";
  if(dynamic){
    html+="<span class=\"muted small\">Automatic release · filled at send time</span>";
  }else{
    html+="<button class=\"btn\" data-post=\""+esc(i.id)+"\" "+(done?"disabled":"")+">"+(done?"✓ Posted":"Post to app")+"</button>";
  }
  html+="<button class=\"btn secondary\" data-copy=\""+esc(i.id)+"\">Copy</button></div></article>";
  return html;
}
function renderToday(){
if(!DATA)return;
var max=(DATA.dates||[]).length||5;
currentDay=Math.max(1,Math.min(currentDay,max||1));if($("dayTitle"))$("dayTitle").textContent="Day "+currentDay+" of 5";if($("caseSub"))$("caseSub").textContent=DATA.case_name||"";if($("bannerTitle"))$("bannerTitle").textContent=DATA.case_name||"No active case";if($("bannerMeta"))$("bannerMeta").textContent=(DATA.total||"?")+" players · "+(DATA.archivist_variant||"Archivist agenda");if($("dateLabel"))$("dateLabel").textContent=(DATA.dates||[])[currentDay-1]||"";if($("sideMeta"))$("sideMeta").textContent=(DATA.case_id||"No case")+" · "+(DATA.archivist_name||"Archivist");if($("motiveLine"))$("motiveLine").textContent=DATA.motive_short?"Motive: "+DATA.motive_short:"";
if($("dayPills"))$("dayPills").innerHTML=[1,2,3,4,5].map(function(n){return '<button class="day-pill '+(n===currentDay?'active':'')+'" data-day="'+n+'" '+(n>max?'disabled':'')+'>DAY '+n+'</button>';}).join("");
var all=itemsForDay(currentDay),due=all.filter(function(i){return !(sent[i.id]||i.sent||released[i.id]);}),done=all.filter(function(i){return sent[i.id]||i.sent||released[i.id];});if($("dueCount"))$("dueCount").textContent=due.length;if($("dueList"))$("dueList").innerHTML=due.length?due.map(itemCard).join(""):'<p class="empty">Nothing due for this day.</p>';if($("sentSummary"))$("sentSummary").textContent="Already posted ("+done.length+")";if($("sentList"))$("sentList").innerHTML=done.map(itemCard).join("")||'<p class="muted small">None.</p>';
var next=[];for(var d=currentDay+1;d<=max;d++)next=next.concat(itemsForDay(d).slice(0,2));if($("upNextList"))$("upNextList").innerHTML=next.slice(0,7).map(function(i){return '<div class="up-row" data-open="'+esc(i.id)+'"><b>'+esc(i.time||"")+'</b><span>'+esc(i.title||"Scheduled message")+'</span></div>';}).join("")||'<p class="muted small">End of schedule.</p>';
}
function renderDashboardStats() {
  var dueHost = $("dueList");
  var postedHost = $("sentList");
  if ($("dashDue")) {
    $("dashDue").textContent = String(dueHost ? dueHost.querySelectorAll(".message-card").length : 0);
  }
  if ($("dashPosted")) {
    $("dashPosted").textContent = String(postedHost ? postedHost.querySelectorAll(".message-card").length : 0);
  }
  if ($("dashPlayers")) {
    $("dashPlayers").textContent = String(players().length || (DATA && DATA.total) || 0);
  }
}
async function loadDashboardActivity(){
  var host=$("activityList")||$("dashboardActivity");
  if(!host) return;
  host.innerHTML='<p class="muted small">No player activity yet.</p>';
}
function prettyDate(d){var x=new Date(String(d)+'T12:00:00');return isNaN(x)?String(d||''):x.toLocaleDateString('en-GB',{weekday:'short',day:'numeric',month:'short'});}
function renderJourney(){if(!$("journeyList"))return;var html="";(DATA&&DATA.dates||[]).forEach(function(date,i){var items=itemsForDay(i+1);html+='<div class="journey-day"><div class="journey-day-head"><span>DAY '+(i+1)+'</span><b>'+esc(prettyDate(date))+'</b><small>'+items.length+' items</small></div>'+(items.map(itemCard).join("")||'<p class="muted small">No messages.</p>')+'</div>';});$("journeyList").innerHTML=html||'<p class="empty">Start a case to build the schedule.</p>';}
function setPlayerSelects(){}
function openMessage(id){
  var i=findItem(id); if(!i) return;
  if($("msgModalTitle"))$("msgModalTitle").textContent=i.title||"Message";
  if($("msgModalBody"))$("msgModalBody").textContent=i.body||"";
  if($("msgModal"))$("msgModal").hidden=false;
}
function findItem(id){return (DATA.items||[]).find(function(i){return i.id===id;});}
function handleItems(e){
  var t=e.target.closest("[data-open],[data-copy],[data-sent],[data-post],[data-oh-send],[data-roster-remove],[data-copy-link]");
  if(!t)return;
  if(t.dataset.ohSend!==undefined){return;}
  if(t.dataset.post!==undefined){
    var pid=t.dataset.post;
    if(!pid){ toast("Missing message id"); return; }
    if(released[pid]||sent[pid]){ toast("Already posted."); renderToday(); return; }
    t.disabled=true;
    api("/api/gm/active-game/schedule/"+encodeURIComponent(pid)+"/release",{method:"POST",body:"{}"}).then(function(res){
      released[pid]=1; sent[pid]=1;
      (res && res.ids || []).forEach(function(id){ released[id]=1; sent[id]=1; });
      try{localStorage.setItem("lockin_sent",JSON.stringify(Object.keys(sent)));}catch(x){}
      var it=findItem(pid);
      var dest=(it&&it.target_type==="dm")?("Posted · sealed for "+(it.recipient||"player")):"Posted · every player's Today";
      toast(dest);
      renderToday(); if($("view-journey")&&!$("view-journey").hidden) renderJourney();
    }).catch(function(err){ t.disabled=false; toast(err.message||"Post failed"); });
    return;
  }
  if(t.dataset.rosterRemove!==undefined){api("/api/roster/players/"+encodeURIComponent(t.dataset.rosterRemove),{method:"DELETE"}).then(loadRoster).catch(function(err){toast(err.message);});return;}
  if(t.dataset.copyLink!==undefined){copy(t.dataset.copyLink);return;}
  var id=t.dataset.open||t.dataset.copy||t.dataset.sent;var i=findItem(id);
  if(t.dataset.open!==undefined){openMessage(id);return;}
  if(t.dataset.copy!==undefined && i){copy(i.body||i.title||"");return;}
}
function openMaster(){if(!DATA)return toast("Start a case first.");if($("masterBody"))$("masterBody").textContent=DATA.master_file||"Master file unavailable.";if($("masterModal"))$("masterModal").hidden=false;}
async function copy(text){try{await navigator.clipboard.writeText(text||"");toast("Copied.");}catch(e){toast("Clipboard blocked.");}}
async function postAllDue(){
  var all=itemsForDay(currentDay);
  var due=all.filter(function(i){
    return !i.dynamic && !(sent[i.id]||i.sent||released[i.id]);
  });
  if(!due.length){ toast("No manual messages to post for this day."); return; }
  if(!confirm("Post "+due.length+" message"+(due.length===1?"":"s")+" to the player app?")) return;
  var btn=$("btnPostAllDue"); if(btn) btn.disabled=true;
  var ok=0, fail=0;
  for(var i=0;i<due.length;i++){
    try{
      await api("/api/gm/active-game/schedule/"+encodeURIComponent(due[i].id)+"/release",{method:"POST",body:"{}"});
      released[due[i].id]=1;
      sent[due[i].id]=1;
      ok++;
    }catch(e){ fail++; }
  }
  try{localStorage.setItem("lockin_sent",JSON.stringify(Object.keys(sent)));}catch(x){}
  renderToday();
  if(btn) btn.disabled=false;
  toast(ok+" posted"+(fail?(" · "+fail+" failed"):"")+".");
}
async function startGame() {
  var btn = $("btnNewGame");

  if (btn) btn.disabled = true;
  if ($("ncStatus")) $("ncStatus").textContent = "Building…";

  try {
    var payload = {
      case_id: $("caseSelect").value
    };

    var ag = $("agendaSelect").value;
    if (ag) payload.archivist_variant = ag;

    if ($("startDate").value) {
      payload.start_date = $("startDate").value;
    }

    var started = await api("/api/games", {
      method: "POST",
      body: JSON.stringify(payload)
    });

    sent = {};
    released = {};

    try {
      localStorage.removeItem("lockin_sent");
    } catch (e) {}

    if (started && started.player_invites) {
      if ($("ncStatus")) {
        $("ncStatus").textContent =
          "Case code " + started.player_invites.case_code;
      }
    } else {
      if ($("ncStatus")) {
        $("ncStatus").textContent = "Case created.";
      }
    }

    await loadData();
    await loadCaseBriefing();

    if ($("briefingPreviewDay")) {
      $("briefingPreviewDay").value = String(currentDay || 1);
    }

    if ($("gmBriefingPreview")) {
      $("gmBriefingPreview").value = "";
    }

    if ($("briefingPreviewStatus")) {
      $("briefingPreviewStatus").textContent =
        "Choose a day to generate your preview.";
    }

    try {
      await loadInvites();
    } catch (e) {}

    view("today");
    toast("Case live — briefing refreshed.");

  } catch (e) {
    if ($("ncStatus")) {
      $("ncStatus").textContent =
        "Could not start: " + e.message;
    }
  } finally {
    if (btn) btn.disabled = false;
  }
}


async function loadCaseBriefing() {
  try {
    var data = await api("/api/gm/case-briefing");
    var briefing = data.briefing || {};
    var summary = $("gmBriefingSummary");
    var points = $("gmBriefingPoints");

    if (summary) summary.value = briefing.summary || "";
    if (points) {
      points.value = (briefing.talking_points || []).join("\n");
    }

    var mode = $("briefingMode");
    if (mode) {
      mode.textContent =
        briefing.summary_overridden || briefing.talking_points_overridden
          ? "GM OVERRIDE ACTIVE"
          : "AUTOMATIC BRIEFING";
    }
  } catch (e) {
    var mode = $("briefingMode");
    if (mode) mode.textContent = "Briefing unavailable: " + e.message;
  }
}

async function previewCaseBriefing() {
  var daySelect = $("briefingPreviewDay");
  var output = $("gmBriefingPreview");
  var status = $("briefingPreviewStatus");

  if (!daySelect || !output) return;

  var selectedDay = Number(daySelect.value || 1);

  try {
    if (status) status.textContent = "Building Day " + selectedDay + " preview…";

    var data = await api(
      "/api/gm/case-briefing?preview_day=" + encodeURIComponent(selectedDay)
    );

    var generated = data.generated || {};

    output.value = generated.summary || "No case summary generated.";

    if (status) {
      status.textContent =
        "Previewing Day " + data.preview_day +
        " · " + (generated.public_evidence_count || 0) +
        " public exhibits included" +
        (data.is_preview ? " · Live game remains on Day " + data.live_day : " · This is the live day");
    }

  } catch (e) {
    if (status) status.textContent = "Preview failed: " + e.message;
  }
}


async function saveCaseBriefing() {
  var summary = $("gmBriefingSummary");
  var points = $("gmBriefingPoints");
  var status = $("briefingStatus");

  if (!summary || !points) return;

  var payload = {
    summary: summary.value,
    talking_points: points.value
      .split("\n")
      .map(function (x) { return x.trim(); })
      .filter(Boolean)
  };

  try {
    if (status) status.textContent = "Saving…";

    await api("/api/gm/case-briefing", {
      method: "PUT",
      body: JSON.stringify(payload)
    });

    if (status) status.textContent = "GM briefing saved.";
    await loadCaseBriefing();
  } catch (e) {
    if (status) status.textContent = "Could not save: " + e.message;
  }
}

async function resetCaseBriefing() {
  var status = $("briefingStatus");

  try {
    if (status) status.textContent = "Restoring automatic briefing…";

    await api("/api/gm/case-briefing", {
      method: "DELETE"
    });

    if (status) status.textContent = "Automatic briefing restored.";
    await loadCaseBriefing();
  } catch (e) {
    if (status) status.textContent = "Could not restore: " + e.message;
  }
}

async function loadData(){
  await ACTIVE_GAME_READY;

  if (!ACTIVE_GAME || !ACTIVE_GAME.game) {
    DATA = null;
    renderToday();
    setPlayerSelects();
    return;
  }

  var game = ACTIVE_GAME.game;
  var roster = ACTIVE_GAME.roster || [];
  var schedule = ACTIVE_GAME.schedule || [];
  var audit = ACTIVE_GAME.release_audit || [];

  var startDate = String(game.start_date || "").slice(0, 10);
  var dates = [];

  if (startDate) {
    var start = new Date(startDate + "T12:00:00");
    for (var day = 0; day < 5; day++) {
      var date = new Date(start);
      date.setDate(start.getDate() + day);
      dates.push(
        date.getFullYear() + "-" +
        String(date.getMonth() + 1).padStart(2, "0") + "-" +
        String(date.getDate()).padStart(2, "0")
      );
    }
  }

  var releasedIds = {};
  audit.forEach(function(item) {
    if (item.schedule_id) releasedIds[item.schedule_id] = true;
  });

  DATA = {
    dates: dates,
    items: schedule.map(function(item) {
      var message = String(item.message || "");
      var firstLine = message.split("\n")[0].trim();

      return {
        id: item.id,
        date: String(item.send_at || "").slice(0, 10),
        time: String(item.send_at || "").slice(11, 16),
        title: firstLine.replace(/^[#*\s]+/, "").slice(0, 90) || "Scheduled message",
        body: message,
        target_type: item.target_type,
        recipient: item.recipient_name || "",
        evidence_no: item.evidence_no,
        dynamic: item.dynamic,
        account_id: item.account_id,
        sent: !!releasedIds[item.id]
      };
    }),
    players: roster.filter(function(player) {
      return !player.is_archivist;
    }).map(function(player) {
      return { name: player.player_name, role: player.role_key };
    }),
    total: roster.filter(function(player) {
      return !player.is_archivist;
    }).length,
    case_name: game.title || "",
    case_id: game.case_id || "",
    archivist_name: game.archivist_name || "",
    master_file: ACTIVE_GAME.master_file || ""
  };

  currentDay = 1;

  released = {};
  sent = {};

  audit.forEach(function(item) {
    if (item.schedule_id) {
      released[item.schedule_id] = 1;
      sent[item.schedule_id] = 1;
    }
  });

  renderToday();
  setPlayerSelects();
}
async function loadInvites(){
  try{
    var data=await api("/api/gm/player-invites");
    function absLink(link){
      if(!link) return "";
      if(/^https?:\/\//i.test(link)) return link;
      return location.origin + (link.charAt(0)==="/"?link:("/"+link));
    }
    if($("blastCaseCode"))$("blastCaseCode").textContent=data.case_code||"—";
    if($("blastInviteList")){
      $("blastInviteList").innerHTML=(data.players||[]).map(function(p){
        var link=p.magic_url||p.magic_path||"";var abs=absLink(link);
        return '<div class="panel" style="margin:.4rem 0;padding:.65rem">'+'<b>'+esc(p.name||"")+'</b>'+(p.is_archivist?' <span class="tag">ARCHIVIST</span>':'')+(p.pin?'<div class="muted small">PIN '+esc(p.pin)+'</div>':'')+'<a class="muted small" style="display:block;word-break:break-all;margin:.4rem 0;color:var(--gold)" href="'+esc(abs)+'">'+esc(abs)+'</a>'+'<div class="button-row">'+'<button class="btn" data-blast-copy="'+esc(abs)+'">Copy link</button>'+'<a class="btn secondary" style="display:inline-block;text-decoration:none" href="'+esc(abs)+'" target="_blank" rel="noopener">Open</a>'+'</div></div>';
      }).join("")||'<p class="empty">Generate a case first.</p>';
    }
  }catch(e){if($("blastInviteList"))$("blastInviteList").innerHTML='<p class="error">'+esc(e.message)+'</p>';}
}
async function loadRoster(){
  try{
    await ACTIVE_GAME_READY;
    var roster=ACTIVE_GAME&&ACTIVE_GAME.roster||[];
    var game=ACTIVE_GAME&&ACTIVE_GAME.game||{};
    if($("rosterArchivist"))$("rosterArchivist").value=game.archivist_name||"";
    if($("rosterList")){
      $("rosterList").innerHTML=roster.map(function(p){
        return '<div class="panel" style="margin:.35rem 0;padding:.55rem"><b>'+
          esc(p.player_name||"")+'</b>'+
          (p.is_archivist?' <span class="tag">ARCHIVIST</span>':
          '<div class="muted small">'+esc(p.role_key||"")+'</div>')+
          '</div>';
      }).join("")||'<p class="muted small">No active-game cast.</p>';
    }
  }catch(e){
    if($("rosterList"))$("rosterList").innerHTML='<p class="muted small">Active-game cast unavailable.</p>';
  }
}


async function loadPlayerAccounts() {
  var list = $("playerAccountsList");
  if (!list) return;

  list.innerHTML = '<p class="muted">Loading registered accounts…</p>';

  try {
    var result = await api("/api/gm/player-accounts");

    if ($("accountTotal")) {
      $("accountTotal").textContent = result.total || 0;
    }

    if ($("accountActive")) {
      $("accountActive").textContent = result.active || 0;
    }

    var accounts = result.accounts || [];

    if (!accounts.length) {
      list.innerHTML = '<p class="muted">No permanent accounts registered yet.</p>';
      return;
    }

    list.innerHTML = accounts.map(function(account) {
      var memberships = account.memberships || [];
      var gameAccess = account.game_access || [];

      var legacyGames = memberships.map(function(game) {
        return '<div class="player-account-game">' +
          '<strong>' + esc(game.player_name || "Player") + '</strong>' +
          '<span>Legacy room: ' + esc(game.room_code || "Unknown") + '</span>' +
          '<small>' + esc(game.status || "Unknown") + '</small>' +
          '</div>';
      }).join("");

      var newGames = gameAccess.map(function(game) {
        return '<div class="player-account-game">' +
          '<strong>' + esc(game.player_name || "Unnamed") + '</strong>' +
          '<span>' + esc(game.game_title || "Untitled game") +
            ' · ' + esc(game.game_role || "Game member") + '</span>' +
          '<small>' + esc(game.start_date || "") +
            ' · ' + esc(game.status || "Unknown") + '</small>' +
          '</div>';
      }).join("");

      var games = legacyGames + newGames;

      if (!games) {
        games = '<p class="muted small">Not assigned to a game yet.</p>';
      }

      var date = account.created_at
        ? new Date(account.created_at).toLocaleDateString()
        : "Unknown";

      return '<article class="player-account-card">' +
        '<div class="player-account-top">' +
          '<div>' +
            '<strong>' + esc(account.email) + '</strong>' +
            '<small>Registered ' + esc(date) + '</small>' +
          '</div>' +
          '<span class="player-account-status">' +
            (account.is_active ? 'Active' : 'Inactive') +
          '</span>' +
        '</div>' +
        '<div class="player-account-games">' +
          '<p class="eyebrow">GAME HISTORY AND ASSIGNMENTS</p>' +
          games +
        '</div>' +
        '<div class="button-row" style="margin-top:1rem">' +
          '<button class="btn secondary" data-reset-account="' +
            esc(account.id) + '">Reset password</button>' +
          '<button class="btn secondary" data-delete-account="' +
            esc(account.id) + '">Delete account</button>' +
        '</div>' +
      '</article>';
    }).join("");

  } catch (error) {
    list.innerHTML =
      '<p class="error">' +
      esc(error.message || "Could not load registered accounts.") +
      '</p>';
  }
}


async function loadArchivistAccountOptions() {
  var select = $("upcomingGameArchivistAccount");
  if (!select) return;

  select.innerHTML =
    '<option value="">Loading registered accounts…</option>';

  try {
    var result = await api("/api/gm/player-accounts");
    var accounts = (result.accounts || []).filter(function(account) {
      return account.is_active;
    });

    select.innerHTML =
      '<option value="">Select a registered account</option>';

    if (!accounts.length) {
      select.innerHTML =
        '<option value="">No active accounts available</option>';
      return;
    }

    accounts.forEach(function(account) {
      var option = document.createElement("option");
      option.value = account.id;
      option.textContent = account.email;
      select.appendChild(option);
    });
  } catch (error) {
    select.innerHTML =
      '<option value="">Could not load accounts</option>';

    var status = $("upcomingGameStatus");
    if (status) {
      status.textContent =
        "Could not load Archivist accounts: " + error.message;
    }
  }
}

/* =====================================================
   GM HOUSE CHAT — READ-ONLY LIVE MONITOR
===================================================== */

function stopHouseChatPolling() {
  if (houseChatTimer) {
    clearInterval(houseChatTimer);
    houseChatTimer = null;
  }
}

function startHouseChatPolling() {
  stopHouseChatPolling();

  loadHouseChat();
  loadHouseAnnouncements();

  houseChatTimer = setInterval(function() {
    var communications = $("view-communications");
    var panel = $("houseChatPanel");

    if (
      !communications ||
      communications.hidden ||
      !panel ||
      panel.hidden
    ) {
      stopHouseChatPolling();
      return;
    }

    loadHouseChat();
    loadHouseAnnouncements();
  }, 5000);
}

function showCommunicationsTab(tab) {
  var showHouse = tab === "house";

  var housePanel = $("houseChatPanel");
  var inboxPanel = $("archivistInboxPanel");

  if (housePanel) housePanel.hidden = !showHouse;
  if (inboxPanel) inboxPanel.hidden = showHouse;

  document.querySelectorAll("[data-comms-tab]").forEach(function(button) {
    button.classList.toggle(
      "active",
      button.dataset.commsTab === tab
    );
  });

  if (showHouse) {
    startHouseChatPolling();
  } else {
    stopHouseChatPolling();
    loadCommunications();
  }
}

async function loadHouseChat() {
  var host = $("gmHouseChatMessages");
  if (!host || houseChatLoading) return;

  houseChatLoading = true;

  var wasNearBottom =
    host.scrollHeight - host.scrollTop - host.clientHeight < 80;

  try {
    var result = await api("/api/gm/house-chat");
    var messages = result.messages || [];

    if ($("houseChatStatus")) {
      $("houseChatStatus").textContent =
        messages.length + " messages · Automatically updated";
    }

    if (!messages.length) {
      host.innerHTML =
        '<p class="muted">No House Chat messages yet.</p>';
    } else {
      host.innerHTML = messages.map(function(message) {
        var date = "Time unavailable";
        if (message.created_at) {
          var parsedDate = new Date(message.created_at);
          if (typeof message.created_at === "number") {
            parsedDate = new Date(message.created_at * 1000);
          }
          if (!isNaN(parsedDate.getTime())) {
            date = parsedDate.toLocaleString();
          }
        }

        return (
          '<article class="gm-house-chat-message">' +
            '<div class="gm-house-chat-message-top">' +
              '<strong>' + esc(message.player_name || "Unknown player") + '</strong>' +
              '<time>' + esc(date) + '</time>' +
            '</div>' +
            '<p>' + esc(message.message || "") + '</p>' +
          '</article>'
        );
      }).join("");
    }

    if (houseChatFirstLoad || wasNearBottom) {
      host.scrollTop = host.scrollHeight;
    }

    houseChatFirstLoad = false;
    host.dataset.loaded = "true";

  } catch (error) {
    if ($("houseChatStatus")) {
      $("houseChatStatus").textContent = "Unable to connect to House Chat.";
    }

    if (!host.dataset.loaded) {
      host.innerHTML =
        '<p class="error">' +
          esc(error.message || "Could not load House Chat.") +
        '</p>';
    }
  } finally {
    houseChatLoading = false;
  }
}

var houseAnnouncementsLoading = false;

async function loadHouseAnnouncements() {
  var host = $("gmHouseAnnouncements");
  if (!host || houseAnnouncementsLoading) return;

  houseAnnouncementsLoading = true;

  try {
    await ACTIVE_GAME_READY;
    var gameId = ACTIVE_GAME && ACTIVE_GAME.game &&
      ACTIVE_GAME.game.game_id;

    if (!gameId) {
      host.innerHTML =
        '<p class="muted">No active game.</p>';
      return;
    }

    var result = await api(
      "/api/gm/upcoming-games/" +
      encodeURIComponent(gameId) + "/announcements"
    );
    var announcements = result.announcements || [];

    if (!announcements.length) {
      host.innerHTML =
        '<p class="muted">No official announcements have been issued.</p>';
      return;
    }

    host.innerHTML = announcements.slice().reverse().map(function(item) {
      var date = item.created_at
        ? new Date(Number(item.created_at) * 1000).toLocaleString()
        : "Time unavailable";

      return (
        '<article class="gm-house-announcement">' +
          '<div class="gm-house-announcement-top">' +
            '<strong>' + esc(item.author || "THE HOUSE") + '</strong>' +
            '<time>' + esc(date) + '</time>' +
          '</div>' +
          '<p>' + esc(item.message || "") + '</p>' +
        '</article>'
      );
    }).join("");

  } catch (error) {
    host.innerHTML =
      '<p class="muted">Could not load official announcements.</p>';
  } finally {
    houseAnnouncementsLoading = false;
  }
}

async function publishHouseAnnouncement(form) {
  var messageField = $("houseAnnouncementMessage");
  var status = $("houseAnnouncementStatus");
  var button = form.querySelector('button[type="submit"]');
  var message = messageField ? messageField.value.trim() : "";

  if (!message) {
    if (status) status.textContent = "Write an announcement first.";
    return;
  }

  if (button) {
    button.disabled = true;
    button.textContent = "Publishing…";
  }

  if (status) status.textContent = "Sending official notice…";

  try {
    await ACTIVE_GAME_READY;
    var gameId = ACTIVE_GAME && ACTIVE_GAME.game &&
      ACTIVE_GAME.game.game_id;

    if (!gameId) throw new Error("No active game.");

    await api(
      "/api/gm/upcoming-games/" +
      encodeURIComponent(gameId) + "/announcements",
      {
        method: "POST",
        body: JSON.stringify({ message: message })
      }
    );

    messageField.value = "";
    if (status) status.textContent = "Official announcement published.";
    await loadHouseAnnouncements();

  } catch (error) {
    if (status) {
      status.textContent =
        error.message || "Could not publish announcement.";
    }
  } finally {
    if (button) {
      button.disabled = false;
      button.textContent = "Publish announcement";
    }
  }
}

/* =====================================================
   GM COMMUNICATIONS — ARCHIVIST QUESTION INBOX
===================================================== */

async function loadCommunications() {
  var host = $("communicationsList");
  if (!host) return;

  host.innerHTML = '<p class="muted">Loading correspondence…</p>';

  try {
    var result = await api("/api/gm/active-game/office-hours");
    var questions = result.questions || [];
    var players = result.players || [];

    var pending = questions.filter(function(q) {
      return q.status !== "answered";
    });

    var answered = questions.filter(function(q) {
      return q.status === "answered";
    });

    if ($("commsPending")) {
      $("commsPending").textContent = pending.length;
    }

    if ($("commsAnswered")) {
      $("commsAnswered").textContent = answered.length;
    }

    if ($("commsPlayers")) {
      $("commsPlayers").textContent = players.length;
    }

    if (!questions.length) {
      host.innerHTML =
        '<div class="panel">' +
          '<h3>No correspondence yet</h3>' +
          '<p class="muted">Player questions submitted to the Archivist will appear here.</p>' +
        '</div>';
      return;
    }

    host.innerHTML = questions.map(function(q) {
      var isAnswered = q.status === "answered";

      var date = q.at
        ? new Date(q.at).toLocaleString()
        : "Date unavailable";

      var html =
        '<article class="message-card">' +
          '<div class="msg-top">' +
            '<span class="msg-who">' + esc(q.player || "Unknown player") + '</span>' +
            '<span class="msg-time">' + esc(date) + '</span>' +
          '</div>' +

          '<h3 class="msg-title">Question to the Archivist</h3>' +

          '<p class="msg-body">' +
            esc(q.question || "") +
          '</p>';

      if (isAnswered) {
        html +=
          '<div class="panel" style="margin-top:1rem;padding:1rem">' +
            '<p class="eyebrow">ARCHIVIST REPLY</p>' +
            '<p>' + esc(q.answer || "") + '</p>' +
            '<small class="muted">Answered ' +
              esc(q.answered_at || "") +
            '</small>' +
          '</div>';
      } else {
        html +=
          '<form class="comms-answer-form" data-qid="' + esc(q.id) + '">' +
            '<label>Reply as the Archivist</label>' +
            '<textarea name="answer" rows="4" maxlength="2000" ' +
              'placeholder="Write your official response…" required></textarea>' +
            '<button class="btn" type="submit">Send Archivist reply</button>' +
          '</form>';
      }

      html += '</article>';

      return html;
    }).join("");

  } catch (error) {
    host.innerHTML =
      '<p class="error">' +
        esc(error.message || "Could not load correspondence.") +
      '</p>';
  }
}

async function sendArchivistAnswer(form) {
  var qid = form.getAttribute("data-qid");
  var field = form.querySelector('[name="answer"]');
  var button = form.querySelector('button[type="submit"]');
  var answer = field ? field.value.trim() : "";

  if (!qid || !answer) {
    toast("Please write a reply first.");
    return;
  }

  button.disabled = true;
  button.textContent = "Sending…";

  try {
    await api(
      "/api/gm/active-game/office-hours/" + encodeURIComponent(qid) + "/answer",
      {
        method: "POST",
        body: JSON.stringify({ answer: answer })
      }
    );

    toast("Archivist reply saved.");
    await loadCommunications();

  } catch (error) {
    button.disabled = false;
    button.textContent = "Send Archivist reply";
    toast(error.message || "Could not send reply.");
  }
}


async function handlePlayerAccountActions(e) {
  var resetButton = e.target.closest("[data-reset-account]");
  var deleteButton = e.target.closest("[data-delete-account]");

  if (resetButton) {
    var resetId = resetButton.getAttribute("data-reset-account");

    if (!confirm("Reset this player's password? Their existing sessions will be signed out.")) {
      return;
    }

    resetButton.disabled = true;

    try {
      var result = await api(
        "/api/gm/player-accounts/" + encodeURIComponent(resetId) + "/reset-password",
        { method: "POST", body: "{}" }
      );

      window.prompt(
        "Temporary password — give this to the player. They must choose a new password when they next sign in:",
        result.temporary_password
      );

      toast("Password reset. The temporary password has been shown.");
    } catch (error) {
      toast(error.message || "Could not reset password.");
    } finally {
      resetButton.disabled = false;
    }
  }

  if (deleteButton) {
    var deleteId = deleteButton.getAttribute("data-delete-account");
    var card = deleteButton.closest(".player-account-card");
    var email = card ? card.querySelector(".player-account-top strong").textContent : "this player";

    if (!confirm("PERMANENTLY DELETE " + email + "?\n\nTheir account and game memberships will be deleted. This cannot be undone.")) {
      return;
    }

    deleteButton.disabled = true;

    try {
      await api(
        "/api/gm/player-accounts/" + encodeURIComponent(deleteId),
        { method: "DELETE" }
      );

      toast("Player account deleted.");
      await loadPlayerAccounts();
    } catch (error) {
      toast(error.message || "Could not delete account.");
      deleteButton.disabled = false;
    }
  }
}

async function createUpcomingGame() {
  var btn = $("createUpcomingGame");
  var status = $("upcomingGameStatus");

  var title = $("upcomingGameTitle").value.trim();
  var caseId = $("upcomingGameCase").value;
  var startDate = $("upcomingGameDate").value;
  var archivistName = $("upcomingGameArchivist").value.trim();
  var archivistAccountId = $("upcomingGameArchivistAccount").value;

  if (!title || !caseId || !startDate || !archivistName || !archivistAccountId) {
    status.textContent =
      "Please complete all fields and select a registered Archivist account.";
    return;
  }

  btn.disabled = true;
  status.textContent = "Publishing…";

  try {
    await api("/api/gm/upcoming-games", {
      method: "POST",
      body: JSON.stringify({
        title: title,
        case_id: caseId,
        start_date: startDate,
        archivist_name: archivistName,
        archivist_account_id: archivistAccountId
      })
    });

    status.textContent = "Upcoming game published successfully.";
    $("upcomingGameTitle").value = "";
    $("upcomingGameDate").value = "";
    $("upcomingGameArchivist").value = "";
    $("upcomingGameArchivistAccount").value = "";

  } catch (e) {
    status.textContent = "Could not publish: " + e.message;
  } finally {
    btn.disabled = false;
  }
}
async function loadUpcomingEnrolments() {
  var list = $("upcomingEnrolmentsList");
  if (!list) return;

  list.textContent = "Loading upcoming games…";

  try {
    var result = await api("/api/upcoming-games");
    var games = result.games || [];

    list.textContent = "";

    if (!games.length) {
      list.textContent = "No upcoming games have been created.";
      return;
    }

    for (var i = 0; i < games.length; i++) {
      var game = games[i];

      var card = document.createElement("div");
      card.className = "upcoming-game-card";

      var title = document.createElement("h4");
      title.textContent = game.title;

      var date = document.createElement("p");
      date.className = "muted small";
      date.textContent = "Start date: " + game.start_date;

      var status = document.createElement("p");
      status.className = "muted small";
      status.textContent = "Status: " + game.status;

      var players = document.createElement("div");
      players.textContent = "Loading players…";

      var enrolledCount = null;

      card.appendChild(title);
      card.appendChild(date);
      card.appendChild(status);
      card.appendChild(players);

      try {
        var roster = await api(
          "/api/gm/upcoming-games/" + encodeURIComponent(game.id) + "/enrolments"
        );
        enrolledCount = roster.enrolments.length;

        players.textContent = "";

        if (!roster.enrolments.length) {
          players.textContent = "No players enrolled yet.";
        } else {
          var heading = document.createElement("p");
          heading.textContent = "Enrolled players:";
          players.appendChild(heading);

          var playerList = document.createElement("ul");

          roster.enrolments.forEach(function(player) {
            var item = document.createElement("li");
            item.textContent = player.player_name;
            playerList.appendChild(item);
          });

          players.appendChild(playerList);
        }
      } catch (e) {
        players.textContent = "Could not load players: " + e.message;
      }

      if (game.status === "open") {
        var closeButton = document.createElement("button");
        closeButton.type = "button";
        closeButton.className = "btn secondary";
        closeButton.textContent = "Close enrolment";

        closeButton.addEventListener("click", async function(gameId, button, statusText) {
          if (!confirm("Close enrolment for this game? Players will no longer be able to join.")) {
            return;
          }

          button.disabled = true;
          button.textContent = "Closing…";

          try {
            await api(
              "/api/gm/upcoming-games/" + encodeURIComponent(gameId) + "/close",
              {
                method: "POST",
                body: "{}"
              }
            );

            await loadUpcomingEnrolments();
          } catch (e) {
            button.disabled = false;
            button.textContent = "Close enrolment";
            statusText.textContent = "Could not close enrolment: " + e.message;
          }
        }.bind(null, game.id, closeButton, status));

        card.appendChild(closeButton);
      }
       
      if (
        (game.status === "closed" && enrolledCount >= 4 && enrolledCount <= 7) ||
        game.status === "starting"
      ) {
        var startButton = document.createElement("button");
        startButton.type = "button";
        startButton.className = "btn";
        startButton.textContent =
          game.status === "starting" ? "Resume game start" : "Start game";

        startButton.addEventListener("click", async function(gameId, button) {
          var message = button.textContent === "Resume game start"
            ? "Resume preparation of this game?"
            : "Start this game and permanently assign its characters and roles?";

          if (!confirm(message)) return;

          button.disabled = true;
          button.textContent = "Preparing game…";

          try {
            await api(
              "/api/gm/upcoming-games/" +
              encodeURIComponent(gameId) +
              "/start",
              {
                method: "POST",
                body: "{}"
              }
            );

            await loadUpcomingEnrolments();
          } catch (e) {
            button.disabled = false;
            button.textContent = "Try again";
            status.textContent = "Could not start game: " + e.message;
          }
        }.bind(null, game.id, startButton));

        card.appendChild(startButton);
      }

 

            if (game.status === "started") {
        var viewButton = document.createElement("button");
        viewButton.type = "button";
        viewButton.className = "btn secondary";
        viewButton.textContent = "Open Archivist game view";

        var gameView = document.createElement("div");
        gameView.hidden = true;

        viewButton.addEventListener(
          "click",
          function(gameId, viewContainer, button) {
            return function() {
              viewContainer.hidden = false;
              openArchivistGameView(
                gameId,
                viewContainer,
                button
              );
            };
          }(game.id, gameView, viewButton)
        );

        card.appendChild(viewButton);
        card.appendChild(gameView);

        var endGameButton = document.createElement("button");
        endGameButton.type = "button";
        endGameButton.className = "btn secondary";
        endGameButton.textContent = "End game permanently";

        endGameButton.addEventListener("click", async function(gameId, gameTitle, button, statusText) {
          var message =
            "PERMANENTLY END \"" + gameTitle + "\"?\n\n" +
            "Players will lose access and no further scheduled releases will be made. " +
            "All accounts, enrolments, files and history will be preserved. " +
            "This cannot be undone.";

          if (!confirm(message)) return;

          button.disabled = true;
          button.textContent = "Ending game…";

          try {
            await api(
              "/api/gm/upcoming-games/" +
              encodeURIComponent(gameId) +
              "/cancel",
              {
                method: "POST",
                body: "{}"
              }
            );

            await loadUpcomingEnrolments();
          } catch (e) {
            button.disabled = false;
            button.textContent = "End game permanently";
            statusText.textContent = "Could not end game: " + e.message;
          }
        }.bind(null, game.id, game.title, endGameButton, status));

        card.appendChild(endGameButton);
      }

      list.appendChild(card);
    }
  } catch (e) {
    list.textContent = "Could not load upcoming games: " + e.message;
  }
}



async function loadFinalScoringControls(gameId, panel, roster) {
  panel.textContent = "Loading scoring decisions…";

  try {
    var state = await api(
      "/api/gm/upcoming-games/" +
      encodeURIComponent(gameId) +
      "/final-score-state"
    );

    panel.textContent = "";

    var fields = [
  {
    key: "reconstructed_door2",
    label: "Door 2 was reconstructed"
  },
  {
    key: "bonus_correct",
    label: "The scenario bonus was achieved"
  },
  {
    key: "witness_clue_used",
    label: "The genuine Witness clue was meaningfully used"
  },
  {
    key: "archivist_secret_undisclosed",
    label: "The Archivist's secret remained undisclosed"
  },
  {
    key: "killer_motive_identified",
    label: "The Killer's correct motive was identified"
  },
  {
    key: "rumour_influenced_group",
    label: "The rumour demonstrably influenced group suspicions or discussion"
  }
];

    var inputs = {};

    fields.forEach(function(field) {
      var label = document.createElement("label");
      label.style.display = "block";
      label.style.margin = "10px 0";

      var input = document.createElement("input");
      input.type = "checkbox";
      input.checked = Boolean(
        (state.group || {})[field.key]
      );

      inputs[field.key] = input;

      label.appendChild(input);
      label.appendChild(
        document.createTextNode(" " + field.label)
      );

      panel.appendChild(label);
    });

    var overrides = state.overrides || {};
    var playerInputs = {};

    var overrideHeading = document.createElement("h5");
    overrideHeading.textContent = "Individual player objectives";
    panel.appendChild(overrideHeading);

    (roster || []).filter(function(player) {
      return !player.is_archivist;
    }).forEach(function(player) {
      var label = document.createElement("label");
      label.style.display = "block";
      label.style.margin = "10px 0";

      var name = player.player_name;
      var select = document.createElement("select");
      select.style.display = "block";
      select.style.marginTop = "4px";

      [
        { value: "automatic", text: "Automatic — use normal scoring" },
        { value: "true", text: "Force objective achieved" },
        { value: "false", text: "Force objective not achieved" }
      ].forEach(function(optionData) {
        var option = document.createElement("option");
        option.value = optionData.value;
        option.textContent = optionData.text;
        select.appendChild(option);
      });

      if (overrides[name] === true) {
        select.value = "true";
      } else if (overrides[name] === false) {
        select.value = "false";
      } else {
        select.value = "automatic";
      }

      playerInputs[name] = select;
      label.appendChild(document.createTextNode(name));
      label.appendChild(select);
      panel.appendChild(label);
    });

    var saveButton = document.createElement("button");
    saveButton.type = "button";
    saveButton.className = "btn";
    saveButton.textContent = "Save scoring decisions";

    var status = document.createElement("p");
    status.className = "muted small";

    saveButton.addEventListener("click", async function() {
      saveButton.disabled = true;
      status.textContent = "Saving…";

      try {
        var updatedOverrides = {};

        Object.keys(playerInputs).forEach(function(name) {
          var value = playerInputs[name].value;
          updatedOverrides[name] =
            value === "automatic" ? null : value === "true";
        });

        await api(
          "/api/gm/upcoming-games/" +
          encodeURIComponent(gameId) +
          "/final-score-state",
          {
            method: "PUT",
            body: JSON.stringify({
            group: {
              reconstructed_door2:
                inputs.reconstructed_door2.checked,
              bonus_correct:
                inputs.bonus_correct.checked,
              witness_clue_used:
                inputs.witness_clue_used.checked,
              archivist_secret_undisclosed:
                inputs.archivist_secret_undisclosed.checked,
              killer_motive_identified:
                inputs.killer_motive_identified.checked,
              rumour_influenced_group:
                inputs.rumour_influenced_group.checked
            },
              overrides: updatedOverrides
            })
          }
        );

        status.textContent = "Scoring decisions saved.";
      } catch (e) {
        status.textContent =
          "Could not save scoring decisions: " + e.message;
      } finally {
        saveButton.disabled = false;
      }
    });

    panel.appendChild(saveButton);
    panel.appendChild(status);
    
    var previewButton = document.createElement("button");
    previewButton.type = "button";
    previewButton.className = "btn";
    previewButton.textContent = "Preview final scores";

    var previewOutput = document.createElement("pre");
    previewOutput.style.whiteSpace = "pre-wrap";
    previewOutput.style.marginTop = "12px";

    previewButton.addEventListener("click", async function() {
      previewButton.disabled = true;
      previewOutput.textContent = "Calculating final scores…";

      try {
        var preview = await api(
          "/api/gm/upcoming-games/" +
          encodeURIComponent(gameId) +
          "/final-score-preview"
        );

        previewOutput.textContent =
          "Final ballots received: " +
          preview.submitted_ballots +
          " / " +
          preview.total_voters +
          "\n\n" +
          preview.score_text;
      } catch (e) {
        previewOutput.textContent =
          "Preview unavailable: " + e.message;
      } finally {
        previewButton.disabled = false;
      }
    });

    panel.appendChild(previewButton);
    panel.appendChild(previewOutput);


  } catch (e) {
    panel.textContent =
      "Could not load scoring decisions: " + e.message;
  }
}


async function openArchivistGameView(gameId, container, button) {
  button.disabled = true;
  button.textContent = "Loading game…";
  container.textContent = "Loading game records…";

  try {
    var result = await api(
      "/api/gm/upcoming-games/" +
      encodeURIComponent(gameId) +
      "/archivist-view"
    );

    container.textContent = "";

    var rosterHeading = document.createElement("h4");
    rosterHeading.textContent = "Assigned roster";
    container.appendChild(rosterHeading);

    var rosterList = document.createElement("ul");

    (result.roster || []).forEach(function(player) {
      var item = document.createElement("li");
      item.textContent =
        player.player_name +
        " — " +
        (player.is_archivist ? "Archivist" : player.role_key);

      rosterList.appendChild(item);
    });

    container.appendChild(rosterList);

    var dossierHeading = document.createElement("h4");
    dossierHeading.textContent = "Player dossiers";
    container.appendChild(dossierHeading);

    (result.roster || []).forEach(function(player) {
      if (player.is_archivist || !player.dossier) return;

      var details = document.createElement("details");
      var summary = document.createElement("summary");
      summary.textContent =
        player.player_name + " — " + player.role_key;

      var dossier = document.createElement("pre");
      dossier.textContent = player.dossier;

      details.appendChild(summary);
      details.appendChild(dossier);
      container.appendChild(details);
    });

    var scheduleHeading = document.createElement("h4");
    scheduleHeading.textContent = "Game schedule";
    container.appendChild(scheduleHeading);

    
    var scheduleList = document.createElement("ul");
    var releaseAudit = result.release_audit || [];

    (result.schedule || []).forEach(function(entry) {
      var item = document.createElement("li");
      var audit = releaseAudit.find(function(record) {
        return record.schedule_id === entry.id;
      });

      var status = "Scheduled";

      if (entry.dynamic) {
        status = "Dynamic — not yet automated";
      } else if (audit) {
        status = "Released (" + audit.release_source + ")";
      }

      item.textContent =
        (entry.send_at || "No scheduled time") +
        " — " +
        (entry.target_type || "Unknown") +
        " — " +
        status +
        " — " +
        (entry.message || "No message text");

      scheduleList.appendChild(item);
    });

    container.appendChild(scheduleList);


    var masterHeading = document.createElement("h4");
    masterHeading.textContent = "Archivist master file";
    container.appendChild(masterHeading);

    var master = document.createElement("pre");
    master.textContent = result.master_file || "No master file.";
    container.appendChild(master);

    var announcementsHeading = document.createElement("h4");
    announcementsHeading.textContent = "Official House announcements";
    container.appendChild(announcementsHeading);

    var announcementForm = document.createElement("form");

    var announcementInput = document.createElement("textarea");
    announcementInput.rows = 3;
    announcementInput.maxLength = 1000;
    announcementInput.required = true;
    announcementInput.placeholder = "Write an official announcement to this game's players…";
    announcementInput.style.display = "block";
    announcementInput.style.width = "100%";

    var publishButton = document.createElement("button");
    publishButton.type = "submit";
    publishButton.className = "btn";
    publishButton.textContent = "Publish announcement";

    var announcementStatus = document.createElement("p");
    announcementStatus.className = "muted small";

    var announcementList = document.createElement("div");

    announcementForm.appendChild(announcementInput);
    announcementForm.appendChild(publishButton);
    announcementForm.appendChild(announcementStatus);
    container.appendChild(announcementForm);
    container.appendChild(announcementList);

    async function refreshGameAnnouncements() {
      announcementList.textContent = "Loading announcements…";

      try {
        var data = await api(
          "/api/gm/upcoming-games/" +
          encodeURIComponent(gameId) +
          "/announcements"
        );

        var announcements = data.announcements || [];
        announcementList.textContent = "";

        if (!announcements.length) {
          announcementList.textContent = "No announcements published yet.";
          return;
        }

        announcements.forEach(function(item) {
          var entry = document.createElement("article");
          entry.className = "panel";
          entry.style.margin = "8px 0";
          entry.style.padding = "10px";

          var author = document.createElement("strong");
          author.textContent = item.author || "THE HOUSE";

          var date = document.createElement("small");
          date.className = "muted";
          date.style.display = "block";
          date.textContent = item.created_at
            ? new Date(item.created_at).toLocaleString()
            : "Time unavailable";

          var message = document.createElement("p");
          message.textContent = item.message || "";

          entry.appendChild(author);
          entry.appendChild(date);
          entry.appendChild(message);
          announcementList.appendChild(entry);
        });
      } catch (error) {
        announcementList.textContent =
          "Could not load announcements: " + error.message;
      }
    }

    announcementForm.addEventListener("submit", async function(event) {
      event.preventDefault();

      var message = announcementInput.value.trim();

      if (!message) return;

      publishButton.disabled = true;
      announcementStatus.textContent = "Publishing…";

      try {
        await api(
          "/api/gm/upcoming-games/" +
          encodeURIComponent(gameId) +
          "/announcements",
          {
            method: "POST",
            body: JSON.stringify({ message: message })
          }
        );

        announcementInput.value = "";
        announcementStatus.textContent = "Announcement published.";
        await refreshGameAnnouncements();

      } catch (error) {
        announcementStatus.textContent =
          "Could not publish: " + error.message;
      } finally {
        publishButton.disabled = false;
      }
    });

    refreshGameAnnouncements();
    var abilityHeading = document.createElement("h4");
    abilityHeading.textContent = "Ability use history";
    container.appendChild(abilityHeading);

    var abilityHistory = document.createElement("div");
    abilityHistory.textContent = "Loading ability history…";
    container.appendChild(abilityHistory);

    async function refreshAbilityHistory() {
      try {
        var data = await api(
          "/api/gm/upcoming-games/" +
          encodeURIComponent(gameId) +
          "/ability-history"
        );

        abilityHistory.textContent = "";

        var events = data.events || [];

        if (!events.length) {
          abilityHistory.textContent =
            "No abilities have been used in this game yet.";
          return;
        }

        events.slice().reverse().forEach(function(record) {
          var event = record.event || {};
          var entry = document.createElement("article");
          entry.className = "panel";
          entry.style.margin = "8px 0";
          entry.style.padding = "10px";

          var heading = document.createElement("strong");
          heading.textContent =
            (record.player_name || "Unknown player") +
            " — " +
            (event.name || "Ability used");

          var date = document.createElement("small");
          date.className = "muted";
          date.style.display = "block";
          date.textContent = record.created_at
            ? new Date(record.created_at).toLocaleString()
            : "Time unavailable";

          entry.appendChild(heading);
          entry.appendChild(date);

          if (event.date) {
            var gameDay = document.createElement("p");
            gameDay.textContent = "Game day: " + event.date;
            entry.appendChild(gameDay);
          }

          if (event.public) {
            var publicText = document.createElement("p");
            publicText.textContent =
              "Public effect: " + event.public;
            entry.appendChild(publicText);
          }

          if (event.reply) {
            var privateText = document.createElement("p");
            privateText.textContent =
              "Private result (Archivist only): " + event.reply;
            entry.appendChild(privateText);
          }

          if (event.planted && event.planted.text) {
            var plantedText = document.createElement("p");
            plantedText.textContent =
              "Planted evidence: " + event.planted.text;
            entry.appendChild(plantedText);
          }

          (event.tips || []).forEach(function(tip) {
            var tipText = document.createElement("p");
            tipText.textContent =
              "Tip for " +
              (tip.name || "player") +
              ": " +
              (tip.message || "");
            entry.appendChild(tipText);
          });

          abilityHistory.appendChild(entry);
        });

      } catch (error) {
        abilityHistory.textContent =
          "Could not load ability history: " + error.message;
      }
    }

    refreshAbilityHistory();

    
    var scoringHeading = document.createElement("h4");
    scoringHeading.textContent = "Day 5 final scoring";
    container.appendChild(scoringHeading);

    var scoringPanel = document.createElement("div");
    scoringPanel.id = "finalScoringPanel";
    loadFinalScoringControls(gameId, scoringPanel, result.roster);
    container.appendChild(scoringPanel);


    button.textContent = "Refresh game view";
  } catch (e) {
    container.textContent = "Could not load game: " + e.message;
    button.textContent = "Try again";
  } finally {
    button.disabled = false;
  }
}
function init(){
  ACTIVE_GAME_READY = loadOwnerGames();
  ACTIVE_GAME_READY.catch(function(e) {
    toast("Could not load active game: " + e.message);
  });
  loadArchivistAccountOptions();
  document.querySelectorAll(".nav-item").forEach(function(b){b.addEventListener("click",function(){view(b.dataset.view);});});
  document.querySelectorAll(".bottom-nav button").forEach(function(b){b.addEventListener("click",function(){view(b.dataset.view);});});
  document.querySelectorAll("[data-jump]").forEach(function(b){b.addEventListener("click",function(){view(b.getAttribute("data-jump"));});});
  if($("refreshDashboard"))$("refreshDashboard").addEventListener("click", loadDashboardActivity);
  if ($("refreshCommunications")) {
  $("refreshCommunications").addEventListener(
    "click",
    loadCommunications
  );
}

  
  document.querySelectorAll("[data-comms-tab]").forEach(function(button) {
    button.addEventListener("click", function() {
      showCommunicationsTab(button.dataset.commsTab);
    });
  });

  if ($("refreshHouseChat")) {
    $("refreshHouseChat").addEventListener("click", function() {
      loadHouseChat();
    });
  }

  if ($("houseAnnouncementForm")) {
  $("houseAnnouncementForm").addEventListener("submit", function(e) {
    e.preventDefault();
    publishHouseAnnouncement(e.currentTarget);
  });
}

  if ($("communicationsList")) {
  $("communicationsList").addEventListener("submit", function(e) {
    var form = e.target.closest(".comms-answer-form");
    if (!form) return;

    e.preventDefault();
    sendArchivistAnswer(form);
  });
}
  if($("openMasterBtn"))$("openMasterBtn").addEventListener("click",function(){var el=$("masterInline");if(!DATA)return toast("Start a case first.");if(!el)return openMaster();el.hidden=!el.hidden;el.textContent=DATA.master_file||"No master file.";this.textContent=el.hidden?"Open master file":"Hide master file";});
  document.body.addEventListener("click",handleItems);
  if($("dayPills"))$("dayPills").addEventListener("click",function(e){var b=e.target.closest("[data-day]");if(!b||b.disabled)return;currentDay=Number(b.dataset.day);renderToday();});
  if($("btnNewGame"))$("btnNewGame").addEventListener("click",startGame);
  if ($("createUpcomingGame")) {
  $("createUpcomingGame").addEventListener("click", createUpcomingGame);
  }
  if ($("refreshUpcomingEnrolments")) {
    $("refreshUpcomingEnrolments").addEventListener(
      "click",
      loadUpcomingEnrolments
    );
  }
  if($("btnPostAllDue"))$("btnPostAllDue").addEventListener("click",postAllDue);
  if($("blastInviteList"))$("blastInviteList").addEventListener("click",function(e){var c=e.target.closest("[data-blast-copy]");if(c){navigator.clipboard.writeText(c.getAttribute("data-blast-copy")||"").then(function(){toast("Link copied");}).catch(function(){toast("Copy failed");});}});
  if($("refreshInvites"))$("refreshInvites").addEventListener("click",function(){api("/api/gm/player-invites/refresh",{method:"POST",body:"{}"}).then(loadInvites).catch(function(e){toast(e.message);});});
  if($("rosterList"))loadRoster();
  if($("buildReveal"))$("buildReveal").addEventListener("click",function(){api("/api/gm/active-game/day5/reveal-preview").then(function(r){$("revealBody").hidden=false;$("revealBody").textContent=r.reveal||"";}).catch(function(e){toast(e.message);});});
  document.querySelectorAll("[data-close]").forEach(function(b){b.addEventListener("click",function(){if($("masterModal"))$("masterModal").hidden=true;if($("msgModal"))$("msgModal").hidden=true;});});
  if($("copyMsg"))$("copyMsg").addEventListener("click",function(){copy($("msgModalBody").textContent);});
  if ($("saveBriefing")) {
  $("saveBriefing").addEventListener("click", saveCaseBriefing);
  }

  if ($("resetBriefing")) {
  $("resetBriefing").addEventListener("click", resetCaseBriefing);
  }
  
  if ($("previewBriefing")) {
  $("previewBriefing").addEventListener("click", previewCaseBriefing);
}

if ($("briefingPreviewDay")) {
  $("briefingPreviewDay").addEventListener("change", previewCaseBriefing);
}
  if ($("playerAccountsList")) {
     $("playerAccountsList").addEventListener(
      "click",
      handlePlayerAccountActions
    );
  }
  if ($("refreshPlayerAccounts")) {
  $("refreshPlayerAccounts").addEventListener(
    "click",
    loadPlayerAccounts
  );
}


  loadCaseBriefing();
  loadData().then(function(){renderDashboardStats();loadDashboardActivity();}).catch(function(e){toast(e.message);});
  var dashboardObserver=new MutationObserver(renderDashboardStats);
  ["dueList","sentList"].forEach(function(id){if($(id))dashboardObserver.observe($(id),{childList:true,subtree:true});});
  api("/api/cases").then(function(list){
  cases = list || [];

  var options = cases.map(function(c) {
    return '<option value="' + esc(c.id) + '">' +
      esc(c.name || c.id) + '</option>';
  }).join("");

  if ($("caseSelect")) {
    $("caseSelect").innerHTML = options;
  }

  if ($("upcomingGameCase")) {
    $("upcomingGameCase").innerHTML = options;
  }
}).catch(function(){});
}
// =====================================================
// GM LOGIN GATE
// =====================================================

var dashboardInitialised = false;

function showGMDashboard() {
  document.body.classList.remove("gm-locked");

  if (!dashboardInitialised) {
    dashboardInitialised = true;
    init();
  }
}

var passwordChangeToken = null;

function lockGMDashboard() {
  document.body.classList.add("gm-locked");

  passwordChangeToken = null;

  ["gmEmail", "gmPassword", "ownerNewPassword"].forEach(function(id) {
    var field = $(id);
    if (field) {
      field.value = "";
      field.disabled = false;
    }
  });

  var changePanel = $("ownerPasswordChange");
  if (changePanel) changePanel.hidden = true;

  var loginButton = $("gmLoginButton");
  if (loginButton) {
    loginButton.hidden = false;
    loginButton.disabled = false;
    loginButton.textContent = "Sign in";
  }

  var changeButton = $("ownerPasswordChangeButton");
  if (changeButton) {
    changeButton.disabled = false;
    changeButton.textContent = "Save new password";
  }

  var error = $("gmLoginError");
  if (error) error.textContent = "";
}

async function checkGMLogin() {
  try {
    var result = await api("/api/gm/auth/me");

    if (result.authenticated) {
      showGMDashboard();
    } else {
      lockGMDashboard();
    }
  } catch (e) {
    lockGMDashboard();
    $("gmLoginError").textContent =
      "Unable to check your session. Please try again.";
  }
}

function wireGMLogin() {
  var form = $("gmLoginForm");

  if (form) {
    form.addEventListener("submit", async function(e) {
      e.preventDefault();

      var button = $("gmLoginButton");
      var error = $("gmLoginError");
      var email = $("gmEmail").value.trim();
      var password = $("gmPassword").value;

      error.textContent = "";
      button.disabled = true;
      button.textContent = "Checking…";

      try {
        var result = await api("/api/gm/auth/owner-login", {
          method: "POST",
          body: JSON.stringify({
            email: email,
            password: password
          })
        });

        if (result.must_change_password) {
          passwordChangeToken = result.password_change_token;

          $("gmEmail").disabled = true;
          $("gmPassword").disabled = true;
          $("gmPassword").value = "";
          $("ownerPasswordChange").hidden = false;

          button.hidden = true;
          $("ownerNewPassword").focus();
          error.textContent = "Please choose a new password to continue.";
          return;
        }

        $("gmPassword").value = "";
        showGMDashboard();

      } catch (err) {
        error.textContent = err.message || "Login failed.";
      } finally {
        button.disabled = false;
        if (!button.hidden) button.textContent = "Sign in";
      }
    });
  }

  var changeButton = $("ownerPasswordChangeButton");

  if (changeButton) {
    changeButton.addEventListener("click", async function() {
      var error = $("gmLoginError");
      var newPassword = $("ownerNewPassword").value;

      error.textContent = "";

      if (!passwordChangeToken) {
        error.textContent = "Please sign in again.";
        return;
      }

      if (newPassword.length < 10) {
        error.textContent = "Your new password must be at least 10 characters.";
        return;
      }

      changeButton.disabled = true;
      changeButton.textContent = "Saving…";

      try {
        await api("/api/gm/auth/owner-change-password", {
          method: "POST",
          body: JSON.stringify({
            password_change_token: passwordChangeToken,
            new_password: newPassword
          })
        });

        passwordChangeToken = null;
        $("ownerNewPassword").value = "";
        showGMDashboard();

      } catch (err) {
        error.textContent = err.message || "Unable to save the new password.";
      } finally {
        changeButton.disabled = false;
        changeButton.textContent = "Save new password";
      }
    });
  }

  var logout = $("gmLogout");

  if (logout) {
    logout.addEventListener("click", async function() {
      try {
        await api("/api/gm/auth/logout", {
          method: "POST",
          body: "{}"
        });
      } catch (e) {
        console.error("GM logout failed", e);
      }

      lockGMDashboard();
    });
  }

  checkGMLogin();
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", wireGMLogin);
} else {
  wireGMLogin();
}

// Shared helpers for gm_tools.js (loaded after this file).
window.LockinGM = {
  api: api,
  esc: esc,
  toast: toast,
  copy: copy,
  loadData: loadData,
  loadOwnerGames: loadOwnerGames,
  getActiveGame: function() {
    return ACTIVE_GAME;
  },
  activeGameReady: function() {
    return ACTIVE_GAME_READY;
  }
};

})();
