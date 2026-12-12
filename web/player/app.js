(function(){
"use strict";
var TOKEN=null, ME=null, selectedAbility=null;
var $=function(id){return document.getElementById(id);};
function esc(v){return String(v==null?"":v).replace(/&/g,"\u0026amp;").replace(/</g,"\u0026lt;").replace(/>/g,"\u0026gt;").replace(/"/g,"\u0026quot;");}
function toast(msg){var t=$("toast");if(!t)return;t.textContent=msg;t.hidden=false;clearTimeout(toast._t);toast._t=setTimeout(function(){t.hidden=true;},2400);}
function api(path,opts){
  opts=opts||{};
  var headers=Object.assign({"Content-Type":"application/json"},opts.headers||{});
  if(TOKEN) headers.Authorization="Bearer "+TOKEN;
  return fetch(path,Object.assign({},opts,{headers:headers})).then(function(r){
    if(!r.ok) return r.text().then(function(t){var m=t;try{var j=JSON.parse(t);m=j.detail||j.message||t;}catch(e){}throw new Error(m||r.statusText);});
    if(r.status===204) return null;
    return r.json();
  });
}

function showJoin(){
  document.body.classList.remove("app-ready");
  document.body.classList.add("is-join");
  var join=$("view-join");
  var app=$("appShell");
  if(join) join.hidden=false;
  if(app) app.hidden=true;
}

function showApp(){
  document.body.classList.add("app-ready");
  document.body.classList.remove("is-join");
  var join=$("view-join");
  var app=$("appShell");
  if(join) join.hidden=true;
  if(app) app.hidden=false;
}

function evidenceKind(e){
  var k=(e.display_kind||e.kind||"").toLowerCase();
  if(k) return k;
  var t=((e.title||"")+" "+(e.text||"")).toLowerCase();
  if(/photo|polaroid|image|picture|snap/.test(t)) return "photo";
  if(/log|wifi|keycard|access|swipe|door/.test(t)) return "log";
  if(/note|letter|memo|message|envelope|scrap/.test(t)) return "note";
  return "object";
}
function kindGlyph(kind){
  if(kind==="photo") return '<span class="prop prop-polaroid" aria-hidden="true"></span>';
  if(kind==="log") return '<span class="prop prop-log" aria-hidden="true"></span>';
  if(kind==="note") return '<span class="prop prop-note" aria-hidden="true"></span>';
  return '<span class="prop prop-object" aria-hidden="true"></span>';
}
function evidenceCardHtml(e, idx){
  var kind=evidenceKind(e);
  var src=(e.source||"house").toLowerCase();
  var badge="";
  if(src==="private") badge='<span class="ev-badge src-private">PRIVATE</span>';
  else if(src==="find") badge='<span class="ev-badge src-find">FIND</span>';
  var no=e.no!=null?("#"+e.no):"";
  return '<button type="button" class="ev-card compact" data-ev-idx="'+idx+'" data-source="'+esc(src)+'">'+ 
    '<span class="ev-prop">'+kindGlyph(kind)+'</span>'+
    '<div class="ev-meta row-between"><span class="ev-no">'+esc(no)+'</span>'+badge+'</div>'+
    '<span class="ev-title">'+esc(e.title||'Evidence')+'</span>'+
    '<span class="ev-open-hint">Open</span></button>';
}
function tab(name){
  ["home","dossier","evidence","more","abilities","ask","moments","notes"].forEach(function(t){
    var p=$("tab-"+t); if(p) p.hidden=t!==name;
  });
  document.querySelectorAll(".tabbar .tab, .player-tabs .tab").forEach(function(b){
    var t=b.getAttribute("data-tab");
    b.classList.toggle("active", t===name || ((name==="abilities"||name==="ask"||name==="moments"||name==="notes") && t==="more"));
  });
  if(name==="home") loadHome();
  if(name==="dossier") loadDossier();
  if(name==="evidence") loadEvidence();
  if(name==="abilities") loadAbilities();
  if(name==="moments") loadPlayersIntoSelects();
}
async function loadPlayersIntoSelects(){
  try{
    var data=await api("/api/me/players");
    var names=(data.players||data||[]).map(function(p){return typeof p==="string"?p:(p.name||"");}).filter(Boolean);
    var opts='<option value="">Choose…</option>'+names.map(function(n){return '<option value="'+esc(n)+'">'+esc(n)+'</option>';}).join('');
    ["suspectA","suspectB","finalVote","finalExposed"].forEach(function(id){
      var el=$(id); if(!el) return;
      if(id==="finalExposed") el.innerHTML=names.map(function(n){return '<option value="'+esc(n)+'">'+esc(n)+'</option>';}).join('');
      else el.innerHTML=opts;
    });
  }catch(e){}
}
async function loadHome(){
  try{
    var data=await api("/api/public/today");
    var day=data.current_day||1; window.__lockinDay=day;
    var total=data.total_days||5;
    if($("signalProgress")) $("signalProgress").textContent="DAY "+day+" OF "+total;
    document.querySelectorAll(".signal-day").forEach(function(node){
      var signalDay=Number(node.getAttribute("data-signal-day"));
      node.classList.toggle("is-past",signalDay<day);
      node.classList.toggle("is-current",signalDay===day);
    });
   
var locKey=String(data.location_key||data.case_id||"")
  .toLowerCase()
  .replace(/[^a-z0-9]+/g,"")
  .trim();

var locationMap={
  chalet:"chalet",
  cotswolds:"cotswolds",
  fernhill:"cotswolds",
  offsite:"offsite",
  wedding:"wedding"
};

var imageKey=locationMap[locKey]||"";
var venue=data.venue||data.location||"";

var hero=$("caseHero");
if(hero){
  hero.hidden=false;
  hero.setAttribute("data-loc",imageKey||"manor");

  var art=hero.querySelector(".case-hero-art");
  if(art && imageKey){
    art.style.backgroundImage='url("/player/locations/'+imageKey+'.jpg")';
  }

  if($("caseHeroVenue")){
    $("caseHeroVenue").textContent=venue||data.location_key||"The venue";
  }
}
 
    if($("homeDay")) $("homeDay").textContent="Day "+day;
    if($("homeDayBadge")) $("homeDayBadge").textContent="DAY "+day;
    if($("homeSub")) $("homeSub").textContent=data.mood||data.subtitle||"Talk to people. Compare notes. Trust carefully.";
    if($("homeWhisper")){ $("homeWhisper").hidden=false; $("homeWhisper").textContent="Keep private notes private until you choose to spend them."; }
    var priv=data.private_items||[], pub=data.public_items||[];
    window.__privateItems=priv; window.__publicItems=pub;
    if($("statPrivate")) $("statPrivate").textContent=String(data.private_count!=null?data.private_count:priv.length);
    if($("statPublic")) $("statPublic").textContent=String(data.public_count!=null?data.public_count:pub.length);
    var ph=$("homePrivate");
    if(ph){
      if(!priv.length) ph.innerHTML='<div class="empty-ritual"><p class="muted">No sealed drops for you yet.</p></div>';
      else ph.innerHTML=priv.slice(0,8).map(function(item){ return '<article class="envelope private-drop" data-open-private="'+esc(item.id)+'"><div class="envelope-flap"></div><div class="envelope-body"><span class="pill pill-accent">SEALED</span><h3 class="card-title">'+esc(item.title||'For you')+'</h3><p class="muted">'+esc(item.preview||'')+'</p></div></article>'; }).join('');
    }
    var fh=$("homeFeed");
    if(fh){
      if(!pub.length) fh.innerHTML='<div class="empty-ritual"><p class="muted">Public board quiet so far.</p></div>';
      else fh.innerHTML=pub.slice(0,10).map(function(item){ return '<article class="feed-card" data-open-public="'+esc(item.id)+'"><span class="pill">HOUSE</span><h3 class="card-title">'+esc(item.title||'Update')+'</h3><p class="muted">'+esc(item.preview||item.text||'')+'</p></article>'; }).join('');
    }
    var ah=$("homeActions");
    if(ah){
      var actions=[];
      actions.push({title:"Read your private file",sub:"Role, secret, and what only you know",tab:"dossier"});
      if(day>=2) actions.push({title:"Check the evidence board",sub:"House finds + your sealed notes",tab:"evidence"});
      if(day>=3) actions.push({title:"Use a power if you still have one",sub:"Once-per-game abilities",tab:"abilities"});
      if(day>=4) actions.push({title:"Final vote & expose",sub:"Name the Killer when ready",tab:"moments"});
      ah.innerHTML=actions.map(function(a){return '<button type="button" class="action-card" data-go="'+a.tab+'"><b>'+esc(a.title)+'</b><small>'+esc(a.sub)+'</small></button>';}).join('');
    }
  }catch(e){ toast(e.message||"Could not load today"); }
}
function openIntelSheet(item,kind){
  var isPrivate=kind==="private";
  var m=$("intelModal"); if(!m) return;
  m.hidden=false; m.setAttribute("aria-hidden","false");
  if($("intelTitle")) $("intelTitle").textContent=item.title||(isPrivate?"Sealed note":"Update");
  if($("intelBody")) $("intelBody").textContent=item.body||item.text||item.preview||"";
  if($("intelKind")) $("intelKind").textContent=isPrivate?"PRIVATE":"HOUSE";
  document.body.classList.add("sheet-open");
}
function openPrivateSheet(id){ var item=(window.__privateItems||[]).find(function(x){return x.id===id;}); if(item){ if((item.kind||"")==="dossier"){ tab("dossier"); return;} openIntelSheet(item,"private"); } }
function openPublicSheet(id){ var item=(window.__publicItems||[]).find(function(x){return x.id===id;}); if(item) openIntelSheet(item,"house"); }
function closeSheets(){
  ["intelModal","evidenceModal"].forEach(function(id){ var m=$(id); if(m){ m.hidden=true; m.setAttribute("aria-hidden","true"); } });
  document.body.classList.remove("sheet-open");
}
async function loadEvidence(){
  try{
    var list=await api("/api/public/evidence");
    window.__evidence=list||[];
    if($("evidenceCountBadge")) $("evidenceCountBadge").textContent=(list||[]).length+" items";
    var host=$("evidenceList"); if(!host) return;
    if(!(list||[]).length){ host.innerHTML='<div class="empty-ritual"><p class="muted">No evidence released yet.</p></div>'; return; }
    host.innerHTML=list.map(function(e,idx){ return evidenceCardHtml(e, idx); }).join('');
  }catch(e){ if($("evidenceList")) $("evidenceList").innerHTML='<p class="error">'+esc(e.message)+'</p>'; }
}
async function loadAbilities(){
  try{
    var a=await api("/api/me/abilities");
    selectedAbility=null;
    if($("abilityRunner")) $("abilityRunner").hidden=true;
    var host=$("abilityList"); if(!host) return;
    host.innerHTML=(a.abilities||[]).map(function(ab){
      var used=!!ab.used;
      return '<div class="card"><div class="row-between"><b>'+esc(ab.name)+'</b><span class="pill">'+(used?"USED":(ab.limit||"once"))+'</span></div><p class="muted small">'+esc(ab.blurb||'')+'</p>'+(used?'':'<button type="button" class="btn" data-ability="'+esc(ab.key)+'">Select</button>')+'</div>';
    }).join('')||'<p class="muted">No powers listed for your role.</p>';
  }catch(e){ if($("abilityList")) $("abilityList").innerHTML='<p class="error">'+esc(e.message)+'</p>'; }
}
async function runAbility(preview){
  if(!selectedAbility){ toast("Select an ability first"); return; }
  try{
    var res=await api("/api/me/abilities/use",{method:"POST",body:JSON.stringify({key:selectedAbility,arg:(($("abilityArg")||{}).value||""),preview:!!preview})});
    if($("abilityResult")){ $("abilityResult").hidden=false; $("abilityResult").textContent=(res.reply||"")+(res.public?("\n\nPUBLIC:\n"+res.public):""); }
    toast(preview?"Preview ready":"Ability used");
    if(!preview) loadAbilities();
  }catch(err){ toast(err.message||"Ability failed"); }
}
async function finishLogin(){
  try{ TOKEN=localStorage.getItem("lockin_token"); }catch(e){ TOKEN=null; }
  if(!TOKEN){ showJoin(); return; }
  try{ await loadMe(); showApp(); tab("home"); }
  catch(e){ TOKEN=null; try{localStorage.removeItem("lockin_token");}catch(x){} showJoin(); }
}
function acceptSession(res){
  TOKEN=res.token;
  try{localStorage.setItem("lockin_token",TOKEN);}catch(e){}
  return loadMe().then(function(){ showApp(); tab("home"); toast("Welcome"+(ME&&ME.name?", "+ME.name:"")); });
}
async function loadMe(){
  ME=await api("/api/me");
  if($("meName")) $("meName").textContent=ME.name||"";
  if($("meRole")) $("meRole").textContent=ME.role||"";
  return ME;
}

async function loadDossier(){
  try{
    var d=await api("/api/me/dossier");
    if($("dossierTitle")) $("dossierTitle").textContent=d.title||"Your dossier";
    if($("dossierRole")) $("dossierRole").textContent=d.role||(ME&&ME.role)||"";

    var host=$("dossierStructured");
    if(!host) return;

    var blocks=d.blocks||d.sections||[];

    if(blocks.length){
      host.innerHTML=blocks.map(function(b,i){
        var title=esc(b.title||("Section "+(i+1)));
        var body=esc(b.body||b.text||"");
        var secret=/secret|private|objective|motive/i.test(title);

        return '<details class="dossier-section" '+(i===0?'open':'')+'>'+
          '<summary><span>'+title+'</span><small>'+(secret?'EYES ONLY':'OPEN FILE')+'</small></summary>'+
          '<div class="dossier-section-body">'+body+'</div>'+
        '</details>';
      }).join("");
    }else{
      var body=esc(d.body||d.text||"No private file has been released yet.");
      host.innerHTML='<details class="dossier-section" open>'+
        '<summary><span>Your private file</span><small>EYES ONLY</small></summary>'+
        '<div class="dossier-section-body">'+body+'</div>'+
      '</details>';
    }
  }catch(e){
    if($("dossierStructured")){
      $("dossierStructured").innerHTML='<p class="error">'+esc(e.message)+'</p>';
    }
  }
}

function tryAutoJoin(){
  var code=($("caseCode")||{}).value||"";
  var name=($("joinName")||{}).value||"";
  var pin=($("joinPin")||{}).value||"";
  if(!code||!name||!pin) return Promise.reject(new Error("Enter code, name, and PIN"));
  return api("/api/auth/join",{method:"POST",body:JSON.stringify({case_code:code,name:name,pin:pin})});
}
function init(){
  document.body.addEventListener("click",function(e){
    var t=e.target.closest("[data-tab]"); if(t){ tab(t.getAttribute("data-tab")); return; }
    var go=e.target.closest("[data-go]"); if(go){ tab(go.getAttribute("data-go")); return; }
    var priv=e.target.closest("[data-open-private]"); if(priv){ openPrivateSheet(priv.getAttribute("data-open-private")); return; }
    var pub=e.target.closest("[data-open-public]"); if(pub){ openPublicSheet(pub.getAttribute("data-open-public")); return; }
    var ev=e.target.closest("[data-ev-idx]"); if(ev){
      var idx=Number(ev.getAttribute("data-ev-idx"));
      var item=(window.__evidence||[])[idx];
      if(item){
        var m=$("evidenceModal"); if(m){ m.hidden=false; m.setAttribute("aria-hidden","false");
          if($("evModalTitle")) $("evModalTitle").textContent=item.title||"Evidence";
          if($("evModalBody")) $("evModalBody").textContent=item.text||"";
          if($("evModalMeta")) $("evModalMeta").textContent=[item.source,item.reliability,item.day?("Day "+item.day):""].filter(Boolean).join(" · ");
          document.body.classList.add("sheet-open");
        }
      }
      return;
    }
    var ab=e.target.closest("[data-ability]"); if(ab){
      selectedAbility=ab.getAttribute("data-ability");
      if($("abilityRunner")) $("abilityRunner").hidden=false;
      if($("abilityArg")) $("abilityArg").value="";
      if($("abilityResult")) $("abilityResult").hidden=true;
      return;
    }
    if(e.target.closest("[data-close-sheet]")){ closeSheets(); return; }
  });
  if($("btnJoin")) $("btnJoin").addEventListener("click",function(){
    tryAutoJoin().then(acceptSession).catch(function(err){ if($("joinErr")){ $("joinErr").hidden=false; $("joinErr").textContent=err.message||"Join failed"; } });
  });
  if($("btnLogout")) $("btnLogout").addEventListener("click",function(){ TOKEN=null; try{localStorage.removeItem("lockin_token");}catch(e){} showJoin(); });
  if($("btnAbilityRun")) $("btnAbilityRun").addEventListener("click",function(){ runAbility(false); });
  if($("btnAbilityPreview")) $("btnAbilityPreview").addEventListener("click",function(){ runAbility(true); });
  if($("btnSubmitSuspects")) $("btnSubmitSuspects").addEventListener("click",async function(){
    try{ await api("/api/me/suspects",{method:"POST",body:JSON.stringify({suspect_a:($("suspectA")||{}).value||"",suspect_b:($("suspectB")||{}).value||""})}); toast("Suspects recorded"); }catch(e){ toast(e.message); }
  });
  if($("btnFinalVote")) $("btnFinalVote").addEventListener("click",async function(){
    try{ await api("/api/me/final",{method:"POST",body:JSON.stringify({vote:($("finalVote")||{}).value||"",exposed:($("finalExposed")||{}).value||"",lookout_path:($("finalLookoutPath")||{}).value||""})}); toast("Final vote submitted"); }catch(e){ toast(e.message); }
  });
  if($("btnOfficeHours")) $("btnOfficeHours").addEventListener("click",async function(){
    try{ var r=await api("/api/me/office-hours",{method:"POST",body:JSON.stringify({question:($("ohQuestion")||{}).value||""})}); if($("ohStatus")) $("ohStatus").textContent=r.reply||r.message||"Sent"; }catch(e){ if($("ohStatus")) $("ohStatus").textContent=e.message; }
  });
  try{
    var q=new URLSearchParams(location.search);
    if(q.get("code") && $("caseCode")) $("caseCode").value=q.get("code")||"";
    if(q.get("name") && $("joinName")) $("joinName").value=q.get("name")||"";
    if(q.get("pin") && $("joinPin")) $("joinPin").value=q.get("pin")||"";
    var shortId=(q.get("i")||q.get("invite")||"").trim().toLowerCase();
    if(shortId){
      showJoin();
      if($("joinStatus")){ $("joinStatus").hidden=false; $("joinStatus").textContent="Opening your invite…"; }
      api("/api/auth/invite?i="+encodeURIComponent(shortId),{method:"POST",body:"{}"}).then(function(res){
        if($("joinStatus")) $("joinStatus").hidden=true;
        return acceptSession(res);
      }).catch(function(err){
        if($("joinStatus")) $("joinStatus").hidden=true;
        if($("joinErr")){ $("joinErr").hidden=false; $("joinErr").textContent=err.message||"Could not open invite"; }
      });
      return;
    }
    if(q.get("token")){
      showJoin();
      api("/api/auth/magic?token="+encodeURIComponent(q.get("token")),{method:"POST",body:"{}"}).then(acceptSession).catch(function(){
        tryAutoJoin().then(acceptSession).catch(function(e2){
          if($("joinErr")){ $("joinErr").hidden=false; $("joinErr").textContent=e2.message||"Login failed"; }
          showJoin();
        });
      });
      return;
    }
  }catch(e){}
  document.querySelectorAll("[data-ev-filter]").forEach(function(b){
    b.addEventListener("click",function(){
      document.querySelectorAll("[data-ev-filter]").forEach(function(x){x.classList.remove("active");});
      b.classList.add("active");
      var list=window.__evidence||[];
      var filter=b.getAttribute("data-ev-filter");
      var host=$("evidenceList"); if(!host) return;
      var filtered=list.filter(function(e){
        if(filter==="all") return true;
        var src=(e.source||"house").toLowerCase();
        if(filter==="house") return src==="house";
        if(filter==="private") return src==="private";
        if(filter==="find") return src==="find";
        var rel=(e.reliability||"").toLowerCase();
        if(filter==="solid") return rel==="solid";
        if(filter==="unclear") return rel==="unclear"||rel==="soft"||rel==="rumour";
        return true;
      });
      host.innerHTML=filtered.length?filtered.map(function(e){ return evidenceCardHtml(e, list.indexOf(e)); }).join(''):'<div class="empty-ritual"><p class="muted">Nothing matches.</p></div>';
    });
  });
  finishLogin();
}
if(document.readyState==="loading") document.addEventListener("DOMContentLoaded",init); else init();
})();
