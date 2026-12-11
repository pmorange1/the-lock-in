(function(){
"use strict";
var TOKEN=null;
var $=function(id){return document.getElementById(id);};
function esc(v){return String(v==null?"":v).split("&").join("&amp;").split("<").join("&lt;").split(">").join("&gt;").split('"').join("&quot;");}
function toast(msg){var n=$("joinStatus");if(n){n.textContent=msg;}}
async function api(path,opts){
  opts=opts||{};
  var headers=Object.assign({"Content-Type":"application/json"},opts.headers||{});
  if(TOKEN) headers.Authorization="Bearer "+TOKEN;
  var r=await fetch(path,Object.assign({},opts,{headers:headers}));
  var j;try{j=await r.json();}catch(e){j={detail:"Bad response"};}
  if(!r.ok) throw new Error(j.detail||j.message||("Error "+r.status));
  return j;
}
var seenPostIds=(function(){try{return new Set(JSON.parse(localStorage.getItem("lockin_seen_posts")||"[]"));}catch(e){return new Set();}})();
function markSeen(ids){(ids||[]).forEach(function(id){if(id)seenPostIds.add(id);});try{localStorage.setItem("lockin_seen_posts",JSON.stringify(Array.from(seenPostIds)));}catch(e){}}
function isNewPost(id){return id&&!seenPostIds.has(id);}
function showJoin(){$("joinScreen").hidden=false;$("appScreen").hidden=true;}
function showApp(){$("joinScreen").hidden=true;$("appScreen").hidden=false;}
function tab(name){
  ["home","dossier","evidence","more","abilities","ask","moments"].forEach(function(t){var p=$("tab-"+t);if(p)p.hidden=t!==name;});
  document.querySelectorAll("#playerTabs .tab").forEach(function(b){b.classList.toggle("active",b.getAttribute("data-tab")===name||(name==="abilities"||name==="ask"||name==="moments")&&b.getAttribute("data-tab")==="more");});
  if(name==="home") loadHome();
  if(name==="dossier") loadDossier();
  if(name==="evidence") loadEvidence();
}
function closeEvidenceSheet(){var m=$("evidenceModal");if(!m)return;m.hidden=true;m.setAttribute("aria-hidden","true");document.body.classList.remove("sheet-open");}
function openIntelSheet(item,kind){
  var m=$("evidenceModal");if(!m||!item)return;
  markSeen([item.id]);
  var isPrivate=kind==="private";
  m.hidden=false;m.setAttribute("aria-hidden","false");
  m.className="sheet-modal "+(isPrivate?"kind-private":"kind-house");
  if($("sheetProp"))$("sheetProp").innerHTML=isPrivate?"<div class=\"prop-envelope\"><span>SEALED</span></div>":"<div class=\"prop-bulletin\"><span>HOUSE BOARD</span></div>";
  if($("sheetNo"))$("sheetNo").textContent=isPrivate?"FOR YOU":"PUBLIC";
  if($("sheetRel")){$("sheetRel").textContent=isPrivate?"Private":"Shared";}
  if($("sheetDay"))$("sheetDay").textContent=item.time||"";
  if($("sheetTitle"))$("sheetTitle").textContent=item.title||(isPrivate?"Sealed note":"House post");
  var body=(item.body||item.preview||"").replace(/\*/g,"").replace(/_/g,"");
  if($("sheetBody"))$("sheetBody").textContent=body;
  var foot=m.querySelector(".sheet-foot");
  if(foot)foot.textContent=isPrivate?"Only you can see this · use it carefully":"Shared with the whole house · handle carefully";
  document.body.classList.add("sheet-open");
}
function openPrivateSheet(id){var list=window.__privateItems||[];var item=list.find(function(x){return x.id===id;});if(item)openIntelSheet(item,"private");}
function openPublicSheet(id){var list=window.__publicItems||[];var item=list.find(function(x){return x.id===id;});if(item)openIntelSheet(item,"house");}
function openEvidenceSheet(e){
  var m=$("evidenceModal");if(!m||!e)return;
  m.hidden=false;m.setAttribute("aria-hidden","false");
  m.className="sheet-modal kind-object";
  if($("sheetProp"))$("sheetProp").innerHTML="<div class=\"prop-bulletin\"><span>EVIDENCE</span></div>";
  if($("sheetNo"))$("sheetNo").textContent=e.no!=null?("#"+e.no):"";
  if($("sheetRel"))$("sheetRel").textContent=e.reliability||"";
  if($("sheetDay"))$("sheetDay").textContent=e.day!=null?("Day "+e.day):"";
  if($("sheetTitle"))$("sheetTitle").textContent=e.title||"Evidence";
  if($("sheetBody"))$("sheetBody").textContent=e.text||"";
  document.body.classList.add("sheet-open");
}
async function loadHome(){
  try{
    var data=await api("/api/public/today");
    var day=data.current_day||1;
    var total=data.total_days||5;
    if($("homeDay"))$("homeDay").textContent="Day "+day;
    if($("homeDayBadge")){$("homeDayBadge").textContent="DAY "+day;$("homeDayBadge").hidden=false;}
    if($("homeSub"))$("homeSub").textContent=(data.case_name||"The house")+(data.date?" · "+data.date:"");
    var moods={1:["The house is quiet. That will not last."],2:["Stories are starting to diverge."],3:["Someone is keeping score."],4:["The walls are thinner tonight."],5:["Last chance to decide who you trust."]};
    if($("homeMood"))$("homeMood").textContent=(moods[day]||moods[1])[0];
    var social={1:{title:"Find out who was near Door 1.",body:"Ask two people where they were after midnight."},2:{title:"Compare one public fact face to face.",body:"Pick a single piece of evidence and walk it around the room."},3:{title:"Name two people you distrust — then defend it out loud.",body:"The argument is the game."},4:{title:"Challenge one story before the board hardens.",body:"Which account feels rehearsed?"},5:{title:"Say the name you believe.",body:"Seal a ballot when you are ready."}};
    var sp=social[day]||social[1];
    if($("nextMoveTitle"))$("nextMoveTitle").textContent=sp.title;
    if($("nextMoveBody"))$("nextMoveBody").textContent=sp.body;
    var priv=data.private_items||[], pub=data.public_items||[];
    var newPriv=priv.filter(function(it){return isNewPost(it.id);});
    var newPub=pub.filter(function(it){return isNewPost(it.id);});
    var pulse=$("homePulse");
    if(pulse){
      var nNew=newPriv.length+newPub.length;
      if(nNew>0){
        pulse.hidden=false;
        pulse.innerHTML="<span class=\"pulse-dot\"></span><b>"+nNew+" new</b> · "+(newPriv.length&&newPub.length?(newPriv.length+" sealed, "+newPub.length+" for the house"):newPriv.length?(newPriv.length===1?"A sealed note arrived for you":newPriv.length+" sealed notes for you"):(newPub.length===1?"The house posted something new":newPub.length+" new posts from the house"));
      } else { pulse.hidden=true; pulse.innerHTML=""; }
    }
    if($("statPrivate"))$("statPrivate").textContent=String(data.private_count!=null?data.private_count:priv.length);
    if($("statEvidence"))$("statEvidence").textContent=String(pub.length);
    var ph=$("homePrivate");
    if(ph){
      if(!priv.length){ ph.innerHTML="<div class=\"empty-ritual\"><p class=\"eyebrow red\">Nothing in your pocket yet</p><p class=\"muted\">When private material arrives, it lands here.</p></div>"; }
      else {
        window.__privateItems=priv;
        ph.innerHTML=priv.slice(0,8).map(function(item){
          var neu=isNewPost(item.id);
          return "<article class=\"envelope private-drop"+(neu?" is-new":"")+"\" data-open-private=\""+esc(item.id)+"\"><div class=\"envelope-body\"><div class=\"row-between\"><span class=\"pill\">"+(neu?"NEW · SEALED":"SEALED")+"</span><span class=\"muted small\">"+esc(item.time||"")+"</span></div><h3 class=\"card-title\">"+esc(item.title||"For you")+"</h3><p class=\"muted\">"+esc(item.preview||"Tap to open")+"</p><p class=\"open-hint\">Tap to open</p></div></article>";
        }).join("");
      }
    }
    var fh=$("homeFeed");
    if(fh){
      if(!pub.length){ fh.innerHTML="<div class=\"empty-ritual\"><p class=\"eyebrow\">The house has not spoken</p><p class=\"muted\">Check again after the Archivist posts.</p></div>"; }
      else {
        window.__publicItems=pub;
        fh.innerHTML=pub.slice(0,8).map(function(item){
          var neu=isNewPost(item.id);
          return "<article class=\"card house-drop"+(neu?" is-new":"")+"\" data-open-public=\""+esc(item.id)+"\"><div class=\"row-between\"><span class=\"pill\">"+(neu?"NEW · HOUSE":"HOUSE")+"</span><span class=\"muted small\">"+esc(item.time||"")+"</span></div><h3 class=\"card-title\">"+esc(item.title||"Update")+"</h3><p class=\"muted\">"+esc(item.preview||"")+"</p><p class=\"open-hint\">Tap to open</p></article>";
        }).join("");
      }
    }
  }catch(e){ toast(e.message||"Could not load today"); }
}
async function loadDossier(){
  try{
    var d=await api("/api/me/dossier");
    if($("dossierTitle"))$("dossierTitle").textContent=d.role_name||"Your role";
    if($("dossierRole"))$("dossierRole").textContent=d.oneline||"";
    var parts=[];
    if(d.objective) parts.push("<div class=\"card\"><h3>Objective</h3><p>"+esc(d.objective)+"</p></div>");
    if((d.knows||[]).length) parts.push("<div class=\"card\"><h3>You know</h3><ul>"+(d.knows||[]).map(function(x){return "<li>"+esc(x)+"</li>";}).join("")+"</ul></div>");
    if((d.secret||[]).length) parts.push("<div class=\"card\"><h3>Keep private</h3><ul>"+(d.secret||[]).map(function(x){return "<li>"+esc(x)+"</li>";}).join("")+"</ul></div>");
    if($("dossierStructured"))$("dossierStructured").innerHTML=parts.join("")||("<pre class=\"panel\">"+esc(d.text||"")+"</pre>");
  }catch(e){ if($("dossierStructured"))$("dossierStructured").innerHTML="<p class=\"error\">"+esc(e.message)+"</p>"; }
}
async function loadEvidence(){
  try{
    var list=await api("/api/public/evidence");
    window.__evidence=list||[];
    if($("evidenceCountBadge"))$("evidenceCountBadge").textContent=(list||[]).length+" items";
    if($("evidenceList")){
      if(!(list||[]).length) $("evidenceList").innerHTML="<p class=\"muted\">No evidence released yet.</p>";
      else $("evidenceList").innerHTML=list.map(function(e){
        return "<button type=\"button\" class=\"ev-card\" data-ev-key=\""+esc(String(e.no)+"-"+String(e.day))+"\"><span class=\"muted small\">Day "+esc(String(e.day))+" · #"+esc(String(e.no))+"</span><h3>"+esc(e.title||"")+"</h3><p class=\"muted\">"+esc((e.text||"").slice(0,120))+"</p></button>";
      }).join("");
    }
  }catch(e){ if($("evidenceList"))$("evidenceList").innerHTML="<p class=\"error\">"+esc(e.message)+"</p>"; }
}
function acceptSession(res){
  TOKEN=res.token;
  try{localStorage.setItem("lockin_token",TOKEN);}catch(e){}
  showApp(); tab("home");
}
async function finishLogin(){ try{ await api("/api/me"); showApp(); tab("home"); }catch(e){ showJoin(); } }
function init(){
  document.querySelectorAll(".tab").forEach(function(b){b.addEventListener("click",function(){tab(b.getAttribute("data-tab"));});});
  document.body.addEventListener("click",function(e){
    var m=e.target.closest("[data-go]"); if(m){ tab(m.getAttribute("data-go")); return; }
    var card=e.target.closest(".ev-card[data-ev-key]");
    if(card){
      var key=card.getAttribute("data-ev-key")||""; var parts=key.split("-");
      var item=null; (window.__evidence||[]).some(function(ev){ if(String(ev.no)===String(parts[0])&&String(ev.day)===String(parts[1])){item=ev;return true;} return false; });
      if(item) openEvidenceSheet(item); return;
    }
    var priv=e.target.closest("[data-open-private]"); if(priv){ openPrivateSheet(priv.getAttribute("data-open-private")); return; }
    var pub=e.target.closest("[data-open-public]"); if(pub){ openPublicSheet(pub.getAttribute("data-open-public")); return; }
    if(e.target.closest("[data-close-sheet]")) closeEvidenceSheet();
  });
  document.addEventListener("keydown",function(e){ if(e.key==="Escape") closeEvidenceSheet(); });
  if($("btnJoin"))$("btnJoin").addEventListener("click",async function(){
    try{
      var res=await api("/api/auth/join",{method:"POST",body:JSON.stringify({case_code:($("caseCode").value||"").trim(),name:($("joinName").value||"").trim(),pin:($("joinPin").value||"").trim()})});
      acceptSession(res);
    }catch(err){ if($("joinErr")){$("joinErr").hidden=false;$("joinErr").textContent=err.message;} }
  });
  if($("btnLogout"))$("btnLogout").addEventListener("click",function(){TOKEN=null;try{localStorage.removeItem("lockin_token");}catch(e){} showJoin();});
  if($("btnSuspects"))$("btnSuspects").addEventListener("click",async function(){try{var r=await api("/api/me/suspects",{method:"POST",body:JSON.stringify({suspect_a:$("suspectA").value,suspect_b:$("suspectB").value})});$("suspectStatus").textContent=r.message||"Saved";}catch(e){$("suspectStatus").textContent=e.message;}});
  if($("btnChallenge"))$("btnChallenge").addEventListener("click",async function(){try{var r=await api("/api/me/challenge",{method:"POST",body:JSON.stringify({evidence_no:Number($("challengeNo").value)})});$("challengeStatus").textContent=r.message||"Saved";}catch(e){$("challengeStatus").textContent=e.message;}});
  if($("btnFinalVote"))$("btnFinalVote").addEventListener("click",async function(){try{var r=await api("/api/me/final-vote",{method:"POST",body:JSON.stringify({vote:$("finalVote").value})});$("finalStatus").textContent=r.message||"Sealed";}catch(e){$("finalStatus").textContent=e.message;}});
  if($("btnAsk"))$("btnAsk").addEventListener("click",async function(){try{var r=await api("/api/me/office-hours",{method:"POST",body:JSON.stringify({question:$("ohQuestion").value})});$("ohStatus").textContent=r.reply||r.message||"Sent";}catch(e){$("ohStatus").textContent=e.message;}});
  try{
    var q=new URLSearchParams(location.search);
    if(q.get("code"))$("caseCode").value=q.get("code")||"";
    if(q.get("name"))$("joinName").value=q.get("name")||"";
    if(q.get("pin"))$("joinPin").value=q.get("pin")||"";
    var shortId=(q.get("i")||q.get("invite")||"").trim();
    if(shortId){
      showJoin();
      api("/api/auth/invite?i="+encodeURIComponent(shortId),{method:"POST"}).then(acceptSession).catch(function(err){
        if($("joinErr")){$("joinErr").hidden=false;$("joinErr").textContent=err.message||"Could not open invite";}
      });
      return;
    }
    if(q.get("token")){
      api("/api/auth/magic?token="+encodeURIComponent(q.get("token")),{method:"POST"}).then(acceptSession).catch(function(){showJoin();});
      return;
    }
  }catch(e){}
  try{ TOKEN=localStorage.getItem("lockin_token"); }catch(e){}
  if(TOKEN) finishLogin(); else showJoin();
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();
})();
