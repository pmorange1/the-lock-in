(function(){
"use strict";
var TOKEN=null, ME=null, selectedAbility=null;
var seenPostIds=(function(){try{return new Set(JSON.parse(localStorage.getItem("lockin_seen_posts")||"[]"));}catch(e){return new Set();}})();
function markSeen(ids){(ids||[]).forEach(function(id){if(id)seenPostIds.add(id);});try{localStorage.setItem("lockin_seen_posts",JSON.stringify(Array.from(seenPostIds)));}catch(e){}}
function isNewPost(id){return !!(id&&!seenPostIds.has(id));}
var $=function(id){return document.getElementById(id);};
function esc(v){return String(v==null?"":v).split("&").join("&"+"amp;").split("<").join("&"+"lt;").split(">").join("&"+"gt;").split('"').join("&"+"quot;");}
function toast(msg){var n=$("toast");if(!n)return;n.textContent=msg;n.hidden=false;clearTimeout(toast.t);toast.t=setTimeout(function(){n.hidden=true;},2400);}
async function api(path,opts){
  opts=opts||{};
  var headers=Object.assign({"Content-Type":"application/json"},opts.headers||{});
  if(TOKEN) headers.Authorization="Bearer "+TOKEN;
  var r=await fetch(path,Object.assign({},opts,{headers:headers}));
  var j;try{j=await r.json();}catch(e){j={detail:"Bad response"};}
  if(!r.ok) throw new Error(j.detail||j.message||("Error "+r.status));
  return j;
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
  if($("whoLabel")) $("whoLabel").textContent=ME.name+(ME.is_archivist?" · Archivist":"");
}
function emptyArt(kind){
  if(kind==="private") return '<div class="empty-art" aria-hidden="true">✉️</div>';
  return '<div class="empty-art" aria-hidden="true">🕯️</div>';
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
}
async function loadHome(){
  try{
    var data=await api("/api/public/today");
    var day=data.current_day||1; window.__lockinDay=day;
    var total=data.total_days||5;
    var progressLabel=$("signalProgress");
    if(progressLabel) progressLabel.textContent="DAY "+day+" OF "+total;
    document.querySelectorAll(".signal-day").forEach(function(node){
      var signalDay=Number(node.getAttribute("data-signal-day"));
      node.classList.toggle("is-past",signalDay<day);
      node.classList.toggle("is-current",signalDay===day);
      node.classList.toggle("is-future",signalDay>day);
      if(signalDay===day) node.setAttribute("aria-current","step"); else node.removeAttribute("aria-current");
    });
    if($("homeDay")) $("homeDay").textContent="Day "+day;
    if($("homeDayBadge")){ $("homeDayBadge").textContent="DAY "+day; $("homeDayBadge").hidden=false; }
    if($("homeSub")) $("homeSub").textContent=(data.case_name||"The house")+(data.date?" · "+data.date:"");
    var moods={1:["The house is quiet. That will not last.","Everyone is still performing politeness."],2:["Stories are starting to diverge.","Someone smiled too long at breakfast."],3:["Someone is keeping score.","Trust is becoming a limited resource."],4:["The walls are thinner tonight.","Late evidence always arrives with an agenda."],5:["Last chance to decide who you trust.","The house is waiting for a name."]};
    var pool=moods[day]||moods[1];
    if($("homeMood")) $("homeMood").textContent=pool[Math.floor(Math.random()*pool.length)];
    var social={1:{title:"Find out who was near Door 1.",body:"Ask two people where they were after midnight.",tab:"dossier",cta:"Read your story first"},2:{title:"Compare one public fact face to face.",body:"Pick a single piece of evidence and walk it around the room.",tab:"evidence",cta:"Open the board"},3:{title:"Name two people you distrust — then defend it out loud.",body:"The argument is the game.",tab:"moments",cta:"Open votes"},4:{title:"Challenge one story before the board hardens.",body:"Which account feels rehearsed?",tab:"evidence",cta:"Open evidence"},5:{title:"Say the name you believe.",body:"Seal a ballot when you are ready.",tab:"moments",cta:"Final vote"}};
    var sp=social[day]||social[1];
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
    window.__privateItems=priv; window.__publicItems=pub;
    if($("statPrivate")) $("statPrivate").textContent=String(data.private_count!=null?data.private_count:priv.length);
    if($("statEvidence")) $("statEvidence").textContent=String(pub.length);
    var newPriv=priv.filter(function(it){return isNewPost(it.id);});
    var newPub=pub.filter(function(it){return isNewPost(it.id);});
    var pulse=$("homePulse");
    if(pulse){
      var nNew=newPriv.length+newPub.length;
      if(nNew>0){
        pulse.hidden=false;
        pulse.innerHTML='<span class="pulse-dot"></span><b>'+nNew+' new</b> · '+(newPriv.length&&newPub.length?(newPriv.length+' sealed, '+newPub.length+' for the house'):newPriv.length?(newPriv.length===1?'A sealed note arrived for you':newPriv.length+' sealed notes for you'):(newPub.length===1?'The house posted something new':newPub.length+' new posts from the house'));
      } else { pulse.hidden=true; pulse.innerHTML=''; }
    }
    var ph=$("homePrivate");
    if(ph){
      if(!priv.length){
        ph.innerHTML='<div class="empty-ritual">'+emptyArt("private")+'<p class="eyebrow red">Nothing in your pocket yet</p><p class="serif empty-title">The Archivist has not singled you out.</p><p class="muted">When private material arrives, it lands here — not on the group board.</p></div>';
      } else {
        ph.innerHTML=priv.slice(0,8).map(function(item){
          var neu=isNewPost(item.id);
          return '<article class="envelope private-drop'+(neu?' is-new':'')+'" data-open-private="'+esc(item.id)+'"><div class="envelope-flap"></div><div class="envelope-body"><div class="row-between"><span class="pill pill-accent">'+(neu?'NEW · SEALED':'SEALED')+'</span><span class="muted small">'+esc(item.time||'')+'</span></div><h3 class="card-title">'+esc(item.title||'For you')+'</h3><p class="muted">'+esc(item.preview||'')+'</p><p class="open-hint">Tap to open</p></div></article>';
        }).join('');
      }
    }
    var fh=$("homeFeed");
    if(fh){
      if(!pub.length){
        fh.innerHTML='<div class="empty-ritual">'+emptyArt("house")+'<p class="eyebrow">The house has not spoken</p><p class="serif empty-title">'+(day<=1?'Daylight is still clean.':'No new public drop today.')+'</p><p class="muted">Check again after the Archivist posts — or go press someone in person.</p></div>';
      } else {
        fh.innerHTML=pub.slice(0,8).map(function(item){
          var neu=isNewPost(item.id);
          return '<article class="card house-drop'+(neu?' is-new':'')+'" data-open-public="'+esc(item.id)+'"><div class="row-between"><span class="pill pill-neutral">'+(neu?'NEW · HOUSE':'HOUSE')+'</span><span class="muted small">'+esc(item.time||'')+'</span></div><h3 class="card-title">'+esc(item.title||'Update')+'</h3><p class="muted">'+esc(item.preview||'')+'</p><p class="open-hint">Tap to open</p></article>';
        }).join('');
      }
    }
    markSeen(priv.concat(pub).map(function(x){return x.id;}));
  }catch(e){ toast(e.message||"Could not load today"); }
}
async function loadDossier(){
  try{
    var d=await api("/api/me/dossier");
    if($("dossierTitle")) $("dossierTitle").textContent=d.role_name||"Your role";
    if($("dossierRole")) $("dossierRole").textContent=d.oneline||"";
    if($("dossierCategoryBadge")){ $("dossierCategoryBadge").hidden=!d.category; $("dossierCategoryBadge").textContent=d.category||""; }
    var host=$("dossierStructured"); if(!host) return;
    function bullets(items){ return '<ul>'+(items||[]).map(function(x){return '<li>'+esc(x)+'</li>';}).join('')+'</ul>'; }
    function revealCard(opts){
      return '<details class="story-reveal '+(opts.tone||'')+'" '+(opts.open?'open':'')+'><summary><span class="story-reveal-label">'+esc(opts.label)+'</span><span class="story-reveal-title">'+esc(opts.title)+'</span><span class="story-reveal-hint">'+(opts.open?'Tap to hide':'Tap to reveal')+'</span></summary><div class="story-reveal-body">'+opts.bodyHtml+'</div></details>';
    }
    var parts=[];
    var isKiller=!!d.is_killer;
    parts.push('<div class="story-hero'+(isKiller?' is-killer':'')+'"><div class="story-hero-top"><span class="story-seal">'+(isKiller?'CLASSIFIED · HOSTILE':'CLASSIFIED · EYES ONLY')+'</span>'+(d.lock_id?('<span class="story-lock">ID '+esc(d.lock_id)+'</span>'):'')+'</div><p class="eyebrow red">You are</p><h2 class="serif story-role">'+esc(d.role_name||'Unknown')+'</h2>'+(d.oneline?('<p class="story-oneline">'+esc(d.oneline)+'</p>'):'')+'<p class="muted small">Keep this page private.</p></div>');
    if(d.objective) parts.push('<div class="story-objective"><p class="eyebrow">What you want</p><p class="story-objective-text">'+esc(d.objective)+'</p></div>');
    if((d.knows||[]).length) parts.push(revealCard({label:'01',title:'What you know',bodyHtml:bullets(d.knows),open:true}));
    if((d.did||[]).length) parts.push(revealCard({label:'02',title:'What you did that night',bodyHtml:bullets(d.did),open:false}));
    if((d.secret||[]).length) parts.push(revealCard({label:'03',tone:'secret',title:'Your secret',bodyHtml:'<p class="muted small" style="margin:0 0 .4rem">Do not show this casually.</p>'+bullets(d.secret),open:false}));
    if((d.abilities||[]).length) parts.push(revealCard({label:'04',title:'Your powers',bodyHtml:bullets(d.abilities)+'<button type="button" class="btn" data-go="abilities" style="margin-top:.55rem">Use a power</button>',open:false}));
    if((d.scoring||[]).length) parts.push(revealCard({label:'PTS',title:'How you score',bodyHtml:'<div class="score-chips">'+(d.scoring||[]).map(function(s){return '<div class="score-chip"><b>'+esc(s.pts||'')+'</b><span>'+esc(s.label||'')+'</span></div>';}).join('')+'</div>',open:false}));
    if(d.archivist_note) parts.push('<div class="callout">'+esc(d.archivist_note)+'</div>');
    host.innerHTML=parts.join('');
  }catch(e){ if($("dossierStructured")) $("dossierStructured").innerHTML='<p class="error">'+esc(e.message)+'</p>'; }
}
function kindGlyph(kind){
  if(kind==='photo') return '<div class="prop-svg">📷</div>';
  if(kind==='log') return '<div class="prop-svg">📟</div>';
  if(kind==='object') return '<div class="prop-svg">🧤</div>';
  if(kind==='note') return '<div class="prop-svg">📝</div>';
  return '<div class="prop-svg">📄</div>';
}
function closeEvidenceSheet(){
  var m=$("evidenceModal"); if(!m) return;
  m.hidden=true; m.setAttribute("aria-hidden","true");
  document.body.classList.remove("sheet-open");
}
function openIntelSheet(item, kind){
  var m=$("evidenceModal"); if(!m||!item) return;
  markSeen([item.id]);
  var isPrivate=kind==="private";
  m.hidden=false; m.setAttribute("aria-hidden","false");
  m.className="sheet-modal "+(isPrivate?"kind-note":"kind-print");
  if($("sheetProp")) $("sheetProp").innerHTML=isPrivate?'<div class="prop-svg"><span>SEALED</span></div>':'<div class="prop-svg"><span>HOUSE</span></div>';
  if($("sheetNo")) $("sheetNo").textContent=isPrivate?"FOR YOU":"PUBLIC";
  if($("sheetRel")){ $("sheetRel").textContent=isPrivate?"Private":"Shared"; $("sheetRel").className="ev-rel"; }
  if($("sheetDay")) $("sheetDay").textContent=item.time||"";
  if($("sheetTitle")) $("sheetTitle").textContent=item.title||(isPrivate?"Sealed note":"House post");
  var body=(item.body||item.preview||"").replace(/\*/g,"").replace(/_/g,"");
  if($("sheetBody")) $("sheetBody").innerHTML="<p>"+esc(body)+"</p>";
  var foot=m.querySelector(".sheet-foot");
  if(foot) foot.textContent=isPrivate?"Only you can see this · use it carefully":"Shared with the whole house";
  document.body.classList.add("sheet-open");
}
function openPrivateSheet(id){ var item=(window.__privateItems||[]).find(function(x){return x.id===id;}); if(item){ if((item.kind||"")==="dossier"){ tab("dossier"); return;} openIntelSheet(item,"private"); } }
function openPublicSheet(id){ var item=(window.__publicItems||[]).find(function(x){return x.id===id;}); if(item) openIntelSheet(item,"house"); }
function openEvidenceSheet(e){
  var m=$("evidenceModal"); if(!m||!e) return;
  m.hidden=false; m.setAttribute("aria-hidden","false");
  var kind=e.display_kind||"print";
  var rel=(e.reliability||"").toLowerCase();
  m.className="sheet-modal kind-"+kind+(rel?" rel-"+rel:"");
  if($("sheetProp")) $("sheetProp").innerHTML=kindGlyph(kind);
  if($("sheetNo")) $("sheetNo").textContent=e.no!=null?("#"+e.no):"";
  if($("sheetRel")){ $("sheetRel").textContent=e.reliability||""; $("sheetRel").className="ev-rel"+(rel?" rel-"+rel:""); }
  if($("sheetDay")) $("sheetDay").textContent=e.day!=null?("Day "+e.day):"";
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
    host.innerHTML=list.map(function(e,idx){
      return '<button type="button" class="ev-card" data-ev-idx="'+idx+'"><span class="muted small">Day '+esc(String(e.day))+' · #'+esc(String(e.no))+'</span><h3>'+esc(e.title||'')+'</h3><p class="muted">'+esc((e.text||'').slice(0,120))+'</p></button>';
    }).join('');
  }catch(e){ if($("evidenceList")) $("evidenceList").innerHTML='<p class="error">'+esc(e.message)+'</p>'; }
}
async function loadAbilities(){
  try{
    var a=await api("/api/me/abilities");
    var host=$("abilityList"); if(!host) return;
    host.innerHTML=(a.abilities||[]).map(function(ab){
      return '<div class="card"><h3>'+esc(ab.name)+'</h3><p class="muted">'+esc(ab.blurb||'')+'</p><p class="muted small">Used '+esc(ab.used)+' / '+esc(ab.limit)+'</p><button type="button" class="btn" data-ability="'+esc(ab.key)+'">Use</button></div>';
    }).join('')||'<p class="muted">No powers listed.</p>';
  }catch(e){ if($("abilityList")) $("abilityList").innerHTML='<p class="error">'+esc(e.message)+'</p>'; }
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
      api("/api/me/abilities/use",{method:"POST",body:JSON.stringify({key:ab.getAttribute("data-ability"),preview:false})})
        .then(function(r){ toast(r.reply||"Ability used"); loadAbilities(); })
        .catch(function(err){ toast(err.message); });
    }
  });
  document.addEventListener("keydown", function(e){ if(e.key==="Escape") closeEvidenceSheet(); });
  if($("btnJoin")) $("btnJoin").addEventListener("click", async function(){
    try{
      var res=await api("/api/auth/join",{method:"POST",body:JSON.stringify({case_code:(($("caseCode")||{}).value||"").trim(),name:(($("joinName")||{}).value||"").trim(),pin:(($("joinPin")||{}).value||"").trim()})});
      await acceptSession(res);
    }catch(err){ if($("joinErr")){ $("joinErr").hidden=false; $("joinErr").textContent=err.message; } }
  });
  if($("btnLogout")) $("btnLogout").addEventListener("click", function(){ TOKEN=null; try{localStorage.removeItem("lockin_token");}catch(e){} showJoin(); });
  if($("btnSuspects")) $("btnSuspects").addEventListener("click", async function(){ try{ var r=await api("/api/me/suspects",{method:"POST",body:JSON.stringify({suspect_a:($("suspectA")||{}).value||"",suspect_b:($("suspectB")||{}).value||""})}); if($("suspectStatus")) $("suspectStatus").textContent=r.message||"Saved"; }catch(e){ if($("suspectStatus")) $("suspectStatus").textContent=e.message; } });
  if($("btnChallenge")) $("btnChallenge").addEventListener("click", async function(){ try{ var r=await api("/api/me/challenge",{method:"POST",body:JSON.stringify({evidence_no:Number(($("challengeNo")||{}).value||0)})); if($("challengeStatus")) $("challengeStatus").textContent=r.message||"Saved"; }catch(e){ if($("challengeStatus")) $("challengeStatus").textContent=e.message; } });
  if($("btnFinalVote")) $("btnFinalVote").addEventListener("click", async function(){ try{ var r=await api("/api/me/final-vote",{method:"POST",body:JSON.stringify({vote:($("finalVote")||{}).value||""})}); if($("finalStatus")) $("finalStatus").textContent=r.message||"Sealed"; }catch(e){ if($("finalStatus")) $("finalStatus").textContent=e.message; } });
  if($("btnAsk")) $("btnAsk").addEventListener("click", async function(){ try{ var r=await api("/api/me/office-hours",{method:"POST",body:JSON.stringify({question:($("ohQuestion")||{}).value||""})}); if($("ohStatus")) $("ohStatus").textContent=r.reply||r.message||"Sent"; }catch(e){ if($("ohStatus")) $("ohStatus").textContent=e.message; } });
  try{
    var q=new URLSearchParams(location.search);
    if(q.get("code") && $("caseCode")) $("caseCode").value=q.get("code")||"";
    if(q.get("name") && $("joinName")) $("joinName").value=q.get("name")||"";
    if(q.get("pin") && $("joinPin")) $("joinPin").value=q.get("pin")||"";
    var shortId=(q.get("i")||q.get("invite")||"").trim();
    if(shortId){
      showJoin();
      api("/api/auth/invite?i="+encodeURIComponent(shortId),{method:"POST",body:"{}"}).then(acceptSession).catch(function(err){
        if($("joinErr")){ $("joinErr").hidden=false; $("joinErr").textContent=err.message||"Could not open invite"; }
      });
      return;
    }
    if(q.get("token")){
      api("/api/auth/magic?token="+encodeURIComponent(q.get("token")),{method:"POST",body:"{}"}).then(acceptSession).catch(function(){ showJoin(); });
      return;
    }
  }catch(e){}
  finishLogin();
}
if(document.readyState==="loading") document.addEventListener("DOMContentLoaded",init); else init();
})();
