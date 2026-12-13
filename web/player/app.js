(function(){
"use strict";
var TOKEN=null, ME=null, selectedAbility=null;
var $=function(id){return document.getElementById(id);};
function esc(s){return String(s==null?"":s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");}
function fmt(s){return esc(s).replace(/\n/g,"<br>").replace(/\*(.*?)\*/g,"<b>$1</b>");}
function toast(msg){var el=$("toast");if(!el)return;el.hidden=false;el.textContent=String(msg||"");clearTimeout(el._t);el._t=setTimeout(function(){el.hidden=true;},3200);}
async function api(path,opts){opts=opts||{};var headers=Object.assign({"Content-Type":"application/json"},opts.headers||{});if(TOKEN)headers.Authorization="Bearer "+TOKEN;var res=await fetch(path,Object.assign({},opts,{headers:headers}));var text=await res.text();var data=null;try{data=JSON.parse(text);}catch(e){}if(!res.ok){var msg=(data&&(data.detail||data.message))||text||res.statusText;if(typeof msg==="object")msg=JSON.stringify(msg);throw new Error(String(msg));}return data;}
function showJoin(){document.body.classList.add("is-join");if($("view-join"))$("view-join").hidden=false;if($("appShell"))$("appShell").hidden=true;}
function showApp(){document.body.classList.remove("is-join");if($("view-join"))$("view-join").hidden=true;if($("appShell"))$("appShell").hidden=false;}
function tab(name){["home","dossier","evidence","more","abilities","ask","moments","notebook"].forEach(function(t){var p=$("tab-"+t);if(p)p.hidden=t!==name;});document.querySelectorAll(".tabbar .tab").forEach(function(b){b.classList.toggle("active",b.getAttribute("data-tab")===name);});if(name==="home")loadHome();if(name==="dossier")loadDossier();if(name==="evidence")loadEvidence();if(name==="abilities")loadAbilities();if(name==="moments")loadMoments();if(name==="ask")loadAsk();}
async function loadMe(){ME=await api("/api/me");if($("meName"))$("meName").textContent=ME.name||"—";if($("meRole"))$("meRole").textContent=ME.role_name||ME.role||"";var badge=$("playerIdBadge");if(badge)badge.textContent=ME.id_no||ME.lock_id||("ID #"+(ME.id||"—"));window.ME=ME;}
async function loadHome(){try{var data=await api("/api/me/home");var day=data.day||data.game_day||1;var total=data.total_days||5;if($("homeDay"))$("homeDay").textContent="Day "+day;if($("homeDayBadge"))$("homeDayBadge").textContent="DAY "+day;if($("homeDayNum"))$("homeDayNum").textContent=String(day);if($("homeDayTitle"))$("homeDayTitle").textContent="Day "+day;if($("homeSub"))$("homeSub").textContent=data.mood||data.subtitle||"Talk to people. Compare notes. Trust carefully.";if($("homeSummary")){var sumParts=[];if(data.mood)sumParts.push("<p>"+esc(data.mood)+"</p>");if(data.subtitle)sumParts.push("<p>"+esc(data.subtitle)+"</p>");var pubItems=data.public_items||[];if(pubItems.length){sumParts.push("<p><b>On the board today</b></p><ul>"+pubItems.slice(0,5).map(function(it){return "<li>"+esc(it.title||it.preview||"Update")+"</li>";}).join("")+"</ul>");}if(!sumParts.length)sumParts.push("<p>No public brief yet for this day. Check Evidence when the house posts, and keep your sealed files private.</p>");$("homeSummary").innerHTML=sumParts.join("");}if($("scenarioBlurb")&&(data.venue||data.location||data.case_name)){$("scenarioBlurb").textContent="You are locked into "+(data.venue||data.location||data.case_name)+". A death occurred overnight. Someone in the house is the Killer.";}var hero=$("caseHero");if(hero){hero.hidden=false;var art=hero.querySelector(".case-hero-art");if(art&&!art.style.backgroundImage){art.style.backgroundImage='url("/player/images/evidence/Manor.house.jpg")';art.style.backgroundSize="cover";art.style.backgroundPosition="center 40%";}if($("caseHeroVenue"))$("caseHeroVenue").textContent=data.venue||data.location||"";}window.__privateItems=data.private_items||[];window.__publicItems=data.public_items||[];}catch(e){if($("homeSummary"))$("homeSummary").innerHTML='<p class="error">'+esc(e.message)+'</p>';}}
async function loadDossier(){try{var d=await api("/api/me/dossier");var x=d.dossier||{};if($("dossierRole"))$("dossierRole").textContent=[d.name,x.lock_id?("Smart-lock "+x.lock_id):"",d.is_killer?"You are the Killer":""].filter(Boolean).join(" · ");var host=$("dossierStructured");if(!host)return;if(!d.oneline&&!(d.knows||[]).length){host.innerHTML='<details class="dossier-section" open><summary><span>Your private file</span><small>EYES ONLY</small></summary><div class="dossier-section-body">'+fmt(d.text||"No private file has been released yet.")+'</div></details>';return;}var html='';html+='<div class="card dossier-lede'+(d.is_killer?' is-killer':'')+'">'+'<div class="dossier-block"><p class="eyebrow red">IN ONE LINE</p><p class="dossier-oneline">'+fmt(d.oneline||"")+'</p></div>'+(d.objective?'<div class="dossier-block dossier-objective"><p class="eyebrow">WHAT YOU WANT</p><p class="dossier-want">'+fmt(d.objective)+'</p></div>':'')+'</div>';function section(title,tag,body,open){return '<details class="dossier-section"'+(open?' open':'')+'><summary><span>'+esc(title)+'</span><small>'+esc(tag)+'</small></summary><div class="dossier-section-body">'+body+'</div></details>';}function list(items){return '<ul class="dossier-list">'+(items||[]).map(function(x){return '<li>'+fmt(x)+'</li>';}).join('')+'</ul>';}if((d.knows||[]).length)html+=section("What you know","SHAREABLE",list(d.knows),true);if((d.did||[]).length)html+=section("What you did that night","EYES ONLY",list(d.did),false);if((d.secret||[]).length)html+=section("Your secret","KEEP HIDDEN",list(d.secret),false);if((d.abilities||[]).length)html+=section("Your powers","USE IN MORE",list(d.abilities)+'<button type="button" class="btn secondary" data-go="abilities">Open your powers</button>',false);host.innerHTML=html;}catch(e){if($("dossierStructured"))$("dossierStructured").innerHTML='<p class="error">'+esc(e.message)+'</p>';}}
async function loadEvidence(){try{var data=await api("/api/me/evidence");var items=data.evidence||data.items||[];window.__evidence=items;var filter=(document.querySelector("[data-ev-filter].active")||{}).getAttribute?document.querySelector("[data-ev-filter].active").getAttribute("data-ev-filter"):"all";var host=$("evidenceList");if(!host)return;var filtered=items.filter(function(e){var src=(e.source||e.reliability||"").toLowerCase();if(filter==="all")return true;if(filter==="house")return src==="house"||src==="public"||(!src)||src==="reliable";if(filter==="private")return src==="private";if(filter==="find")return src==="find"||src==="finds";return true;});if($("evidenceCountBadge"))$("evidenceCountBadge").textContent=String(filtered.length);host.innerHTML=filtered.map(function(e,i){var src=(e.source||e.reliability||"house").toLowerCase();var isPriv=src==="private";var idx=items.indexOf(e);return '<button type="button" class="ev-card'+(isPriv?' is-private':'')+'" data-source="'+esc(src)+'" data-ev-idx="'+idx+'">'+(isPriv?'<span class="top-secret-stamp">Top Secret</span>':'')+'<div class="exhibit-thumb">'+(e.image&&!isPriv?'<img src="'+esc(e.image)+'" alt="">':'')+'</div><h3 class="ev-title">'+esc(e.title||"Exhibit")+'</h3><p class="muted small">'+esc(src.toUpperCase())+(e.day?' · DAY '+e.day:'')+'</p></button>';}).join('')||'<p class="muted">No evidence on the board yet.</p>';}catch(e){if($("evidenceList"))$("evidenceList").innerHTML='<p class="error">'+esc(e.message)+'</p>';}}
async function loadAbilities(){try{var a=await api("/api/me/abilities");selectedAbility=null;if($("abilityRunner"))$("abilityRunner").hidden=true;var host=$("abilityList");if(!host)return;host.innerHTML=(a.abilities||[]).map(function(ab){var used=!!ab.used;return '<div class="card"><div class="row-between"><b>'+esc(ab.name)+'</b><span class="pill">'+(used?"USED":(ab.limit||"once"))+'</span></div><p class="muted small">'+esc(ab.blurb||'')+'</p>'+(used?'':'<button type="button" class="btn" data-ability="'+esc(ab.key)+'">Select</button>')+'</div>';}).join('')||'<p class="muted">No powers listed for your role.</p>';}catch(e){if($("abilityList"))$("abilityList").innerHTML='<p class="error">'+esc(e.message)+'</p>';}}
async function runAbility(preview){if(!selectedAbility){toast("Select an ability first");return;}try{var res=await api("/api/me/abilities/use",{method:"POST",body:JSON.stringify({key:selectedAbility,arg:(($("abilityArg")||{}).value||""),preview:!!preview})});if($("abilityResult")){$("abilityResult").hidden=false;$("abilityResult").innerHTML=fmt(res.reply||"")+(res.public?('<p class="eyebrow red" style="margin-top:.8rem">POSTED TO THE GROUP</p>'+fmt(res.public)):"");}toast(preview?"Preview ready":"Ability used");if(!preview)loadAbilities();}catch(err){toast(err.message||"Ability failed");if($("abilityResult")){$("abilityResult").hidden=false;$("abilityResult").innerHTML='<p class="error">'+esc(err.message)+'</p>';}}}
async function loadMoments(){try{var players=await api("/api/me/players");var opts=(players.players||players||[]).map(function(p){var n=p.name||p;return '<option value="'+esc(n)+'">'+esc(n)+'</option>';}).join('');["suspectA","suspectB","finalVote"].forEach(function(id){if($(id))$(id).innerHTML='<option value="">Choose…</option>'+opts;});}catch(e){}}
async function loadAsk(){try{var oh=await api("/api/me/office-hours");if($("ohRemaining"))$("ohRemaining").textContent=(oh.remaining!=null?oh.remaining:"?")+" left";var h=$("ohHistory");if(h)h.innerHTML=(oh.history||[]).map(function(x){return '<div class="card"><b>Q:</b> '+esc(x.question||"")+'<br><b>A:</b> '+fmt(x.answer||x.reply||"Pending")+'</div>';}).join('')||'<p class="muted">No questions yet.</p>';}catch(e){}}
function init(){document.body.addEventListener("click",function(e){var t=e.target.closest("[data-tab]");if(t){tab(t.getAttribute("data-tab"));return;}var go=e.target.closest("[data-go]");if(go){tab(go.getAttribute("data-go"));return;}var ab=e.target.closest("[data-ability]");if(ab){selectedAbility=ab.getAttribute("data-ability");if($("abilityRunner"))$("abilityRunner").hidden=false;if($("abilityArg"))$("abilityArg").value="";if($("abilityResult"))$("abilityResult").hidden=true;return;}var ev=e.target.closest("[data-ev-idx]");if(ev){var idx=Number(ev.getAttribute("data-ev-idx"));var item=(window.__evidence||[])[idx];if(item){var m=$("evidenceModal");if(m){m.hidden=false;m.setAttribute("aria-hidden","false");if($("evModalTitle"))$("evModalTitle").textContent=item.title||"Evidence";if($("evModalBody"))$("evModalBody").innerHTML=fmt(item.text||"");if($("evModalMeta"))$("evModalMeta").textContent=(item.source||"EXHIBIT").toUpperCase();document.body.classList.add("sheet-open");}}return;}if(e.target.closest("[data-close-sheet]")){document.querySelectorAll(".sheet-modal").forEach(function(m){m.hidden=true;m.setAttribute("aria-hidden","true");});document.body.classList.remove("sheet-open");return;}});document.querySelectorAll("[data-ev-filter]").forEach(function(b){b.addEventListener("click",function(){document.querySelectorAll("[data-ev-filter]").forEach(function(x){x.classList.remove("active");});b.classList.add("active");loadEvidence();});});if($("btnJoin"))$("btnJoin").addEventListener("click",async function(){try{var code=($("caseCode")||{}).value||"";var name=($("joinName")||{}).value||"";var pin=($("joinPin")||{}).value||"";var r=await api("/api/auth/join",{method:"POST",body:JSON.stringify({case_code:code,name:name,pin:pin})});TOKEN=r.token||r.access_token;try{localStorage.setItem("lockin_token",TOKEN);}catch(e){}await loadMe();showApp();tab("home");}catch(err){if($("joinErr")){$("joinErr").hidden=false;$("joinErr").textContent=err.message||"Join failed";}}});if($("btnLogout"))$("btnLogout").addEventListener("click",function(){TOKEN=null;try{localStorage.removeItem("lockin_token");}catch(e){}showJoin();});if($("btnAbilityRun"))$("btnAbilityRun").addEventListener("click",function(){runAbility(false);});if($("btnAbilityPreview"))$("btnAbilityPreview").addEventListener("click",function(){runAbility(true);});if($("btnOfficeHours"))$("btnOfficeHours").addEventListener("click",async function(){try{var r=await api("/api/me/office-hours",{method:"POST",body:JSON.stringify({question:($("ohQuestion")||{}).value||""})});if($("ohStatus"))$("ohStatus").textContent=r.reply||r.message||"Sent";if($("ohQuestion"))$("ohQuestion").value="";loadAsk();}catch(e){if($("ohStatus"))$("ohStatus").textContent=e.message;}});if($("btnSubmitSuspects"))$("btnSubmitSuspects").addEventListener("click",async function(){try{await api("/api/me/suspects",{method:"POST",body:JSON.stringify({suspect_a:($("suspectA")||{}).value||"",suspect_b:($("suspectB")||{}).value||""})});toast("Suspects recorded");}catch(e){toast(e.message);}});
var q = new URLSearchParams(location.search);
var invite = q.get("i");
var t = q.get("token") || q.get("t");
var code = q.get("code") || q.get("case_code");

if (code && $("caseCode")) $("caseCode").value = code;
if (q.get("name") && $("joinName")) $("joinName").value = q.get("name");
if (q.get("pin") && $("joinPin")) $("joinPin").value = q.get("pin");

function cleanInviteUrl() {
  try {
    var u = new URL(location.href);
    ["i","token","t","code","case_code","name","pin"].forEach(function(k) {
      u.searchParams.delete(k);
    });
    history.replaceState({}, document.title, u.pathname + u.search + u.hash);
  } catch(e) {}
}

async function enterWithToken(token) {
  if (!token) throw new Error("No login token was returned.");
  TOKEN = token;
  try { localStorage.setItem("lockin_token", TOKEN); } catch(e) {}
  await loadMe();
  cleanInviteUrl();
  showApp();
  tab("home");
}

if (invite) {
  showJoin();
  if ($("joinStatus")) {
    $("joinStatus").hidden = false;
    $("joinStatus").textContent = "Opening your personal invite…";
  }

  api("/api/auth/invite?i=" + encodeURIComponent(invite), {
    method: "POST",
    body: JSON.stringify({})
  }).then(function(r) {
    return enterWithToken(r.token);
  }).catch(function(err) {
    if ($("joinStatus")) $("joinStatus").hidden = true;
    if ($("joinErr")) {
      $("joinErr").hidden = false;
      $("joinErr").textContent = err.message || "Invite invalid or expired. Ask the GM for a fresh link.";
    }
  });

} else if (t) {
  enterWithToken(t).catch(function(err) {
    showJoin();
    if ($("joinErr")) {
      $("joinErr").hidden = false;
      $("joinErr").textContent = err.message || "Login link invalid. Please enter your details.";
    }
  });

} else {
  try { TOKEN = localStorage.getItem("lockin_token"); } catch(e) { TOKEN = null; }

  if (TOKEN) {
    loadMe().then(function() {
      showApp();
      tab("home");
    }).catch(function() {
      TOKEN = null;
      try { localStorage.removeItem("lockin_token"); } catch(e) {}
      showJoin();
    });
  } else {
    showJoin();
  }
}

if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();
})();
