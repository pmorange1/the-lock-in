(function(){
"use strict";
var TOKEN=null, ME=null, selectedAbility=null;
var $=function(id){return document.getElementById(id);};
function esc(v){return String(v==null?"":v).replace(/&/g,"\u0026amp;").replace(/</g,"\u0026lt;").replace(/>/g,"\u0026gt;").replace(/"/g,"\u0026quot;");}
/* Render the WhatsApp-style markup the engine writes (*bold*, _italic_, `mono`) safely. */
function fmt(v){
  var h=esc(v);
  h=h.replace(/`([^`\n]+)`/g,'<code>$1</code>');
  h=h.replace(/(^|[\s(>\u2014-])\*([^*\n]+)\*/g,'$1<b>$2</b>');
  h=h.replace(/(^|[\s(>\u2014-])_([^_\n]+)_/g,'$1<i>$2</i>');
  return h.replace(/\n/g,'<br>');
}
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

function evidenceKey(item){
  if(item.no!=null) return "evidence:"+String(item.no);
  return "item:"+String(item.source||"house")+":"+
    String(item.id||item.title||"unknown");
}

function evidenceStatusLabel(status){
  return ({
    trusted:"TRUSTED",
    uncertain:"UNCERTAIN",
    disputed:"DISPUTED"
  })[status]||"UNASSESSED";
}

function evidenceCardHtml(e,idx){
  var kind=evidenceKind(e);
  var src=(e.source||"house").toLowerCase();
  var sourceLabel=src==="private"?"PRIVATE":
    (src==="find"?"YOUR FIND":"HOUSE");
  var exhibitNo=e.no!=null?
    "EXHIBIT "+String(e.no).padStart(2,"0"):
    (src==="private"?"SEALED NOTE":"PERSONAL FIND");

  var saved=(window.__evidenceNotes||{})[evidenceKey(e)]||{};
  var rel=(e.reliability||"").toLowerCase();
  var relLabel=rel==="solid"?"SOURCE: SOLID":
    (rel==="unclear"?"SOURCE: UNCLEAR":"SOURCE: UNVERIFIED");

  var image=e.image?
    '<img src="'+esc(e.image)+'" alt="" loading="lazy">':
    kindGlyph(kind);

  return '<button type="button" class="ev-card exhibit-card" data-ev-idx="'+idx+'" data-source="'+esc(src)+'">'+
    '<span class="exhibit-thumb">'+image+'</span>'+
    '<span class="exhibit-copy">'+
      '<span class="ev-meta row-between">'+
        '<span class="ev-no">'+esc(exhibitNo)+'</span>'+
        '<span class="ev-source">'+esc(sourceLabel)+'</span>'+
      '</span>'+
      '<span class="ev-title">'+esc(e.title||"Untitled exhibit")+'</span>'+
      '<span class="exhibit-foot">'+
        '<span>DAY '+esc(e.day||"—")+'</span>'+
        '<span>'+esc(kind.toUpperCase())+'</span>'+
        '<span>'+esc(relLabel)+'</span>'+
      '</span>'+
      (saved.status&&saved.status!=="unmarked"?
        '<span class="exhibit-assessment '+esc(saved.status)+'">YOUR VIEW: '+esc(evidenceStatusLabel(saved.status))+'</span>':
        '')+
    '</span>'+
    '<span class="ev-open-hint">INSPECT ↗</span>'+
  '</button>';
}

function setEvidenceAssessment(status){
  document.querySelectorAll("[data-ev-status]").forEach(function(button){
    var selected=button.getAttribute("data-ev-status")===status;
    button.classList.toggle("selected",selected);
    button.setAttribute("aria-pressed",selected?"true":"false");
  });
}

async function saveEvidenceNote(){
  var item=window.__selectedEvidence;
  if(!item) return;

  var selected=document.querySelector("[data-ev-status].selected");
  var status=selected?
    selected.getAttribute("data-ev-status"):"unmarked";

  var note=$("evidencePrivateNote");
  var message=$("evidenceNoteStatus");
  var button=$("btnSaveEvidenceNote");

  var payload={
    evidence_key:evidenceKey(item),
    status:status,
    note:note?note.value:""
  };

  if(button){
    button.disabled=true;
    button.textContent="Saving…";
  }

  try{
    await api("/api/me/evidence-notes",{
      method:"POST",
      body:JSON.stringify(payload)
    });

    window.__evidenceNotes=window.__evidenceNotes||{};

    if(status==="unmarked"&&!payload.note.trim()){
      delete window.__evidenceNotes[payload.evidence_key];
    }else{
      window.__evidenceNotes[payload.evidence_key]={
        status:status,
        note:payload.note
      };
    }

    if(message){
      message.textContent="Saved privately to your case notes.";
    }

    toast("Case notes saved");

    var active=document.querySelector("[data-ev-filter].active");
    var filter=active?
      active.getAttribute("data-ev-filter"):"all";

    var list=window.__evidence||[];
    var filtered=list.filter(function(e){
      var src=(e.source||"house").toLowerCase();

      if(filter==="all") return true;
      if(filter==="house") return src==="house";
      if(filter==="private") return src==="private";
      if(filter==="find") return src==="find";

      var rel=(e.reliability||"").toLowerCase();
      if(filter==="solid") return rel==="solid";
      if(filter==="unclear"){
        return rel==="unclear"||rel==="soft"||rel==="rumour";
      }
      return true;
    });

    var host=$("evidenceList");
    if(host){
      host.innerHTML=filtered.map(function(e){
        return evidenceCardHtml(e,list.indexOf(e));
      }).join("");
    }

  }catch(err){
    if(message){
      message.textContent=err.message||"Could not save your note. Try again.";
    }
    toast("Could not save case notes");
  }finally{
    if(button){
      button.disabled=false;
      button.textContent="Save private assessment";
    }
  }
}

function tab(name){
  ["home","dossier","evidence","more","abilities","ask","moments","investigation"].forEach(function(t){
    var p=$("tab-"+t); if(p) p.hidden=t!==name;
  });
  document.querySelectorAll(".tabbar .tab, .player-tabs .tab").forEach(function(b){
    var t=b.getAttribute("data-tab");
    b.classList.toggle("active", t===name || ((name==="abilities"||name==="ask"||name==="moments"||name==="investigation") && t==="more"));
  });
  if(name==="home") loadHome();
  if(name==="dossier") loadDossier();
  if(name==="evidence") loadEvidence();
  if(name==="abilities") loadAbilities();
  if(name==="moments") loadMoments();
  if(name==="ask") loadAsk();
  if(name==="investigation" && typeof window.loadInvestigation==="function") window.loadInvestigation();
  window.scrollTo(0,0);
}
async function loadPlayersIntoSelects(){
  try{
    var data=await api("/api/me/players");
    var names=(data.players||data||[]).map(function(p){return typeof p==="string"?p:(p.name||"");}).filter(Boolean);
    var me=(ME&&ME.name||"").toLowerCase();
    names=names.filter(function(n){return n.toLowerCase()!==me;});
    var opts='<option value="">Choose…</option>'+names.map(function(n){return '<option value="'+esc(n)+'">'+esc(n)+'</option>';}).join('');
    ["suspectA","suspectB","finalVote"].forEach(function(id){
      var el=$(id); if(!el) return;
      var keep=el.value; el.innerHTML=opts; if(keep) el.value=keep;
    });
    var ex=$("finalExposed");
    if(ex) ex.innerHTML=names.map(function(n){return '<label class="check-row"><input type="checkbox" value="'+esc(n)+'"><span>'+esc(n)+'</span></label>';}).join('');
    return names;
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
 
    var track=$("homeDayTrack");
    if(track){
      var beats=["Arrival","First evidence","Top suspects","Challenge","Verdict"];
      track.innerHTML=beats.slice(0,total).map(function(b,i){
        var n=i+1, st=n<day?"is-past":(n===day?"is-current":"");
        return '<div class="day-step '+st+'"'+(n===day?' aria-current="step"':'')+'><span class="day-dot">'+n+'</span><span class="day-label">'+esc(b)+'</span></div>';
      }).join('');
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
      if(day===3) actions.unshift({title:"Name your top two suspects",sub:"Today's group moment",tab:"moments",hot:true});
      if(day===4) actions.unshift({title:"Challenge one piece of evidence",sub:"Which item do you think is false?",tab:"moments",hot:true});
      if(day>=5) actions.unshift({title:"Cast your final vote",sub:"Name the Killer and any secrets you uncovered",tab:"moments",hot:true});
      actions.push({title:"Use your powers",sub:"Check what you have left today",tab:"abilities"});
      ah.innerHTML=actions.map(function(a){return '<button type="button" class="action-card'+(a.hot?' is-hot':'')+'" data-go="'+a.tab+'"><b>'+esc(a.title)+'</b><small>'+esc(a.sub)+'</small></button>';}).join('');
    }
  }catch(e){ toast(e.message||"Could not load today"); }
}
function openIntelSheet(item,kind){
  var isPrivate=kind==="private";
  var m=$("intelModal"); if(!m) return;
  m.hidden=false; m.setAttribute("aria-hidden","false");
  if($("intelTitle")) $("intelTitle").textContent=item.title||(isPrivate?"Sealed note":"Update");
  if($("intelBody")) $("intelBody").innerHTML=fmt(item.body||item.text||item.preview||"");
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
    var results=await Promise.all([
      api("/api/public/evidence"),
      api("/api/me/evidence-notes")
    ]);

    var list=results[0]||[];

    window.__evidence=list;
    window.__evidenceNotes=(results[1]&&results[1].notes)||{};

    if($("evidenceCountBadge")){
      $("evidenceCountBadge").textContent=list.length+" EXHIBITS";
    }

    var host=$("evidenceList");
    if(!host) return;

    if(!list.length){
      host.innerHTML=
        '<div class="empty-ritual"><p class="muted">No evidence released yet.</p></div>';
      return;
    }

    host.innerHTML=list.map(function(e,idx){
      return evidenceCardHtml(e,idx);
    }).join("");

  }catch(e){
    if($("evidenceList")){
      $("evidenceList").innerHTML=
        '<p class="error">'+esc(e.message)+'</p>';
    }
  }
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
    if($("abilityResult")){ $("abilityResult").hidden=false; $("abilityResult").innerHTML=fmt(res.reply||"")+(res.public?('<p class="eyebrow red" style="margin-top:.8rem">POSTED TO THE GROUP</p>'+fmt(res.public)):""); }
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
  if($("meRole")) $("meRole").textContent=ME.role_label||ME.role||"";

  var badge=$("playerIdBadge");
  if(badge){
    badge.textContent="ID —";
    try{
      var dossier=await api("/api/me/dossier");
      var id=(dossier.dossier||{}).lock_id;
      badge.textContent=id ? "ID "+id : "ID —";
    }catch(e){
      badge.textContent="ID —";
    }
  }

  return ME;
}


function dossierList(items){
  return '<ul class="dossier-list">'+(items||[]).map(function(x){return '<li>'+fmt(x)+'</li>';}).join('')+'</ul>';
}
function dossierSection(title,tag,body,open){
  return '<details class="dossier-section"'+(open?' open':'')+'><summary><span>'+esc(title)+'</span><small>'+esc(tag)+'</small></summary><div class="dossier-section-body">'+body+'</div></details>';
}
async function loadDossier(){
  try{
    var d=await api("/api/me/dossier");
    var x=d.dossier||{};
    if($("dossierTitle")) $("dossierTitle").textContent=d.role_name||x.role_name||"Your dossier";
    if($("dossierRole")) $("dossierRole").textContent=[d.name, x.lock_id?("Smart-lock "+x.lock_id):"", d.is_killer?"You are the Killer":""].filter(Boolean).join(" · ");
    var host=$("dossierStructured"); if(!host) return;
    if(!d.oneline && !(d.knows||[]).length){
      host.innerHTML=dossierSection("Your private file","EYES ONLY",fmt(d.text||"No private file has been released yet."),true);
      return;
    }
    var html='';
    html+='<div class="card dossier-lede'+(d.is_killer?' is-killer':'')+'"><p class="eyebrow red">IN ONE LINE</p><p class="dossier-oneline">'+fmt(d.oneline||"")+'</p>'+
      (d.objective?'<p class="eyebrow">WHAT YOU WANT</p><p>'+fmt(d.objective)+'</p>':'')+'</div>';
    if((d.knows||[]).length) html+=dossierSection("What you know","SHAREABLE",dossierList(d.knows),true);
    if((d.did||[]).length) html+=dossierSection("What you did that night","EYES ONLY",dossierList(d.did),false);
    if((d.secret||[]).length) html+=dossierSection("Your secret","KEEP HIDDEN",dossierList(d.secret),false);
    if((d.abilities||[]).length) html+=dossierSection("Your powers","USE IN MORE",dossierList(d.abilities)+'<button type="button" class="btn secondary" data-go="abilities">Open your powers</button>',false);
    if((d.scoring||[]).length) html+=dossierSection("How you score","POINTS",'<ul class="score-list">'+d.scoring.map(function(r){return '<li><b>'+esc(r.pts)+'</b><span>'+esc(r.label)+'</span></li>';}).join('')+'</ul>',false);
    if(d.archivist_note) html+='<p class="dossier-note muted small">'+fmt(d.archivist_note)+'</p>';
    host.innerHTML=html;
  }catch(e){
    if($("dossierStructured")) $("dossierStructured").innerHTML='<p class="error">'+esc(e.message)+'</p>';
  }
}

async function loadMoments(){
  var day=window.__lockinDay||(ME&&ME.current_day)||1;
  await loadPlayersIntoSelects();
  var m={}, fv=null;
  try{ m=await api("/api/me/moments"); }catch(e){}
  try{ fv=await api("/api/me/final-vote"); }catch(e){}
  function gate(id,openDay,done,locked){
    var card=$(id); if(!card) return;
    var st=card.querySelector(".moment-state");
    var closed=day<openDay;
    card.classList.toggle("is-waiting",closed);
    card.classList.toggle("is-done",!!done);
    card.querySelectorAll("select,input,button.btn").forEach(function(el){el.disabled=closed||!!locked;});
    if(st) st.textContent=locked?"LOCKED":(done?"RECORDED":(closed?"OPENS DAY "+openDay:"OPEN NOW"));
  }
  var sus=m.suspects||null;
  if(sus&&$("suspectA")){ $("suspectA").value=sus.suspect_a||sus[0]||""; $("suspectB").value=sus.suspect_b||sus[1]||""; }
  gate("momentSuspects",3,sus,(m.locks||{}).suspects);
  var ch=m.challenge||null;
  if(ch!=null&&$("challengeNo")) $("challengeNo").value=(ch.evidence_no||ch);
  gate("momentChallenge",4,ch!=null,(m.locks||{}).challenge);
  if(fv){
    if($("finalVote")&&fv.submission&&fv.submission.vote) $("finalVote").value=fv.submission.vote;
    (fv.submission&&fv.submission.exposed||[]).forEach(function(n){var b=document.querySelector('#finalExposed input[value="'+CSS.escape(n)+'"]'); if(b) b.checked=true;});
    if($("finalLookoutWrap")) $("finalLookoutWrap").hidden=!fv.needs_lookout_path;
    if($("finalLookoutPath")&&fv.submission&&fv.submission.lookout_path) $("finalLookoutPath").value=fv.submission.lookout_path;
    if($("finalReceipt")) $("finalReceipt").textContent=fv.receipt||(fv.majority?("Majority needed: "+fv.majority+" of "+fv.voters+". You can change your ballot until voting closes."):"");
  }
  gate("momentFinal",5,fv&&fv.submitted,fv&&fv.locked);
}

async function loadAsk(){
  try{
    var r=await api("/api/me/office-hours");
    if($("ohRemaining")) $("ohRemaining").textContent=r.remaining+" of "+r.max+" left";
    if($("btnChallenge")) $("btnChallenge").addEventListener("click",async function(){
    var n=Number(($("challengeNo")||{}).value||0);
    if(!n){ toast("Choose an evidence item"); return; }
    try{ await api("/api/me/challenge",{method:"POST",body:JSON.stringify({evidence_no:n})}); toast("Challenge recorded"); loadMoments(); }catch(e){ toast(e.message); }
  });
  if($("btnOfficeHours")) $("btnOfficeHours").disabled=r.remaining<=0;
    var h=$("ohHistory");
    if(h) h.innerHTML=(r.history||[]).map(function(q){
      return '<div class="card ask-entry"><p class="eyebrow">YOU ASKED'+(q.day?(" · DAY "+esc(q.day)):"")+'</p><p>'+fmt(q.question||q.q||"")+'</p>'+
        (q.reply||q.answer?'<p class="eyebrow red">THE ARCHIVIST</p><p>'+fmt(q.reply||q.answer)+'</p>':'<p class="muted small">Waiting for a reply…</p>')+'</div>';
    }).join('')||'<p class="muted small">Nothing asked yet. Questions are private between you and the Archivist.</p>';
  }catch(e){ if($("ohRemaining")) $("ohRemaining").textContent=""; }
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
    
var assessment=e.target.closest("[data-ev-status]");
if(assessment){
  setEvidenceAssessment(
    assessment.getAttribute("data-ev-status")
  );
  return;
}

var ev=e.target.closest("[data-ev-idx]");
if(ev){
  var idx=Number(ev.getAttribute("data-ev-idx"));
  var item=(window.__evidence||[])[idx];

  if(item){
    var m=$("evidenceModal");

    if(m){
      window.__selectedEvidence=item;

      m.hidden=false;
      m.setAttribute("aria-hidden","false");

      if($("evModalTitle")){
        $("evModalTitle").textContent=item.title||"Evidence";
      }

      if($("evModalBody")){
        $("evModalBody").innerHTML=fmt(item.text||"");
      }

      if($("evModalMeta")){
        $("evModalMeta").textContent=[
          item.no!=null?
            ("EXHIBIT "+String(item.no).padStart(2,"0")):
            (item.source||"EVIDENCE"),
          item.day?"DAY "+item.day:"",
          evidenceKind(item)
        ].filter(Boolean).join(" · ").toUpperCase();
      }

      var sp=document.querySelector(
        "#evidenceModal .sheet-prop"
      );

      if(sp){
        sp.innerHTML=kindGlyph(evidenceKind(item));
      }

      
var imageHost=$("evModalImage");
var modal=$("evidenceModal");

if(imageHost){
  imageHost.innerHTML="";

  if(item.image){
    var img=document.createElement("img");
    img.alt=item.title||"Evidence photograph";
    img.src=item.image;

    img.onerror=function(){
      imageHost.hidden=true;
      modal.classList.remove("has-exhibit-image");
    };

    img.onload=function(){
      imageHost.hidden=false;
      modal.classList.add("has-exhibit-image");
    };

    imageHost.appendChild(img);
    imageHost.hidden=false;
    modal.classList.add("has-exhibit-image");
  }else{
    imageHost.hidden=true;
    modal.classList.remove("has-exhibit-image");
  }
}


      var saved=(window.__evidenceNotes||{})[
        evidenceKey(item)
      ]||{};

      if($("evidencePrivateNote")){
        $("evidencePrivateNote").value=saved.note||"";
      }

      if($("evidenceNoteStatus")){
        $("evidenceNoteStatus").textContent=
          "Only you can see this assessment.";
      }

      setEvidenceAssessment(saved.status||"");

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
  
if($("btnSaveEvidenceNote")){
  $("btnSaveEvidenceNote").addEventListener(
    "click",
    saveEvidenceNote
  );
}

  if($("btnJoin")) $("btnJoin").addEventListener("click",function(){
    tryAutoJoin().then(acceptSession).catch(function(err){ if($("joinErr")){ $("joinErr").hidden=false; $("joinErr").textContent=err.message||"Join failed"; } });
  });
  if($("btnLogout")) $("btnLogout").addEventListener("click",function(){ TOKEN=null; try{localStorage.removeItem("lockin_token");}catch(e){} showJoin(); });
  if($("btnAbilityRun")) $("btnAbilityRun").addEventListener("click",function(){ runAbility(false); });
  if($("btnAbilityPreview")) $("btnAbilityPreview").addEventListener("click",function(){ runAbility(true); });
  if($("btnSubmitSuspects")) $("btnSubmitSuspects").addEventListener("click",async function(){
    try{ await api("/api/me/suspects",{method:"POST",body:JSON.stringify({suspect_a:($("suspectA")||{}).value||"",suspect_b:($("suspectB")||{}).value||""})}); toast("Suspects recorded"); loadMoments(); }catch(e){ toast(e.message); }
  });
  if($("btnFinalVote")) $("btnFinalVote").addEventListener("click",async function(){
    var exposed=Array.from(document.querySelectorAll("#finalExposed input:checked")).map(function(b){return b.value;});
    if(!($("finalVote")||{}).value){ toast("Choose who you think the Killer is"); return; }
    try{ await api("/api/me/final-vote",{method:"POST",body:JSON.stringify({vote:$("finalVote").value,exposed:exposed,lookout_path:(($("finalLookoutWrap")&&!$("finalLookoutWrap").hidden&&$("finalLookoutPath").value)||null)})}); toast("Ballot sealed"); loadMoments(); }catch(e){ toast(e.message); }
  });
  if($("btnOfficeHours")) $("btnOfficeHours").addEventListener("click",async function(){
    try{ var r=await api("/api/me/office-hours",{method:"POST",body:JSON.stringify({question:($("ohQuestion")||{}).value||""})}); if($("ohStatus")) $("ohStatus").textContent=r.reply||r.message||"Sent to the Archivist"; if($("ohQuestion")) $("ohQuestion").value=""; loadAsk(); }catch(e){ if($("ohStatus")) $("ohStatus").textContent=e.message; }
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
