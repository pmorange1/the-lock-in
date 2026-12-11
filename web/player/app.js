(function(){
"use strict";
var TOKEN=null, ME=null, selectedAbility=null;
var $=function(id){return document.getElementById(id);};
function esc(v){return String(v==null?"":v).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");}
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
  $("view-join").hidden=true;
  $("view-app").hidden=false;
  document.body.classList.add("is-logged-in");
  document.body.classList.remove("is-join");
}
function showJoin(){
  $("view-app").hidden=true;
  $("view-join").hidden=false;
  document.body.classList.remove("is-logged-in");
  document.body.classList.add("is-join");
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
    var remain=Math.max(0, total-day);
    if($("homeDay")){
      if(remain===0) $("homeDay").textContent="Final day";
      else if(remain===1) $("homeDay").textContent="One day remains";
      else $("homeDay").textContent=remain+" days remain";
    }
    if($("homeDayBadge")){ $("homeDayBadge").textContent="DAY "+day; $("homeDayBadge").hidden=false; }
    if($("homeSub")) $("homeSub").textContent=(data.case_name||"The house")+(data.date?" · "+data.date:"");
    var moods={
      1:["The house is quiet. That will not last.","Everyone is still performing politeness.","The weekend has a pulse. You can feel it under the floorboards."],
      2:["Stories are starting to diverge.","Someone smiled too long at breakfast.","The walls are learning names."],
      3:["Someone is keeping score.","Trust is becoming a limited resource.","A careful person would start choosing sides."],
      4:["The walls are thinner tonight.","Late evidence always arrives with an agenda.","People get louder when they are cornered."],
      5:["Last chance to decide who you trust.","Whatever you still believe — say it out loud.","The house is waiting for a name."]
    };
    var pool=moods[day]||moods[1];
    if($("homeMood")) $("homeMood").textContent=pool[Math.floor(Math.random()*pool.length)];
    var social={
      1:{title:"Find out who was near Door 1.",body:"Ask two people where they were after midnight. Do not use the app as a substitute for the conversation.",tab:"dossier",cta:"Read your story first"},
      2:{title:"Compare one public fact face to face.",body:"Pick a single piece of evidence and walk it around the room. Watch who gets careful.",tab:"evidence",cta:"Open the board"},
      3:{title:"Name two people you distrust — then defend it out loud.",body:"The seal under Votes is secondary. The argument is the game.",tab:"moments",cta:"When you are ready"},
      4:{title:"Challenge one story before the board hardens.",body:"Which account of Door 1 feels rehearsed? Push once, then listen.",tab:"moments",cta:"Open votes"},
      5:{title:"Say the name you believe.",body:"Seal a ballot when you are ready. Until then — one more hard conversation.",tab:"moments",cta:"Open the ballot"}
    };
    var sp=social[day]||social[1];
    if((data.private_count||0)>0 && day<=2){
      sp={title:"You are holding private knowledge.",body:"Read it alone. Then decide who is safe to test with a fraction of it.",tab:"home",cta:null};
    }
    if($("nextMoveTitle")) $("nextMoveTitle").textContent=sp.title;
    if($("nextMoveBody")) $("nextMoveBody").textContent=sp.body;
    var nbtn=$("nextMoveBtn");
    if(nbtn){
      if(sp.tab && sp.tab!=="home" && sp.cta){
        nbtn.hidden=false; nbtn.textContent=sp.cta;
        nbtn.onclick=function(){ tab(sp.tab); };
      } else nbtn.hidden=true;
    }
    var whispers={
      1:["Do not announce your role.","Ask where people slept.","Notice who changes the subject."],
      2:["Trade one observation, not your whole theory.","If someone is too helpful, ask why.","Evidence is not the same as truth."],
      3:["Alliances form whether you admit it or not.","Silence is also a vote.","Who is steering the group chat?"],
      4:["Planted facts love confident speakers.","Ask for the second version of every story.","Fatigue makes people honest — and sloppy."],
      5:["Certainty is a performance.","You can revise until the Archivist closes the door.","Leave one truth unsaid if you must — but not the ballot."]
    };
    var w=whispers[day]||whispers[1];
    if($("homeWhisper")){
      $("homeWhisper").hidden=false;
      $("homeWhisper").textContent=w[Math.floor(Math.random()*w.length)];
    }
    var priv=data.private_items||[], pub=data.public_items||[];
    if($("statPrivate")) $("statPrivate").textContent=String(data.private_count!=null?data.private_count:priv.length);
    if($("statEvidence")) $("statEvidence").textContent=String(pub.length);
    var ph=$("homePrivate");
    if(ph){
      if(!priv.length){
        ph.innerHTML='<div class="empty-ritual"><p class="eyebrow red">Nothing in your pocket yet</p><p class="serif empty-title">The Archivist has not singled you out.</p><p class="muted">When private material arrives, it lands here — not on the group board. Until then, talk to the room.</p></div>';
      } else {
        ph.innerHTML=priv.slice(0,6).map(function(item){
          return '<article class="card private-drop"><div class="row-between"><span class="pill pill-accent">PRIVATE</span><span class="muted small">'+esc(item.time||"")+'</span></div><h3 class="card-title">'+esc(item.title||"For you")+'</h3><p class="muted">'+esc(item.preview||"")+'</p></article>';
        }).join("");
      }
    }
    var fh=$("homeFeed");
    if(fh){
      if(!pub.length){
        fh.innerHTML='<div class="empty-ritual"><p class="eyebrow">The house has not spoken</p><p class="serif empty-title">'+(day<=1?"Daylight is still clean.":"No new public drop today.")+'</p><p class="muted">'+(day<=1?"Public evidence usually begins once the first cracks show. Use the quiet.":"Check again after the Archivist posts — or go press someone in person.")+'</p></div>';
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
    $("dossierStructured").querySelectorAll("details.story-reveal").forEach(function(det){
      det.addEventListener("toggle",function(){ var hint=det.querySelector(".story-reveal-hint"); if(hint) hint.textContent=det.open?"Tap to hide":"Tap to reveal"; });
    });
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
function renderEvidence(filter){
  var list=window.__evidence||[];
  var filtered=list.filter(function(e){
    if(filter==="solid") return (e.reliability||"")==="solid";
    if(filter==="unclear") return (e.reliability||"")==="unclear";
    return true;
  });
  if(!filtered.length){
    $("evidenceList").innerHTML='<div class="ev-empty"><p class="serif">The board is still clear.</p><p class="muted small">When the Archivist posts evidence, it appears here for everyone.</p></div>';
    return;
  }
  var byDay={};
  filtered.forEach(function(e){ var d=String(e.day||"?"); (byDay[d]=byDay[d]||[]).push(e); });
  var days=Object.keys(byDay).sort(function(a,b){return Number(a)-Number(b);});
  var html="";
  days.forEach(function(d){
    html+='<div class="ev-day-label">Day '+esc(d)+'</div>';
    html+=byDay[d].map(function(e){
      var rel=(e.reliability||"").toLowerCase();
      var relClass=rel==="solid"?"rel-solid":(rel==="unclear"?"rel-unclear":"rel-unknown");
      var relLabel=rel==="solid"?"Solid":(rel==="unclear"?"Unclear":"Posted");
      var preview=(e.text||"").trim().slice(0,110);
      return '<details class="ev-card '+relClass+'">'+'<summary>'+'<span class="ev-no">E'+esc(e.no)+'</span>'+'<span class="ev-main">'+'<span class="ev-title">'+esc(e.title||"Evidence")+'</span>'+'<span class="ev-preview muted">'+esc(preview)+(preview.length>=110?"…":"")+'</span>'+'</span>'+'<span class="ev-rel">'+esc(relLabel)+'</span>'+'</summary>'+'<div class="ev-body"><p>'+esc(e.text||"")+'</p></div>'+'</details>';
    }).join("");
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
    if(!m) return;
    var go=m.getAttribute("data-go");
    if(go){ e.preventDefault(); tab(go); }
  });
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
  function finishLogin(){
    return loadMe().then(function(){
      showApp(); tab("home");
      try{ history.replaceState({}, "", "/player"); }catch(e){}
    });
  }
  function joinWithForm(){
    var code=($("caseCode").value||"").trim();
    var name=($("joinName").value||"").trim();
    var pin=($("joinPin").value||"").trim();
    if(!code||!name||!pin) return Promise.reject(new Error("Missing join details"));
    return api("/api/auth/join",{method:"POST",body:JSON.stringify({case_code:code,name:name,pin:pin})}).then(function(res){
      TOKEN=res.token; try{localStorage.setItem("lockin_token",TOKEN);}catch(e){}
      return finishLogin();
    });
  }
  try{
    var q=new URLSearchParams(location.search);
    if(q.get("code")){ $("caseCode").value=q.get("code")||""; }
    if(q.get("name")){ $("joinName").value=q.get("name")||""; }
    if(q.get("pin")){ $("joinPin").value=q.get("pin")||""; }
    var hasInvite = !!(q.get("token") || (q.get("code") && q.get("name") && q.get("pin")));
    if(hasInvite){
      var chain = Promise.resolve();
      if(q.get("token")){
        chain = api("/api/auth/magic?token="+encodeURIComponent(q.get("token")),{method:"POST"}).then(function(res){
          TOKEN=res.token; try{localStorage.setItem("lockin_token",TOKEN);}catch(e){}
          return finishLogin();
        });
      } else {
        chain = joinWithForm();
      }
      chain.catch(function(){ return joinWithForm(); }).catch(function(err){
        showJoin();
        if($("joinErr")){ $("joinErr").hidden=false; $("joinErr").textContent=(err&&err.message)?err.message:"Could not open your file — check the details or ask for a fresh link."; }
      });
      return;
    }
  }catch(e){}
  bootFromStorage();
}
if(document.readyState==="loading") document.addEventListener("DOMContentLoaded",init); else init();
})();
