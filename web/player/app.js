(function(){
"use strict";
var TOKEN=null, ME=null, selectedAbility=null;
var $=function(id){return document.getElementById(id);};
function esc(v){return String(v==null?"":v).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;");}
function toast(msg){var t=$("toast");if(!t)return;t.textContent=msg;t.hidden=false;clearTimeout(toast._tm);toast._tm=setTimeout(function(){t.hidden=true;},2800);}
async function api(path,opts){
  opts=opts||{};
  var headers=Object.assign({"Content-Type":"application/json"},opts.headers||{});
  if(TOKEN) headers.Authorization="Bearer "+TOKEN;
  var r=await fetch(path,Object.assign({},opts,{headers:headers}));
  var j;try{j=await r.json();}catch(e){j={detail:"Bad response"};}
  if(!r.ok) throw new Error(j.detail||j.message||("Error "+r.status));
  return j;
}
function evidenceKind(e){
  if(e && e.display_kind) return e.display_kind;
  var blob=((e&&e.title)||"")+" "+((e&&e.text)||"");
  blob=blob.toLowerCase();
  if(/camera|cctv|photo|image|footage|offline|video/.test(blob)) return "photo";
  if(/door|tap|beep|access|wifi|log|reboot|pin|keypad|entry/.test(blob)) return "log";
  if(/glove|coaster|bottle|keycard|found|plant|nitrile|dropper/.test(blob)) return "object";
  if(/said|claim|statement|rumour|testimony|told/.test(blob)) return "note";
  return "print";
}
function kindGlyph(kind){
  if(kind==="photo") return '<svg class="prop" viewBox="0 0 64 64" aria-hidden="true"><rect x="8" y="10" width="48" height="40" rx="2" fill="#2a2420" stroke="#c9a227" stroke-width="1.5"/><rect x="12" y="14" width="40" height="28" fill="#1a1512"/><circle cx="22" cy="24" r="4" fill="#6a5a48"/><path d="M12 40l12-10 10 8 8-6 10 8v6H12z" fill="#3d342c"/></svg>';
  if(kind==="log") return '<svg class="prop" viewBox="0 0 64 64" aria-hidden="true"><rect x="18" y="6" width="28" height="52" rx="2" fill="#e8dcc8"/><path d="M22 14h20M22 20h16M22 26h18M22 32h12M22 38h20M22 44h14" stroke="#5c4a32" stroke-width="1.4"/></svg>';
  if(kind==="object") return '<svg class="prop" viewBox="0 0 64 64" aria-hidden="true"><ellipse cx="32" cy="48" rx="22" ry="6" fill="#2a2420"/><rect x="20" y="22" width="24" height="26" rx="3" fill="#3a3228" stroke="#c9a227" stroke-width="1"/><rect x="26" y="16" width="12" height="8" rx="1" fill="#d4543c"/></svg>';
  if(kind==="note") return '<svg class="prop" viewBox="0 0 64 64" aria-hidden="true"><path d="M14 12h36l-4 40H18z" fill="#f0e6d0"/><path d="M18 20h28M18 28h24M18 36h20" stroke="#8a7355" stroke-width="1.3"/><circle cx="44" cy="14" r="5" fill="#d4543c" opacity=".85"/></svg>';
  return '<svg class="prop" viewBox="0 0 64 64" aria-hidden="true"><path d="M16 10h24l12 12v34H16z" fill="#d8cbb0"/><path d="M40 10v12h12" fill="none" stroke="#a89070" stroke-width="1.5"/></svg>';
}
function emptyArt(kind){
  if(kind==="private") return '<svg class="empty-art" viewBox="0 0 120 72" aria-hidden="true"><rect x="20" y="22" width="80" height="40" rx="3" fill="#2a221c" stroke="#c9a227" stroke-width="1.2"/><path d="M20 28l40 22 40-22" fill="none" stroke="#d4543c" stroke-width="1.4"/></svg>';
  if(kind==="house") return '<svg class="empty-art" viewBox="0 0 120 72" aria-hidden="true"><rect x="10" y="30" width="100" height="8" rx="2" fill="#2a2420"/><circle cx="30" cy="34" r="3" fill="#5a4a38"/><circle cx="60" cy="34" r="3" fill="#5a4a38"/><circle cx="90" cy="34" r="3" fill="#5a4a38"/></svg>';
  if(kind==="board") return '<svg class="empty-art" viewBox="0 0 120 72" aria-hidden="true"><rect x="18" y="14" width="84" height="48" rx="2" fill="#1f1a16" stroke="#3f392f"/></svg>';
  return '';
}
function cleanAbility(s){
  s=String(s||"");
  s=s.replace(/Use:\s*DM the Archivist[`\s]*ABILITY\s+[\w]+[`\s]*/gi,"Use from Powers.");
  s=s.replace(/Use:\s*DM the Archivist[^.]*\.?/gi,"Use from Powers.");
  return s;
}
var TABS=["home","dossier","evidence","more","investigation","ask","abilities","moments"];
var PRIMARY_TABS=["home","dossier","evidence","more"];
function tab(name){
  TABS.forEach(function(t){ var panel=$("tab-"+t); if(panel) panel.hidden=t!==name; });
  var primary = PRIMARY_TABS.indexOf(name)>=0 ? name : "more";
  document.querySelectorAll("#playerTabs .tab").forEach(function(b){
    var on=b.getAttribute("data-tab")===primary;
    b.classList.toggle("active",on);
    b.setAttribute("aria-selected",on?"true":"false");
  });
  if(name==="dossier") loadDossier();
  if(name==="evidence") loadEvidence();
  if(name==="moments"){ loadPlayers(); loadFinalVote(); applyMomentFocus(window.__lockinDay||1); }
  if(name==="home") loadHome();
  if(name==="ask") loadAsk();
  if(name==="abilities") loadAbilities();
  if(name==="investigation") loadNotes();
}
function applyMomentFocus(day){
  document.querySelectorAll("#tab-moments .moment-card").forEach(function(c){
    var m=Number(c.getAttribute("data-moment")||0);
    c.style.opacity = (!m || m===day || day>=5) ? "1" : ".55";
  });
}
function showApp(){
  $("view-join").hidden=true; $("view-app").hidden=false;
  document.body.classList.add("is-logged-in"); document.body.classList.remove("is-join");
}
function showJoin(){
  $("view-app").hidden=true; $("view-join").hidden=false;
  document.body.classList.remove("is-logged-in"); document.body.classList.add("is-join");
}
async function loadMe(){
  ME=await api("/api/me");
  if($("caseLabel")) $("caseLabel").textContent=ME.case_name||"CASE";
  if($("whoLabel")) $("whoLabel").textContent=ME.name+(ME.is_archivist?" · Archivist":"");
}
async function loadHome(){
  try{
    var data=await api("/api/public/today");
    var day=data.current_day||1; window.__lockinDay=day;
    var total=data.total_days||5;
    
var progressLabel=$("signalProgress");
if(progressLabel){
  progressLabel.textContent="DAY "+day+" OF "+total;
}
document.querySelectorAll(".signal-day").forEach(function(node){
  var signalDay=Number(node.getAttribute("data-signal-day"));
  node.classList.toggle("is-past",signalDay<day);
  node.classList.toggle("is-current",signalDay===day);
  node.classList.toggle("is-future",signalDay>day);
  if(signalDay===day){
    node.setAttribute("aria-current","step");
  }else{
    node.removeAttribute("aria-current");
  }
});

    var remain=Math.max(0, total-day);
    if($("homeDay")){
      if(remain===0) $("homeDay").textContent="Final day";
      else if(remain===1) $("homeDay").textContent="One day remains";
      else $("homeDay").textContent=remain+" days remain";
    }
    if($("homeDayBadge")){ $("homeDayBadge").textContent="DAY "+day; $("homeDayBadge").hidden=false; }
    if($("homeSub")) $("homeSub").textContent=(data.case_name||"The house")+(data.date?" · "+data.date:"");
    var moods={1:["The house is quiet. That will not last.","Everyone is still performing politeness."],2:["Stories are starting to diverge.","Someone smiled too long at breakfast."],3:["Someone is keeping score.","Trust is becoming a limited resource."],4:["The walls are thinner tonight.","Late evidence always arrives with an agenda."],5:["Last chance to decide who you trust.","The house is waiting for a name."]};
    var pool=moods[day]||moods[1];
    if($("homeMood")) $("homeMood").textContent=pool[Math.floor(Math.random()*pool.length)];
    var social={1:{title:"Find out who was near Door 1.",body:"Ask two people where they were after midnight.",tab:"dossier",cta:"Read your story first"},2:{title:"Compare one public fact face to face.",body:"Pick a single piece of evidence and walk it around the room.",tab:"evidence",cta:"Open the board"},3:{title:"Name two people you distrust — then defend it out loud.",body:"The argument is the game.",tab:"moments",cta:"When you are ready"},4:{title:"Challenge one story before the board hardens.",body:"Which account of Door 1 feels rehearsed?",tab:"moments",cta:"Open votes"},5:{title:"Say the name you believe.",body:"Seal a ballot when you are ready.",tab:"moments",cta:"Open the ballot"}};
    var sp=social[day]||social[1];
    if((data.private_count||0)>0 && day<=2){ sp={title:"You are holding private knowledge.",body:"Read it alone. Then decide who is safe to test with a fraction of it.",tab:"home",cta:null}; }
    if($("nextMoveTitle")) $("nextMoveTitle").textContent=sp.title;
    if($("nextMoveBody")) $("nextMoveBody").textContent=sp.body;
    var nbtn=$("nextMoveBtn");
    if(nbtn){
      if(sp.tab && sp.tab!=="home" && sp.cta){ nbtn.hidden=false; nbtn.textContent=sp.cta; nbtn.onclick=function(){ tab(sp.tab); }; }
      else nbtn.hidden=true;
    }
    var whispers={1:["Do not announce your role.","Ask where people slept."],2:["Trade one observation, not your whole theory.","Evidence is not the same as truth."],3:["Silence is also a vote.","Who is steering the group chat?"],4:["Ask for the second version of every story.","Fatigue makes people honest — and sloppy."],5:["Certainty is a performance.","Leave one truth unsaid if you must — but not the ballot."]};
    var w=whispers[day]||whispers[1];
    if($("homeWhisper")){ $("homeWhisper").hidden=false; $("homeWhisper").textContent=w[Math.floor(Math.random()*w.length)]; }
    var priv=data.private_items||[], pub=data.public_items||[];
    if($("statPrivate")) $("statPrivate").textContent=String(data.private_count!=null?data.private_count:priv.length);
    if($("statEvidence")) $("statEvidence").textContent=String(pub.length);
    var ph=$("homePrivate");
    if(ph){
      if(!priv.length){
        ph.innerHTML='<div class="empty-ritual">'+emptyArt("private")+'<p class="eyebrow red">Nothing in your pocket yet</p><p class="serif empty-title">The Archivist has not singled you out.</p><p class="muted">When private material arrives, it lands here — not on the group board.</p></div>';
      } else {
        ph.innerHTML=priv.slice(0,6).map(function(item){
          return '<article class="envelope private-drop"><div class="envelope-flap"></div><div class="envelope-body"><div class="row-between"><span class="pill pill-accent">SEALED</span><span class="muted small">'+esc(item.time||"")+'</span></div><h3 class="card-title">'+esc(item.title||"For you")+'</h3><p class="muted">'+esc(item.preview||"")+'</p></div></article>';
        }).join("");
      }
    }
    var fh=$("homeFeed");
    if(fh){
      if(!pub.length){
        fh.innerHTML='<div class="empty-ritual">'+emptyArt("house")+'<p class="eyebrow">The house has not spoken</p><p class="serif empty-title">'+(day<=1?"Daylight is still clean.":"No new public drop today.")+'</p><p class="muted">Check again after the Archivist posts — or go press someone in person.</p></div>';
      } else {
        fh.innerHTML=pub.slice(0,8).map(function(item){
          return '<article class="card"><div class="row-between"><span class="pill pill-neutral">HOUSE</span><span class="muted small">'+esc(item.time||"")+'</span></div><h3 class="card-title">'+esc(item.title||"Update")+'</h3><p class="muted">'+esc(item.preview||"")+'</p></article>';
        }).join("");
      }
    }
  }catch(e){ toast(e.message||"Could not load today"); }
}
async function loadDossier(){
  try{
    var d=await api("/api/me/dossier");
    var role=d.role_name||"Your role";
    var isKiller=!!d.is_killer || (d.category||"").toLowerCase()==="killer" || /killer/i.test(role);
    $("dossierTitle").textContent=role;
    $("dossierRole").textContent=d.oneline||"";
    if(d.category){ $("dossierCategoryBadge").hidden=false; $("dossierCategoryBadge").textContent=String(d.category).toUpperCase(); }
    else if(isKiller){ $("dossierCategoryBadge").hidden=false; $("dossierCategoryBadge").textContent="KILLER"; }
    function bullets(items){ return '<ul class="story-list">'+(items||[]).map(function(x){return '<li>'+esc(x)+'</li>';}).join("")+'</ul>'; }
    function revealCard(opts){
      var tone=opts.tone||"", open=!!opts.open;
      return '<details class="story-reveal '+tone+'" '+(open?"open":"")+'>'+'<summary>'+'<span class="story-reveal-label">'+esc(opts.label)+'</span>'+'<span class="story-reveal-title">'+esc(opts.title)+'</span>'+'<span class="story-reveal-hint">'+(open?"Tap to hide":"Tap to reveal")+'</span>'+'</summary>'+'<div class="story-reveal-body">'+opts.bodyHtml+'</div>'+'</details>';
    }
    var parts=[];
    parts.push('<div class="story-hero'+(isKiller?" is-killer":"")+'">'+'<div class="story-hero-top">'+'<span class="story-seal">'+(isKiller?"CLASSIFIED · HOSTILE":"CLASSIFIED · EYES ONLY")+'</span>'+(d.lock_id?('<span class="story-lock">ID '+esc(d.lock_id)+'</span>'):'')+'</div>'+'<p class="eyebrow red">You are</p>'+'<h2 class="serif story-role">'+esc(role)+'</h2>'+(d.oneline?('<p class="story-oneline">'+esc(d.oneline)+'</p>'):'')+'<p class="muted small">Keep this page private.</p>'+'</div>');
    if(d.objective) parts.push('<div class="story-objective"><p class="eyebrow">What you want</p><p class="story-objective-text">'+esc(d.objective)+'</p></div>');
    if((d.knows||[]).length) parts.push(revealCard({label:"01",title:"What you know",bodyHtml:bullets(d.knows),open:true}));
    if((d.did||[]).length) parts.push(revealCard({label:"02",title:"What you did that night",bodyHtml:bullets(d.did),open:false}));
    if((d.secret||[]).length) parts.push(revealCard({label:"03",tone:"secret",title:"Your secret",bodyHtml:'<p class="muted small" style="margin:0 0 .4rem">Do not show this casually.</p>'+bullets(d.secret),open:false}));
    if((d.abilities||[]).length) parts.push(revealCard({label:"04",title:"Your powers",bodyHtml:bullets((d.abilities||[]).map(cleanAbility))+'<button type="button" class="btn" data-go="abilities" style="margin-top:.55rem">Use a power</button>',open:false}));
    if((d.scoring||[]).length) parts.push(revealCard({label:"PTS",title:"How you score",bodyHtml:'<div class="score-chips">'+(d.scoring||[]).map(function(s){return '<div class="score-chip"><b>'+esc(s.pts||"")+'</b><span>'+esc(s.label||"")+'</span></div>';}).join("")+'</div>',open:false}));
    if(d.archivist_note) parts.push('<div class="callout">'+esc(d.archivist_note)+'</div>');
    parts.push('<p class="story-foot muted small">This is your private story. The house only learns what you say out loud.</p>');
    $("dossierStructured").innerHTML=parts.join("");
  }catch(e){ $("dossierStructured").innerHTML='<div class="card error">'+esc(e.message)+'</div>'; }
}
async function loadEvidence(){
  try{
    var list=await api("/api/public/evidence");
    var n=(list||[]).length;
    if($("evidenceCountBadge")) $("evidenceCountBadge").textContent=n? (n+" item"+(n===1?"":"s")) : "Empty";
    window.__evidence=list||[];
    var active=document.querySelector("#evidenceFilters .filter-pill.active");
    renderEvidence(active?active.getAttribute("data-ev-filter"):"all");
  }catch(e){ $("evidenceList").innerHTML='<div class="card error">'+esc(e.message)+'</div>'; }
}
function closeEvidenceSheet(){
  var m=$("evidenceModal");
  if(!m) return;
  m.hidden=true;
  m.setAttribute("aria-hidden","true");
  document.body.classList.remove("sheet-open");
}
function openEvidenceSheet(e){
  var m=$("evidenceModal");
  if(!m || !e) return;
  var rel=(e.reliability||"").toLowerCase();
  var kind=evidenceKind(e);
  var relLabel=rel==="solid"?"Solid":(rel==="unclear"?"Unclear":"Posted");
  if($("sheetProp")) $("sheetProp").innerHTML=kindGlyph(kind);
  if($("sheetNo")) $("sheetNo").textContent="E"+(e.no!=null?e.no:"?");
  if($("sheetRel")){ $("sheetRel").textContent=relLabel; $("sheetRel").className="ev-rel"+(rel?" rel-"+rel:""); }
  if($("sheetDay")) $("sheetDay").textContent=e.day!=null?("Day "+e.day):"";
  if($("sheetTitle")) $("sheetTitle").textContent=e.title||"Evidence";
  if($("sheetBody")) $("sheetBody").innerHTML="<p>"+esc(e.text||"")+"</p>";
  m.className="sheet-modal kind-"+kind+(rel?" rel-"+rel:"");
  m.hidden=false;
  m.setAttribute("aria-hidden","false");
  document.body.classList.add("sheet-open");
  var closeBtn=m.querySelector(".sheet-close");
  if(closeBtn) closeBtn.focus();
}
function renderEvidence(filter){
  var list=window.__evidence||[];
  var filtered=list.filter(function(e){
    if(filter==="solid") return (e.reliability||"")==="solid";
    if(filter==="unclear") return (e.reliability||"")==="unclear";
    return true;
  });
  if(!filtered.length){
    $("evidenceList").innerHTML='<div class="ev-empty">'+emptyArt("board")+'<p class="serif">The board is still clear.</p><p class="muted small">When the Archivist posts evidence, it appears here as physical cards for everyone.</p></div>';
    return;
  }
  var byDay={};
  filtered.forEach(function(e){ var d=String(e.day||"?"); (byDay[d]=byDay[d]||[]).push(e); });
  var days=Object.keys(byDay).sort(function(a,b){return Number(a)-Number(b);});
  var html="";
  days.forEach(function(d){
    html+='<div class="ev-day-label">Day '+esc(d)+'</div><div class="ev-row">';
    html+=byDay[d].map(function(e, idx){
      var rel=(e.reliability||"").toLowerCase();
      var kind=evidenceKind(e);
      var relLabel=rel==="solid"?"Solid":(rel==="unclear"?"Unclear":"Posted");
      var preview=(e.text||"").trim().slice(0,72);
      var key=String(e.no)+"-"+String(e.day)+"-"+idx;
      return '<button type="button" class="ev-card kind-'+kind+(rel?" rel-"+rel:"")+'" data-ev-key="'+esc(key)+'">'+
        '<span class="ev-prop">'+kindGlyph(kind)+'</span>'+
        '<span class="ev-main">'+
        '<span class="ev-meta"><span class="ev-no">E'+esc(e.no)+'</span><span class="ev-rel">'+esc(relLabel)+'</span></span>'+
        '<span class="ev-title">'+esc(e.title||"Evidence")+'</span>'+
        '<span class="ev-preview muted">'+esc(preview)+(preview.length>=72?"…":"")+'</span>'+
        '<span class="ev-open-hint">Tap to open</span>'+
        '</span></button>';
    }).join("");
    html+='</div>';
  });
  $("evidenceList").innerHTML=html;
}
async function loadAsk(){
  try{
    var st=await api("/api/me/office-hours");
    $("askQuota").textContent="Questions left today: "+st.remaining+" / "+st.max;
    $("askHistory").innerHTML=(st.history||[]).map(function(h){
      return '<div class="card"><b>'+esc(h.question||"")+'</b><p class="muted small">'+esc(h.status||"")+'</p>'+(h.answer?'<p>'+esc(h.answer)+'</p>':'')+'</div>';
    }).join("")||'<div class="card muted">No questions yet.</div>';
  }catch(e){ toast(e.message); }
}
async function loadAbilities(){
  try{
    var data=await api("/api/me/abilities");
    selectedAbility=null;
    if($("abilityRunner"))$("abilityRunner").hidden=true;
    $("abilityList").innerHTML=(data.abilities||[]).map(function(a){
      return '<div class="card"><div class="row-between"><b>'+esc(a.name)+'</b><span class="pill">'+(a.used?"USED":a.limit)+'</span></div><p class="muted small">'+esc(cleanAbility(a.blurb))+'</p>'+(a.used?'':'<button class="btn ghost" data-ability="'+esc(a.key)+'">Select</button>')+'</div>';
    }).join("")||'<div class="card muted">No powers on this role.</div>';
  }catch(e){ $("abilityList").innerHTML='<div class="card error">'+esc(e.message)+'</div>'; }
}
async function loadPlayers(){
  try{
    var p=await api("/api/me/players");
    var opts=(p.players||[]).map(function(n){return '<option value="'+esc(n)+'">'+esc(n)+'</option>';}).join("");
    ["suspectA","suspectB","finalVote"].forEach(function(id){ if($(id)) $(id).innerHTML='<option value="">Choose…</option>'+opts; });
  }catch(e){}
}
async function loadFinalVote(){
  try{
    var st=await api("/api/me/final-vote");
    if(st.locked){ $("finalStatus").textContent="Voting is closed."; if($("btnFinalVote"))$("btnFinalVote").disabled=true; }
    else if(st.submitted){ $("finalStatus").textContent="Ballot sealed."; }
  }catch(e){}
}
function loadNotes(){
  try{
    var notes=JSON.parse(localStorage.getItem("lockin_notes")||"[]");
    if($("theoryList"))$("theoryList").innerHTML=notes.map(function(n){return '<div class="card"><b>'+esc(n.title)+'</b><p class="muted">'+esc(n.body)+'</p></div>';}).join("")||'<div class="card muted">No notes yet.</div>';
  }catch(e){}
}
async function bootFromStorage(){
  try{ TOKEN=localStorage.getItem("lockin_token"); }catch(e){ TOKEN=null; }
  if(!TOKEN){ showJoin(); return; }
  try{ await loadMe(); showApp(); tab("home"); }
  catch(e){ TOKEN=null; try{localStorage.removeItem("lockin_token");}catch(x){} showJoin(); }
}
function init(){
  document.querySelectorAll(".tab").forEach(function(b){ b.addEventListener("click",function(){ tab(b.getAttribute("data-tab")); }); });
  document.body.addEventListener("click",function(e){
    var m=e.target.closest(".more-card,[data-go]");
    if(m){ var go=m.getAttribute("data-go"); if(go){ e.preventDefault(); tab(go); return; } }
    var card=e.target.closest(".ev-card[data-ev-key]");
    if(card){
      e.preventDefault();
      var key=card.getAttribute("data-ev-key")||"";
      var parts=key.split("-");
      var no=parts[0], day=parts[1];
      var item=null;
      (window.__evidence||[]).some(function(ev){
        if(String(ev.no)===String(no) && String(ev.day)===String(day)){ item=ev; return true; }
        return false;
      });
      if(item) openEvidenceSheet(item);
      return;
    }
    if(e.target.closest("[data-close-sheet]")){ closeEvidenceSheet(); }
  });
  document.addEventListener("keydown",function(e){ if(e.key==="Escape") closeEvidenceSheet(); });
  if($("btnJoin"))$("btnJoin").addEventListener("click",async function(){
    try{
      var res=await api("/api/auth/join",{method:"POST",body:JSON.stringify({case_code:$("caseCode").value.trim(),name:$("joinName").value.trim(),pin:$("joinPin").value.trim()})});
      TOKEN=res.token; try{localStorage.setItem("lockin_token",TOKEN);}catch(e){}
      await loadMe(); showApp(); tab("home");
    }catch(e){ $("joinErr").hidden=false; $("joinErr").textContent=e.message; }
  });
  if($("btnLogout"))$("btnLogout").addEventListener("click",function(){ TOKEN=null; try{localStorage.removeItem("lockin_token");}catch(e){} showJoin(); });
  if($("btnAsk"))$("btnAsk").addEventListener("click",async function(){
    try{ await api("/api/me/office-hours",{method:"POST",body:JSON.stringify({question:$("askQuestion").value})}); $("askQuestion").value=""; toast("Sent"); loadAsk(); }
    catch(e){ toast(e.message); }
  });
  if($("abilityList"))$("abilityList").addEventListener("click",function(e){
    var b=e.target.closest("[data-ability]"); if(!b) return;
    selectedAbility=b.getAttribute("data-ability");
    $("abilityRunner").hidden=false; $("abilityTitle").textContent=selectedAbility;
  });
  async function runAbility(preview){
    if(!selectedAbility) return;
    try{
      var res=await api("/api/me/abilities/use",{method:"POST",body:JSON.stringify({key:selectedAbility,arg:($("abilityArg").value||""),preview:!!preview})});
      $("abilityResult").hidden=false; $("abilityResult").textContent=(res.reply||"")+(res.public?("\n\nPUBLIC:\n"+res.public):"");
      if(!preview) loadAbilities();
    }catch(e){ toast(e.message); }
  }
  if($("previewAbility"))$("previewAbility").addEventListener("click",function(){ runAbility(true); });
  if($("useAbility"))$("useAbility").addEventListener("click",function(){ runAbility(false); });
  if($("btnSuspects"))$("btnSuspects").addEventListener("click",async function(){
    try{ var r=await api("/api/me/suspects",{method:"POST",body:JSON.stringify({suspect_a:$("suspectA").value,suspect_b:$("suspectB").value})}); $("suspectStatus").textContent=r.message||"Saved"; }
    catch(e){ $("suspectStatus").textContent=e.message; }
  });
  if($("btnChallenge"))$("btnChallenge").addEventListener("click",async function(){
    try{ var r=await api("/api/me/challenge",{method:"POST",body:JSON.stringify({evidence_no:Number($("challengeNo").value)})}); $("challengeStatus").textContent=r.message||"Saved"; }
    catch(e){ $("challengeStatus").textContent=e.message; }
  });
  if($("btnFinalVote"))$("btnFinalVote").addEventListener("click",async function(){
    try{
      var exposed=[].slice.call(($("finalExposed")&&$("finalExposed").selectedOptions)||[]).map(function(o){return o.value;});
      var r=await api("/api/me/final-vote",{method:"POST",body:JSON.stringify({vote:$("finalVote").value,exposed:exposed,lookout_path:($("finalLookoutPath")&&$("finalLookoutPath").value)||null})});
      $("finalStatus").textContent=r.message||"Sealed";
    }catch(e){ $("finalStatus").textContent=e.message; }
  });
  if($("addTheory"))$("addTheory").addEventListener("click",function(){
    var title=($("theoryTitle").value||"").trim(), body=($("theoryBody").value||"").trim();
    if(!title&&!body) return;
    var notes=[]; try{notes=JSON.parse(localStorage.getItem("lockin_notes")||"[]");}catch(e){}
    notes.unshift({title:title||"Note",body:body});
    try{localStorage.setItem("lockin_notes",JSON.stringify(notes.slice(0,30)));}catch(e){}
    $("theoryTitle").value=""; $("theoryBody").value=""; loadNotes();
  });
  document.querySelectorAll("[data-ev-filter]").forEach(function(b){
    b.addEventListener("click",function(){
      document.querySelectorAll("[data-ev-filter]").forEach(function(x){x.classList.remove("active");});
      b.classList.add("active");
      renderEvidence(b.getAttribute("data-ev-filter"));
    });
  });
  function setJoinStatus(msg){
    if($("joinStatus")){ $("joinStatus").hidden=!msg; $("joinStatus").textContent=msg||""; }
  }
  function finishLogin(){
    setJoinStatus("Opening your file…");
    return loadMe().then(function(){
      showApp(); tab("home");
      try{ history.replaceState({}, "", "/player"); }catch(e){}
    });
  }
  function acceptSession(res){
    TOKEN=res.token; try{localStorage.setItem("lockin_token",TOKEN);}catch(e){}
    return finishLogin();
  }
  function joinWithForm(){
    var code=($("caseCode").value||"").trim();
    var name=($("joinName").value||"").trim();
    var pin=($("joinPin").value||"").trim();
    if(!code||!name||!pin) return Promise.reject(new Error("Missing join details"));
    setJoinStatus("Signing you in…");
    return api("/api/auth/join",{method:"POST",body:JSON.stringify({case_code:code,name:name,pin:pin})}).then(acceptSession);
  }
  try{
    var q=new URLSearchParams(location.search);
    if(q.get("code")){ $("caseCode").value=q.get("code")||""; }
    if(q.get("name")){ $("joinName").value=q.get("name")||""; }
    if(q.get("pin")){ $("joinPin").value=q.get("pin")||""; }
    var shortId=(q.get("i")||q.get("invite")||"").trim();
    var hasInvite = !!(shortId || q.get("token") || (q.get("code") && q.get("name") && q.get("pin")));
    if(hasInvite){
      showJoin();
      setJoinStatus("Opening your invite…");
      
      var chain;

      if(shortId){
        chain = api(
          "/api/auth/invite?i="+encodeURIComponent(shortId),
          {method:"POST"}
        ).then(acceptSession).catch(function(inviteErr){

          // Only try the signed-token backup if one exists.
          if(q.get("token")){
            return api(
              "/api/auth/magic?token="+encodeURIComponent(q.get("token")),
              {method:"POST"}
            ).then(acceptSession).catch(function(tokenErr){
              throw new Error(
                "Invite redemption failed. Short invite: "+
                inviteErr.message+
                ". Backup token: "+
                tokenErr.message
              );
            });
          }

          // Preserve the real invite error.
          throw inviteErr;
        });

      } else if(q.get("token")){

        chain = api(
          "/api/auth/magic?token="+encodeURIComponent(q.get("token")),
          {method:"POST"}
        ).then(acceptSession);

      } else {

        chain = joinWithForm();

      }

      chain.catch(function(err){
        showJoin();
        setJoinStatus("");

        if($("joinErr")){
          $("joinErr").hidden=false;
          $("joinErr").textContent =
            (err && err.message)
            ? err.message
            : "Could not open your file — ask the GM for a fresh link.";
        }
      });

      return;

    }
  }catch(e){}
  bootFromStorage();
}
if(document.readyState==="loading") document.addEventListener("DOMContentLoaded",init); else init();
})();
