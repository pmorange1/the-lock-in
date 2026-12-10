(function(){
"use strict";
var DATA=null, cases=[], currentDay=1, selectedAbility=null, selectedPlayer="", sent={};
try{JSON.parse(localStorage.getItem("lockin_sent")||"[]").forEach(function(x){sent[x]=1;});}catch(e){}
var $=function(id){return document.getElementById(id);};
function esc(v){return String(v==null?"":v).split("&").join("&"+"amp;").split("<").join("&"+"lt;").split(">").join("&"+"gt;").split('"').join("&"+"quot;").split("'").join("&#39;");}
function toast(msg){var n=$("notice");n.textContent=msg;n.hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(function(){n.hidden=true;},2600);}
async function api(path,opts){var r=await fetch(path,Object.assign({headers:{"Content-Type":"application/json"}},opts||{}));var j;try{j=await r.json();}catch(e){j={detail:"Server returned an unreadable response"};}if(!r.ok)throw new Error(j.detail||j.message||("Request failed ("+r.status+")"));return j;}
function players(){return (DATA&&DATA.players)||[];}
function playerOptions(){return players().map(function(p){return '<option value="'+esc(p.name)+'">'+esc(p.name)+(p.is_archivist?' · Archivist':'')+'</option>';}).join("");}
function setPlayerSelects(){["dossierPlayer","spPlayer","chPlayer","abilityPlayer"].forEach(function(id){$(id).innerHTML=playerOptions();});["spA","spB"].forEach(function(id){$(id).innerHTML='<option value="">Choose a suspect…</option>'+players().map(function(p){return '<option value="'+esc(p.name)+'">'+esc(p.name)+'</option>';}).join("");});}
function view(name){document.querySelectorAll("main section[id^=view-]").forEach(function(s){s.hidden=s.id!=="view-"+name;});document.querySelectorAll(".nav-item").forEach(function(b){b.classList.toggle("active",b.dataset.view===name);});closeDrawer();if(name==="cast")renderCast();if(name==="evidence")renderEvidence();if(name==="settings")renderSettings();if(name==="journey")renderJourney();if(name==="soft")refreshPressure();if(name==="inbox")loadInbox();if(name==="newcase")loadCases();}
function openDrawer(){$("drawer").classList.add("show");$("backdrop").classList.add("show");}
function closeDrawer(){$("drawer").classList.remove("show");$("backdrop").classList.remove("show");}
function itemsForDay(d){var date=(DATA.dates||[])[d-1];return (DATA.items||[]).filter(function(x){return x.date===date;}).sort(function(a,b){return (a.time||"").localeCompare(b.time||"");});}
function itemCard(i){var done=!!(sent[i.id]||i.sent);return '<article class="message-card"><div class="meta"><span>'+(i.target_type==="group"?"GROUP":"DM · "+esc(i.recipient||""))+'</span><span>'+esc(i.time||"")+'</span></div><h3 data-open="'+esc(i.id)+'">'+esc(i.title||"Scheduled message")+'</h3><p>'+esc((i.body||"").replace(/[*_]/g,"").slice(0,190))+'</p><div class="button-row"><button class="btn secondary" data-copy="'+esc(i.id)+'">Copy</button><button class="btn secondary" data-wa="'+esc(i.id)+'">WhatsApp</button><button class="btn '+(done?'secondary':'')+'" data-sent="'+esc(i.id)+'">'+(done?'Marked sent':'Mark sent')+'</button></div></article>';}
function renderToday(){if(!DATA)return;var max=(DATA.dates||[]).length;currentDay=Math.max(1,Math.min(currentDay,max||1));$("dayTitle").textContent="Day "+currentDay+" of 5";$("caseSub").textContent=DATA.case_name||"";$("bannerTitle").textContent=DATA.case_name||"No active case";$("bannerMeta").textContent=(DATA.total||"?")+" players · "+(DATA.archivist_variant||"Archivist agenda");$("dateLabel").textContent=(DATA.dates||[])[currentDay-1]||"";$("sideMeta").textContent=(DATA.case_id||"No case")+" · "+(DATA.archivist_name||"Archivist");$("motiveLine").textContent=DATA.motive_short?"Motive: "+DATA.motive_short:"";
$("dayPills").innerHTML=[1,2,3,4,5].map(function(n){return '<button class="day-pill '+(n===currentDay?'active':'')+'" data-day="'+n+'" '+(n>max?'disabled':'')+'>DAY '+n+'</button>';}).join("");
var all=itemsForDay(currentDay),due=all.filter(function(i){return !(sent[i.id]||i.sent);}),done=all.filter(function(i){return sent[i.id]||i.sent;});$("dueCount").textContent=due.length;$("dueList").innerHTML=due.length?due.map(itemCard).join(""):'<p class="empty">Nothing due for this day.</p>';$("sentSummary").textContent="Sent today ("+done.length+")";$("sentList").innerHTML=done.map(itemCard).join("")||'<p class="muted small">No messages marked sent.</p>';
var next=[];for(var d=currentDay+1;d<=max;d++)next=next.concat(itemsForDay(d).slice(0,2));$("upNextList").innerHTML=next.slice(0,7).map(function(i){return '<div class="up-row" data-open="'+esc(i.id)+'"><b>'+esc(i.time||"")+'</b><span>'+esc(i.title||"Scheduled message")+'</span></div>';}).join("")||'<p class="muted small">End of schedule.</p>';}
function renderJourney(){var html="";(DATA.dates||[]).forEach(function(date,i){var items=itemsForDay(i+1);html+='<div class="journey-day"><div class="journey-day-head"><span>DAY '+(i+1)+'</span><b>'+esc(date)+'</b><small>'+items.length+' scheduled items</small></div>'+(items.map(itemCard).join("")||'<p class="muted small">No scheduled messages.</p>')+'</div>';});$("journeyList").innerHTML=html||'<p class="empty">Start a case to build the journey.</p>';}
function renderCast(){$("castBody").innerHTML=players().map(function(p){return '<tr><td>'+esc(p.id)+'</td><td>'+esc(p.name)+(p.is_archivist?' <span class="tag">ARCHIVIST</span>':'')+'</td><td>'+esc(p.role_name)+'</td></tr>';}).join("")||'<tr><td colspan="3">No active cast.</td></tr>';setPlayerSelects();}
function renderEvidence(){$("evidenceList").innerHTML=((DATA&&DATA.evidence)||[]).map(function(e){return '<details class="evidence-card"><summary><b>E'+e.no+' · '+esc(e.title)+'</b><small>'+esc(e.reliability||"")+' · Day '+esc(e.day)+'</small></summary><p>'+esc(e.text)+'</p>'+(e.truth?'<p class="truth"><b>GM truth:</b> '+esc(e.truth)+'</p>':'')+'</details>';}).join("")||'<p class="empty">No evidence available.</p>';}
async function loadInbox(){
  try{
    var oh=await api("/api/gm/office-hours");
    $("ohQuota").textContent=(oh.players||[]).map(function(p){return p.name+": "+p.remaining+" left";}).join(" · ")||"No cast yet.";
    $("ohList").innerHTML=(oh.questions||[]).map(function(q){
      var pending=q.status!=="answered";
      return '<article class="message-card" style="margin-bottom:.6rem">'
        +'<div class="meta"><span>'+esc(q.player||"")+'</span><span>'+esc((q.at||"").replace("T"," ").replace("Z",""))+' · '+esc(q.status||"")+'</span></div>'
        +'<p style="margin:.35rem 0">'+esc(q.question||"")+'</p>'
        +(q.answer?'<p class="muted"><b>Answer:</b> '+esc(q.answer)+'</p>':'')
        +(pending?'<label class="small">Your answer<textarea data-oh-answer="'+q.id+'" rows="2" style="width:100%;margin:.35rem 0"></textarea></label>'
          +'<button class="btn" data-oh-send="'+q.id+'">Send answer</button>':'')
        +'</article>';
    }).join("")||'<p class="empty">No questions yet from the player app.</p>';
  }catch(e){$("ohList").innerHTML='<p class="error">'+esc(e.message)+'</p>';}
  try{
    var al=await api("/api/gm/ability-log");
    $("abilityLogList").innerHTML=(al.uses||[]).map(function(u){
      return '<article class="message-card" style="margin-bottom:.6rem">'
        +'<div class="meta"><span>'+esc(u.player||"")+' · '+esc(u.name||u.key||"")+'</span><span>'+esc(u.date||"")+'</span></div>'
        +(u.arg?'<p class="muted small">Arg: '+esc(u.arg)+'</p>':'')
        +(u.reply?'<p><b>To player:</b> '+esc(u.reply)+'</p>':'')
        +(u.public?'<p><b>Public:</b> '+esc(u.public)+'</p>':'')
        +(u.gm_note?'<p class="truth"><b>GM note:</b> '+esc(u.gm_note)+'</p>':'')
        +((u.tips||[]).map(function(t){return '<p class="muted small">Tip → '+esc(t.name)+': '+esc(t.message)+'</p>';}).join(""))
        +'</article>';
    }).join("")||'<p class="empty">No spent abilities yet.</p>';
  }catch(e){$("abilityLogList").innerHTML='<p class="error">'+esc(e.message)+'</p>';}
}
async function sendOhAnswer(id){
  var ta=document.querySelector('textarea[data-oh-answer="'+id+'"]');
  var answer=ta?ta.value:"";
  try{
    await api("/api/gm/office-hours/"+id+"/answer",{method:"POST",body:JSON.stringify({answer:answer})});
    toast("Answer saved — player will see it in Ask.");
    loadInbox();
  }catch(e){toast(e.message);}
}
async function loadRoster(){
  try{
    var r=await api("/api/roster");
    var list=$("rosterList");
    if(list){
      list.innerHTML=(r.players||[]).map(function(p){
        var isArch=p.name===r.archivist_name;
        return '<div class="panel" style="margin:.4rem 0;padding:.65rem;display:flex;justify-content:space-between;align-items:center;gap:.5rem">'
          +'<div><b>'+esc(p.name)+'</b>'+(isArch?' <span class="tag">ARCHIVIST</span>':'')+'</div>'
          +'<button class="btn secondary" data-roster-remove="'+esc(p.name)+'" '+(r.count<=5?'disabled':'')+'>Remove</button></div>';
      }).join("");
    }
    var sel=$("rosterArchivist");
    if(sel){
      sel.innerHTML=(r.players||[]).map(function(p){
        return '<option value="'+esc(p.name)+'" '+(p.name===r.archivist_name?'selected':'')+'>'+esc(p.name)+'</option>';
      }).join("");
    }
    var nc=$("rosterListNc");
    if(nc){
      nc.textContent="Roster ("+r.count+"): "+(r.players||[]).map(function(p){return p.name;}).join(", ")+" · Archivist: "+r.archivist_name;
    }
    if($("rosterStatus")) $("rosterStatus").textContent=r.count+" players (need 5–8)";
  }catch(e){if($("rosterStatus"))$("rosterStatus").textContent=e.message;}
}
async function rosterAdd(){
  var name=($("rosterNewName")&&$("rosterNewName").value||"").trim();
  if(!name)return;
  try{
    await api("/api/roster/players",{method:"POST",body:JSON.stringify({name:name})});
    $("rosterNewName").value="";
    toast("Added "+name);
    loadRoster();
  }catch(e){if($("rosterStatus"))$("rosterStatus").textContent=e.message;toast(e.message);}
}
async function rosterRemove(name){
  try{
    await api("/api/roster/players/"+encodeURIComponent(name),{method:"DELETE"});
    toast("Removed "+name);
    loadRoster();
  }catch(e){toast(e.message);}
}
async function rosterSetArch(){
  var name=$("rosterArchivist").value;
  try{
    await api("/api/roster",{method:"PUT",body:JSON.stringify({archivist_name:name})});
    toast("Archivist set to "+name);
    loadRoster();
  }catch(e){toast(e.message);}
}
async function loadInvites(){try{var r=await api("/api/gm/player-invites");$("inviteCase").textContent="Case code: "+(r.case_code||"—")+" · "+(r.case_name||"");var origin=location.origin;$("playerInvites").innerHTML=(r.players||[]).map(function(p){var link=origin+(p.magic_path||("/player?token="));return '<div class="panel" style="margin:.5rem 0;padding:.75rem"><b>'+esc(p.name)+(p.is_archivist?' · Archivist':'')+'</b><div class="muted small">PIN '+esc(p.pin)+'</div><div class="button-row" style="margin-top:.4rem"><button class="btn" data-copy-link="'+esc(link)+'">Copy invite link</button><button class="btn secondary" data-copy-invite="'+esc(p.pin)+'">Copy PIN</button></div></div>';}).join("")||'<p class="muted">Generate a case to create magic links.</p>';}catch(e){if($("inviteCase"))$("inviteCase").textContent=e.message;if($("playerInvites"))$("playerInvites").innerHTML="";}}
function renderSettings(){loadRoster();loadInvites();var rows=[["Case",DATA&&DATA.case_name],["Case pack ID",DATA&&DATA.case_id],["Players",DATA&&DATA.total],["Voters",DATA&&DATA.voters],["Majority required",DATA&&DATA.majority],["Archivist",DATA&&DATA.archivist_name],["Agenda",DATA&&DATA.archivist_variant],["Motive",DATA&&DATA.motive_short],["Scheduled messages",DATA&&(DATA.items||[]).length]];$("settingsGrid").innerHTML=rows.map(function(r){return '<div><small>'+esc(r[0])+'</small><b>'+esc(r[1]==null?"—":r[1])+'</b></div>';}).join("");}
function findItem(id){return (DATA.items||[]).find(function(i){return i.id===id;});}
function openMessage(id){var i=findItem(id);if(!i)return;$("msgModalTitle").textContent=i.title||"Message";$("msgModalBody").textContent=i.body||"";window.currentMessage=i.body||"";$("msgModal").hidden=false;}
function openMaster(){if(!DATA)return toast("Start a case first.");$("masterBody").textContent=DATA.master_file||"Master file unavailable.";$("masterModal").hidden=false;closeDrawer();}
function closeModal(which){$(which==="master"?"masterModal":"msgModal").hidden=true;}
function wa(text){window.open("https://wa.me/?text="+encodeURIComponent(text||""),"_blank","noopener");}
async function copy(text){try{await navigator.clipboard.writeText(text||"");toast("Copied to clipboard.");}catch(e){toast("Clipboard access was blocked by the browser.");}}
function handleItems(e){var t=e.target.closest("[data-open],[data-copy],[data-wa],[data-sent]");if(!t)return;var id=t.dataset.open||t.dataset.copy||t.dataset.wa||t.dataset.sent;var i=findItem(id);if(t.dataset.open!==undefined){openMessage(id);return;}if(t.dataset.copy!==undefined){copy(i&&i.body);return;}if(t.dataset.wa!==undefined){wa(i&&i.body);return;}if(t.dataset.sent!==undefined){sent[id]=1;try{localStorage.setItem("lockin_sent",JSON.stringify(Object.keys(sent)));}catch(x){}renderToday();if(!$("view-journey").hidden)renderJourney();toast("Marked as sent on this device.");}}
async function loadCases(){loadRoster();try{cases=await api("/api/cases");$("caseSelect").innerHTML=cases.map(function(c){return '<option value="'+esc(c.id)+'">'+esc(c.name||c.id)+'</option>';}).join("");updateCaseBlurb();}catch(e){$("caseBlurb").textContent="Could not load case packs: "+e.message;}}
function updateCaseBlurb(){var c=cases.find(function(x){return x.id===$("caseSelect").value;});$("caseBlurb").textContent=c?c.blurb||"":"Select a case pack.";}
async function startGame(){var btn=$("btnNewGame");btn.disabled=true;$("ncStatus").textContent="Building a new run…";try{var payload={case_id:$("caseSelect").value};var ag=$("agendaSelect").value;if(ag)payload.archivist_variant=ag;if($("startDate").value)payload.start_date=$("startDate").value;var started=await api("/api/games",{method:"POST",body:JSON.stringify(payload)});sent={};try{localStorage.removeItem("lockin_sent");}catch(e){}if(started&&started.player_invites){$("ncStatus").textContent="Case code "+started.player_invites.case_code+" — open Settings for magic invite links.";}else{$("ncStatus").textContent="Case created. Loading the new dashboard…";}await loadData();try{loadInvites();}catch(x){}view("today");toast("New case generated. Copy magic links from Case settings.");}catch(e){$("ncStatus").textContent="Could not start case: "+e.message;}finally{btn.disabled=false;}}
async function loadData(){DATA=await api("/data.json");currentDay=DATA.current_day||1;(DATA.items||[]).forEach(function(i){if(i.sent)sent[i.id]=1;});renderToday();setPlayerSelects();}
async function dossier(){var name=$("dossierPlayer").value;if(!name)return;try{var r=await api("/api/games/current/dossier/"+encodeURIComponent(name));$("dossierBody").textContent=r.text;$("dossierBody").hidden=false;}catch(e){$("dossierBody").textContent=e.message;$("dossierBody").hidden=false;}}
async function saveSuspects(){var a=$("spA").value,b=$("spB").value;if(!a||!b||a===b){$("spStatus").textContent="Choose two different suspects.";return;}try{var r=await api("/api/games/current/soft-pressure/suspects",{method:"POST",body:JSON.stringify({player:$("spPlayer").value,suspect_a:a,suspect_b:b})});$("spStatus").textContent=r.message||"Recorded.";refreshPressure();}catch(e){$("spStatus").textContent=e.message;}}
async function saveChallenge(){try{var r=await api("/api/games/current/soft-pressure/challenge",{method:"POST",body:JSON.stringify({player:$("chPlayer").value,evidence_no:Number($("chEvidence").value)})});$("chStatus").textContent=r.message||"Recorded.";refreshPressure();}catch(e){$("chStatus").textContent=e.message;}}
async function refreshPressure(){try{var a=await api("/api/games/current/soft-pressure/suspects/recap"),b=await api("/api/games/current/soft-pressure/challenge/result");$("suspectRecap").textContent=a.text||"No suspect picks recorded.";$("challengeRecap").textContent=b.text||"No challenge recorded.";}catch(e){$("suspectRecap").textContent=e.message;$("challengeRecap").textContent=e.message;}}
async function loadAbilities(){var name=$("abilityPlayer").value;if(!name)return;selectedPlayer=name;$("abilityList").innerHTML='<p class="muted">Loading…</p>';$("abilityRunner").hidden=true;try{var r=await api("/api/games/current/abilities/"+encodeURIComponent(name));$("abilityList").innerHTML='<p class="muted small">Role: '+esc(r.role)+'</p>'+(r.abilities||[]).map(function(a){return '<div class="ability-row"><div><b>'+esc(a.name)+'</b><small>'+esc(a.blurb||"")+'</small><small>Uses: '+a.used+' / '+(a.limit==="day"?"daily":a.limit)+'</small></div><button class="btn secondary" data-ability="'+esc(a.key)+'" data-name="'+esc(a.name)+'" data-blurb="'+esc(a.blurb||"")+'">Select</button></div>';}).join("")||'<p class="empty">This role has no abilities.</p>';}catch(e){$("abilityList").innerHTML='<p class="error">'+esc(e.message)+'</p>';}}
function selectAbility(btn){selectedAbility=btn.dataset.ability;$("abilityTitle").textContent=btn.dataset.name;$("abilityBlurb").textContent=btn.dataset.blurb;$("abilityArg").value="";$("abilityResult").hidden=true;$("abilityRunner").hidden=false;}
async function runAbility(preview){if(!selectedAbility||!selectedPlayer)return;var payload={player:selectedPlayer,key:selectedAbility,arg:$("abilityArg").value||null,preview:preview};try{var r=await api("/api/games/current/abilities/use",{method:"POST",body:JSON.stringify(payload)});var lines=[];if(r.reply)lines.push("REPLY TO PLAYER\n"+r.reply);if(r.public)lines.push("PUBLIC MESSAGE\n"+r.public);(r.tips||[]).forEach(function(t){lines.push("EXTRA MESSAGE TO "+t.name+"\n"+t.message);});if(r.gm_note)lines.push("GM NOTE\n"+r.gm_note);$("abilityResult").textContent=(preview?"PREVIEW — NOT SPENT\n\n":"RESOLVED — USE LOGGED\n\n")+lines.join("\n\n");$("abilityResult").hidden=false;if(!preview)loadAbilities();}catch(e){$("abilityResult").textContent=e.message;$("abilityResult").hidden=false;}}
async function reveal(){try{var r=await api("/api/games/current/day5/reveal",{method:"POST",body:"{}"});$("revealBody").textContent=r.reveal_preview||"Reveal generated."; $("revealBody").hidden=false;}catch(e){$("revealBody").textContent=e.message;$("revealBody").hidden=false;}}
function bind(){
$("menuBtn").addEventListener("click",openDrawer);$("closeDrawer").addEventListener("click",closeDrawer);$("backdrop").addEventListener("click",closeDrawer);
document.querySelectorAll(".nav-item").forEach(function(b){b.addEventListener("click",function(){var v=b.dataset.view;if(v==="master"){openMaster();return;}view(v);});});
document.querySelectorAll("[data-close]").forEach(function(b){b.addEventListener("click",function(){closeModal(b.dataset.close);});});
$("dayPills").addEventListener("click",function(e){var b=e.target.closest("[data-day]");if(b&&!b.disabled){currentDay=Number(b.dataset.day);renderToday();}});
$("dueList").addEventListener("click",handleItems);$("sentList").addEventListener("click",handleItems);$("journeyList").addEventListener("click",handleItems);$("upNextList").addEventListener("click",handleItems);
$("copyMsg").addEventListener("click",function(){copy(window.currentMessage);});$("waMsg").addEventListener("click",function(){wa(window.currentMessage);});
$("caseSelect").addEventListener("change",updateCaseBlurb);$("btnNewGame").addEventListener("click",startGame);
$("loadDossier").addEventListener("click",dossier);$("saveSuspects").addEventListener("click",saveSuspects);$("saveChallenge").addEventListener("click",saveChallenge);$("refreshPressure").addEventListener("click",refreshPressure);
$("loadAbilities").addEventListener("click",loadAbilities);$("abilityList").addEventListener("click",function(e){var b=e.target.closest("[data-ability]");if(b)selectAbility(b);});$("previewAbility").addEventListener("click",function(){runAbility(true);});$("useAbility").addEventListener("click",function(){runAbility(false);});$("buildReveal").addEventListener("click",reveal);
if($("refreshInvites"))$("refreshInvites").addEventListener("click",async function(){try{await api("/api/gm/player-invites/refresh",{method:"POST",body:"{}"});}catch(e){}loadInvites();toast("Invite links updated");});
if($("refreshInbox"))$("refreshInbox").addEventListener("click",loadInbox);
if($("ohList"))$("ohList").addEventListener("click",function(e){var b=e.target.closest("[data-oh-send]");if(b)sendOhAnswer(Number(b.getAttribute("data-oh-send")));});
if($("rosterAddBtn"))$("rosterAddBtn").addEventListener("click",rosterAdd);
if($("rosterSaveArch"))$("rosterSaveArch").addEventListener("click",rosterSetArch);
if($("rosterList"))$("rosterList").addEventListener("click",function(e){var b=e.target.closest("[data-roster-remove]");if(b)rosterRemove(b.getAttribute("data-roster-remove"));});
if($("playerInvites"))$("playerInvites").addEventListener("click",function(e){var a=e.target.closest("[data-copy-invite]");if(a){copy(a.getAttribute("data-copy-invite"));return;}var b=e.target.closest("[data-copy-link]");if(b){copy(b.getAttribute("data-copy-link"));}});
}
async function init(){bind();$("startDate").value=new Date().toISOString().slice(0,10);await loadCases();try{await loadData();}catch(e){$("dayTitle").textContent="No active case";$("caseSub").textContent="Create a new case to begin."; $("dueList").innerHTML='<p class="empty">No active game. Open New case to generate one.</p>';$("sideMeta").textContent="No active case";}}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();
})();
