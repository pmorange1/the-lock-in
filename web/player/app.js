(function(){
"use strict";
var TOKEN=null, ME=null, selectedAbility=null;
var $=function(id){return document.getElementById(id);};
function esc(v){return String(v==null?"":v).replace(/&/g,"\u0026amp;").replace(/</g,"\u0026lt;").replace(/>/g,"\u0026gt;").replace(/"/g,"\u0026quot;");}
function toast(msg){var n=$("toast");if(!n)return;n.textContent=msg;n.hidden=false;clearTimeout(toast.t);toast.t=setTimeout(function(){n.hidden=true;},2400);}
async function api(path,opts){
  opts=opts||{};
  var headers=Object.assign({},opts.headers||{});
  if(opts.body!=null && !headers["Content-Type"]) headers["Content-Type"]="application/json";
  if(TOKEN) headers.Authorization="Bearer "+TOKEN;
  var r=await fetch(path,Object.assign({},opts,{headers:headers}));
  var j;try{j=await r.json();}catch(e){j={detail:"Bad response"};}
  if(!r.ok){
    var d=j.detail!=null?j.detail:j.message;
    if(Array.isArray(d)) d=d.map(function(x){return x.msg||JSON.stringify(x);}).join("; ");
    throw new Error(d||("Error "+r.status));
  }
  return j;
}
function tryAutoJoin(){
  var code=((($("caseCode")||{}).value)||"").trim();
  var name=((($("joinName")||{}).value)||"").trim();
  var pin=((($("joinPin")||{}).value)||"").trim();
  if(!code||!name||!pin) return Promise.reject(new Error("Enter case code, name and PIN"));
  return api("/api/auth/join",{method:"POST",body:JSON.stringify({case_code:code,name:name,pin:pin})});
}
function showApp(){
  var join=$("view-join")||$("joinScreen");
  var appv=$("view-app")||$("appScreen");
  if(join) join.hidden=true;
  if(appv) appv.hidden=false;
  document.body.classList.add("is-logged-in"); document.body.classList.remove("is-join");
}
function showJoin(){
  var join=$("view-join")||$("joinScreen");
  var appv=$("view-app")||$("appScreen");
  if(appv) appv.hidden=true;
  if(join) join.hidden=false;
  document.body.classList.remove("is-logged-in"); document.body.classList.add("is-join");
}
async function loadMe(){
  ME=await api("/api/me");
  if($("caseLabel")) $("caseLabel").textContent=ME.case_name||"CASE";
  if($("whoLabel")) $("whoLabel").textContent=ME.name||"—";
  if($("playerIdChip")) $("playerIdChip").hidden=!ME.name;
}
function evidenceKind(e){
  if(e && e.display_kind) return e.display_kind;
  var t=((e&& (e.title||e.text))||"").toLowerCase();
  if(/photo|picture|image|cctv|camera/.test(t)) return "photo";
  if(/log|printout|receipt|ticket|access/.test(t)) return "log";
  if(/note|letter|memo|scrap/.test(t)) return "note";
  if(/glove|key|object|item|kit|envelope|phone/.test(t)) return "object";
  return "print";
}
function kindGlyph(kind){
  if(kind==="photo") return '<svg class="prop" viewBox="0 0 64 64" aria-hidden="true"><rect x="8" y="10" width="48" height="40" rx="2" fill="#2a2420" stroke="#8a6a2f" stroke-width="1.5"/><rect x="12" y="14" width="40" height="28" fill="#1a1512"/><circle cx="22" cy="24" r="4" fill="#6a5a48"/><path d="M12 40l12-10 10 8 8-6 10 8v6H12z" fill="#3d342c"/></svg>';
  if(kind==="log") return '<svg class="prop" viewBox="0 0 64 64" aria-hidden="true"><rect x="18" y="6" width="28" height="52" rx="2" fill="#e8dcc8"/><path d="M22 14h20M22 20h16M22 26h18M22 32h12M22 38h20M22 44h14" stroke="#5c4a32" stroke-width="1.4"/></svg>';
  if(kind==="object") return '<svg class="prop" viewBox="0 0 64 64" aria-hidden="true"><ellipse cx="32" cy="48" rx="22" ry="6" fill="#2a2420"/><rect x="20" y="22" width="24" height="26" rx="3" fill="#3a3228" stroke="#8a6a2f" stroke-width="1"/><rect x="26" y="16" width="12" height="8" rx="1" fill="#b42318"/></svg>';
  if(kind==="note") return '<svg class="prop" viewBox="0 0 64 64" aria-hidden="true"><path d="M14 12h36l-4 40H18z" fill="#f0e6d0"/><path d="M18 20h28M18 28h24M18 36h20" stroke="#8a7355" stroke-width="1.3"/><circle cx="44" cy="14" r="5" fill="#b42318" opacity=".85"/></svg>';
  return '<svg class="prop" viewBox="0 0 64 64" aria-hidden="true"><path d="M16 10h24l12 12v34H16z" fill="#d8cbb0"/><path d="M40 10v12h12" fill="none" stroke="#a89070" stroke-width="1.5"/></svg>';
}
function evidenceCardHtml(e, idx){
  var kind=evidenceKind(e);
  var rel=(e.reliability||"").toLowerCase();
  return '<button type="button" class="ev-card compact" data-ev-idx="'+idx+'">'+
    '<span class="ev-prop">'+kindGlyph(kind)+'</span>'+
    '<div class="ev-meta row-between"><span class="ev-no">#'+esc(String(e.no!=null?e.no:''))+'</span>'+
    (rel?'<span class="ev-rel">'+esc(rel)+'</span>':'')+'</div>'+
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
    if($("homeDay")) $("homeDay").textContent="Day "+day;
    if($("homeSub")) $("homeSub").textContent=(data.case_name||"The house")+(data.date?" · "+data.date:"");
    var locKey=data.location_key||data.case_id||"";
    var hero=$("caseHero"), img=$("caseHeroImg"), venueEl=$("caseHeroVenue");
    var map=(window.LOCKIN_LOCATIONS||{});
    if(hero&&img&&map[locKey]){
      img.src=map[locKey];
      img.alt=data.venue||data.case_name||"Location";
      if(venueEl) venueEl.textContent=data.venue||data.case_name||"";
      hero.hidden=false;
    } else if(hero){ hero.hidden=true; }
    var moods={1:"The house is quiet. That will not last.",2:"Stories are starting to diverge.",3:"Someone is keeping score.",4:"The walls are thinner tonight.",5:"Last chance to decide who you trust."};
    if($("homeMood")) $("homeMood").textContent=moods[day]||moods[1];
    if($("homeWhisper")){ $("homeWhisper").hidden=false; $("homeWhisper").textContent="Keep private notes private until you choose to spend them."; }
    var priv=data.private_items||[], pub=data.public_items||[];
    window.__privateItems=priv; window.__publicItems=pub;
    if($("statPrivate")) $("statPrivate").textContent=String(data.private_count!=null?data.private_count:priv.length);
    if($("statEvidence")) $("statEvidence").textContent=String(pub.length);
    var ph=$("homePrivate");
    if(ph){
      if(!priv.length) ph.innerHTML='<div class="empty-ritual"><p class="eyebrow red">Nothing in your pocket yet</p></div>';
      else ph.innerHTML=priv.slice(0,8).map(function(item){ return '<article class="envelope private-drop" data-open-private="'+esc(item.id)+'"><div class="envelope-flap"></div><div class="envelope-body"><span class="pill pill-accent">SEALED</span><h3 class="card-title">'+esc(item.title||'For you')+'</h3><p class="muted">'+esc(item.preview||'')+'</p></div></article>'; }).join('');
    }
    var fh=$("homeFeed");
    if(fh){
      if(!pub.length) fh.innerHTML='<div class="empty-ritual"><p class="eyebrow">The house has not spoken</p></div>';
      else fh.innerHTML=pub.slice(0,8).map(function(item){ return '<article class="card house-drop" data-open-public="'+esc(item.id)+'"><span class="pill pill-neutral">HOUSE</span><h3 class="card-title">'+esc(item.title||'Update')+'</h3><p class="muted">'+esc(item.preview||'')+'</p></article>'; }).join('');
    }
  }catch(e){ toast(e.message||"Could not load today"); }
}
async function loadDossier(){
  try{
    var d=await api("/api/me/dossier");
    if($("dossierTitle")) $("dossierTitle").textContent=d.role_name||"Your role";
    if($("dossierRole")) $("dossierRole").textContent=d.oneline||"";
    var host=$("dossierStructured"); if(!host) return;
    function bullets(items){ return '<ul>'+(items||[]).map(function(x){return '<li>'+esc(x)+'</li>';}).join('')+'</ul>'; }
    function revealCard(opts){ return '<details class="story-reveal" '+(opts.open?'open':'')+'><summary><span class="story-reveal-label">'+esc(opts.label)+'</span><span class="story-reveal-title">'+esc(opts.title)+'</span></summary><div class="story-reveal-body">'+opts.bodyHtml+'</div></details>'; }
    var parts=[];
    parts.push('<div class="story-hero'+(d.is_killer?' is-killer':'')+'"><p class="eyebrow red">You are</p><h2 class="serif story-role">'+esc(d.role_name||'Unknown')+'</h2></div>');
    if(d.objective) parts.push('<div class="card"><h3>What you want</h3><p>'+esc(d.objective)+'</p></div>');
    if((d.knows||[]).length) parts.push(revealCard({label:'01',title:'What you know',bodyHtml:bullets(d.knows),open:true}));
    if((d.did||[]).length) parts.push(revealCard({label:'02',title:'What you did',bodyHtml:bullets(d.did),open:false}));
    if((d.secret||[]).length) parts.push(revealCard({label:'03',title:'Your secret',bodyHtml:bullets(d.secret),open:false}));
    if((d.abilities||[]).length) parts.push(revealCard({label:'04',title:'Your powers',bodyHtml:bullets(d.abilities),open:false}));
    host.innerHTML=parts.join('');
  }catch(e){ if($("dossierStructured")) $("dossierStructured").innerHTML='<p class="error">'+esc(e.message)+'</p>'; }
}
function closeEvidenceSheet(){ var m=$("evidenceModal"); if(!m) return; m.hidden=true; document.body.classList.remove("sheet-open"); }
function openIntelSheet(item, kind){
  var m=$("evidenceModal"); if(!m||!item) return;
  var isPrivate=kind==="private";
  m.hidden=false;
  if($("sheetProp")) $("sheetProp").innerHTML=isPrivate?'SEALED':'HOUSE';
  if($("sheetNo")) $("sheetNo").textContent=isPrivate?"FOR YOU":"PUBLIC";
  if($("sheetTitle")) $("sheetTitle").textContent=item.title||(isPrivate?"Sealed note":"House post");
  if($("sheetBody")) $("sheetBody").innerHTML="<p>"+esc((item.body||item.preview||"").replace(/\*/g,""))+"</p>";
  document.body.classList.add("sheet-open");
}
function openPrivateSheet(id){ var item=(window.__privateItems||[]).find(function(x){return x.id===id;}); if(item){ if((item.kind||"")==="dossier"){ tab("dossier"); return;} openIntelSheet(item,"private"); } }
function openPublicSheet(id){ var item=(window.__publicItems||[]).find(function(x){return x.id===id;}); if(item) openIntelSheet(item,"house"); }
function openEvidenceSheet(e){
  var m=$("evidenceModal"); if(!m||!e) return;
  m.hidden=false;
  if($("sheetProp")) $("sheetProp").innerHTML=kindGlyph(evidenceKind(e));
  if($("sheetNo")) $("sheetNo").textContent=e.no!=null?("#"+e.no):"";
  if($("sheetRel")) $("sheetRel").textContent=e.reliability||"";
  if($("sheetTitle")) $("sheetTitle").textContent=e.title||"Evidence";
  if($("sheetBody")) $("sheetBody").innerHTML="<p>"+esc(e.text||"")+"</p>";
  document.body.classList.add("sheet-open");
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
function init(){
  document.querySelectorAll(".tabbar .tab, .player-tabs .tab").forEach(function(b){
    b.addEventListener("click", function(){ tab(b.getAttribute("data-tab")); });
  });
  document.body.addEventListener("click", function(e){
    var go=e.target.closest("[data-go]"); if(go){ tab(go.getAttribute("data-go")); return; }
    if(e.target.closest("[data-close-sheet]")){ closeEvidenceSheet(); return; }
    var priv=e.target.closest("[data-open-private]"); if(priv){ openPrivateSheet(priv.getAttribute("data-open-private")); return; }
    var pub=e.target.closest("[data-open-public]"); if(pub){ openPublicSheet(pub.getAttribute("data-open-public")); return; }
    var ev=e.target.closest("[data-ev-idx]");
    if(ev){ var item=(window.__evidence||[])[Number(ev.getAttribute("data-ev-idx"))]; if(item) openEvidenceSheet(item); return; }
    var ab=e.target.closest("[data-ability]");
    if(ab){
      selectedAbility=ab.getAttribute("data-ability");
      if($("abilityRunner")) $("abilityRunner").hidden=false;
      if($("abilityTitle")) $("abilityTitle").textContent=selectedAbility;
    }
  });
  if($("previewAbility")) $("previewAbility").addEventListener("click", function(){ runAbility(true); });
  if($("useAbility")) $("useAbility").addEventListener("click", function(){ runAbility(false); });
  if($("btnJoin")) $("btnJoin").addEventListener("click", async function(){
    try{ await acceptSession(await tryAutoJoin()); }
    catch(err){ if($("joinErr")){ $("joinErr").hidden=false; $("joinErr").textContent=err.message; } }
  });
  if($("btnLogout")) $("btnLogout").addEventListener("click", function(){ TOKEN=null; try{localStorage.removeItem("lockin_token");}catch(e){} showJoin(); });
  if($("btnSuspects")) $("btnSuspects").addEventListener("click", async function(){ try{ var r=await api("/api/me/suspects",{method:"POST",body:JSON.stringify({suspect_a:($("suspectA")||{}).value||"",suspect_b:($("suspectB")||{}).value||""})}); if($("suspectStatus")) $("suspectStatus").textContent=r.message||"Saved"; }catch(e){ if($("suspectStatus")) $("suspectStatus").textContent=e.message; } });
  if($("btnChallenge")) $("btnChallenge").addEventListener("click", async function(){ try{ var r=await api("/api/me/challenge",{method:"POST",body:JSON.stringify({evidence_no:Number(($("challengeNo")||{}).value||0)})}); if($("challengeStatus")) $("challengeStatus").textContent=r.message||"Saved"; }catch(e){ if($("challengeStatus")) $("challengeStatus").textContent=e.message; } });
  if($("btnFinalVote")) $("btnFinalVote").addEventListener("click", async function(){
    try{
      var exposed=[].slice.call(($("finalExposed")&&$("finalExposed").selectedOptions)||[]).map(function(o){return o.value;});
      var r=await api("/api/me/final-vote",{method:"POST",body:JSON.stringify({vote:($("finalVote")||{}).value||"",exposed:exposed,lookout_path:(($("finalLookoutPath")||{}).value)||null})});
      if($("finalStatus")) $("finalStatus").textContent=r.message||"Sealed";
    }catch(e){ if($("finalStatus")) $("finalStatus").textContent=e.message; }
  });
  if($("btnAsk")) $("btnAsk").addEventListener("click", async function(){ try{ var r=await api("/api/me/office-hours",{method:"POST",body:JSON.stringify({question:($("ohQuestion")||{}).value||""})}); if($("ohStatus")) $("ohStatus").textContent=r.reply||r.message||"Sent"; }catch(e){ if($("ohStatus")) $("ohStatus").textContent=e.message; } });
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
