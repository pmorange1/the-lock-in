(function(){
"use strict";
var DATA=null, cases=[], currentDay=1, selectedAbility=null, selectedPlayer="", sent={};
try{JSON.parse(localStorage.getItem("lockin_sent")||"[]").forEach(function(x){sent[x]=1;});}catch(e){}
var $=function(id){return document.getElementById(id);};
function esc(v){return String(v==null?"":v).split("&").join("&"+"amp;").split("<").join("&"+"lt;").split(">").join("&"+"gt;").split('"').join("&"+"quot;").split("'").join("&#39;");}
function toast(msg){var n=$("notice");if(!n)return;n.textContent=msg;n.hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(function(){n.hidden=true;},2600);}
async function api(path,opts){var r=await fetch(path,Object.assign({headers:{"Content-Type":"application/json"}},opts||{}));var j;try{j=await r.json();}catch(e){j={detail:"Server returned an unreadable response"};}if(!r.ok)throw new Error(j.detail||j.message||("Request failed ("+r.status+")"));return j;}
function players(){return (DATA&&DATA.players)||[];}
function playerOptions(){return players().map(function(p){return '<option value="'+esc(p.name)+'">'+esc(p.name)+(p.is_archivist?' · Archivist':'')+'</option>';}).join("");}
function setPlayerSelects(){["dossierPlayer","spPlayer","chPlayer","abilityPlayer"].forEach(function(id){if($(id))$(id).innerHTML=playerOptions();});["spA","spB"].forEach(function(id){if($(id))$(id).innerHTML='<option value="">Choose a suspect…</option>'+players().map(function(p){return '<option value="'+esc(p.name)+'">'+esc(p.name)+'</option>';}).join("");});}
function view(name){
  document.querySelectorAll("main section[id^=view-]").forEach(function(s){s.hidden=s.id!=="view-"+name;});
  document.querySelectorAll(".nav-item").forEach(function(b){b.classList.toggle("active",b.dataset.view===name);});
  document.querySelectorAll(".bottom-nav button").forEach(function(b){b.classList.toggle("active",b.dataset.view===name);});
  if(name==="journey")renderJourney();
  if(name==="players"){renderCast();loadInbox();refreshPressure();}
  if(name==="setup"){loadCases();renderSettings();loadBlast();}
  if(name==="files")renderEvidence();
}
function bindSubtabs(){
  document.querySelectorAll("[data-subtabs]").forEach(function(bar){
    bar.addEventListener("click",function(e){
      var btn=e.target.closest(".subtab"); if(!btn) return;
      var key=btn.getAttribute("data-sub");
      bar.querySelectorAll(".subtab").forEach(function(b){b.classList.toggle("active",b===btn);});
      var section=bar.closest("section");
      if(!section) return;
      section.querySelectorAll(".subpanel").forEach(function(p){p.hidden = p.getAttribute("data-subpanel")!==key;});
      if(key==="hub") loadInbox();
      if(key==="cast") renderCast();
      if(key==="soft") refreshPressure();
      if(key==="blast") loadBlast();
      if(key==="roster") renderSettings();
      if(key==="newcase") loadCases();
      if(key==="evidence") renderEvidence();
      if(key==="master"){var el=$("masterInline"); if(el && DATA){ el.hidden=false; el.textContent=DATA.master_file||"No master file."; }}
    });
  });
}
function openDrawer(){var d=$("drawer"),b=$("backdrop");if(d)d.classList.add("show");if(b)b.classList.add("show");}
function closeDrawer(){var d=$("drawer"),b=$("backdrop");if(d)d.classList.remove("show");if(b)b.classList.remove("show");}
function itemsForDay(d){var date=(DATA.dates||[])[d-1];return (DATA.items||[]).filter(function(x){return x.date===date;}).sort(function(a,b){return (a.time||"").localeCompare(b.time||"");});}
function itemCard(i){
  var done=!!(sent[i.id]||i.sent);
  var isDm=(i.target_type||"")!=="group";
  var who=isDm?("DM → "+esc(i.recipient||"unknown player")):"GROUP";
  var phoneHint=isDm&&i.phone?('<span class="muted small"> · '+esc(i.phone)+'</span>'):'';
  return '<article class="message-card'+(isDm?' is-dm':'')+'">'+
    '<div class="meta"><span>'+who+'</span><span>'+esc(i.time||"")+'</span></div>'+
    '<h3 data-open="'+esc(i.id)+'">'+esc(i.title||"Scheduled message")+'</h3>'+
    '<p>'+esc((i.body||"").replace(/[*_]/g,"").slice(0,190))+'</p>'+
    (isDm?'<p class="muted small">Send only to <b>'+esc(i.recipient||"")+'</b>'+phoneHint+'</p>':'')+
    '<div class="button-row">'+
    '<button class="btn secondary" data-copy="'+esc(i.id)+'">Copy</button>'+
    '<button class="btn secondary" data-wa="'+esc(i.id)+'">WhatsApp'+(isDm?' to player':'')+'</button>'+
    '<button class="btn '+(done?'secondary':'')+'" data-sent="'+esc(i.id)+'">'+(done?'Marked sent':'Mark sent')+'</button>'+
    '</div></article>';
}
function renderToday(){if(!DATA)return;var max=(DATA.dates||[]).length;currentDay=Math.max(1,Math.min(currentDay,max||1));if($("dayTitle"))$("dayTitle").textContent="Day "+currentDay+" of 5";if($("caseSub"))$("caseSub").textContent=DATA.case_name||"";if($("bannerTitle"))$("bannerTitle").textContent=DATA.case_name||"No active case";if($("bannerMeta"))$("bannerMeta").textContent=(DATA.total||"?")+" players · "+(DATA.archivist_variant||"Archivist agenda");if($("dateLabel"))$("dateLabel").textContent=(DATA.dates||[])[currentDay-1]||"";if($("sideMeta"))$("sideMeta").textContent=(DATA.case_id||"No case")+" · "+(DATA.archivist_name||"Archivist");if($("motiveLine"))$("motiveLine").textContent=DATA.motive_short?"Motive: "+DATA.motive_short:"";
if($("dayPills"))$("dayPills").innerHTML=[1,2,3,4,5].map(function(n){return '<button class="day-pill '+(n===currentDay?'active':'')+'" data-day="'+n+'" '+(n>max?'disabled':'')+'>DAY '+n+'</button>';}).join("");
var all=itemsForDay(currentDay),due=all.filter(function(i){return !(sent[i.id]||i.sent);}),done=all.filter(function(i){return sent[i.id]||i.sent;});if($("dueCount"))$("dueCount").textContent=due.length;if($("dueList"))$("dueList").innerHTML=due.length?due.map(itemCard).join(""):'<p class="empty">Nothing due for this day.</p>';if($("sentSummary"))$("sentSummary").textContent="Already marked sent ("+done.length+")";if($("sentList"))$("sentList").innerHTML=done.map(itemCard).join("")||'<p class="muted small">None.</p>';
var next=[];for(var d=currentDay+1;d<=max;d++)next=next.concat(itemsForDay(d).slice(0,2));if($("upNextList"))$("upNextList").innerHTML=next.slice(0,7).map(function(i){return '<div class="up-row" data-open="'+esc(i.id)+'"><b>'+esc(i.time||"")+'</b><span>'+esc(i.title||"Scheduled message")+'</span></div>';}).join("")||'<p class="muted small">End of schedule.</p>';}
function renderJourney(){if(!$("journeyList"))return;var html="";(DATA&&DATA.dates||[]).forEach(function(date,i){var items=itemsForDay(i+1);html+='<div class="journey-day"><div class="journey-day-head"><span>DAY '+(i+1)+'</span><b>'+esc(date)+'</b><small>'+items.length+' items</small></div>'+(items.map(itemCard).join("")||'<p class="muted small">No messages.</p>')+'</div>';});$("journeyList").innerHTML=html||'<p class="empty">Start a case to build the schedule.</p>';}
function renderCast(){if($("castBody"))$("castBody").innerHTML=players().map(function(p){return '<tr><td>'+esc(p.id)+'</td><td>'+esc(p.name)+(p.is_archivist?' <span class="tag">ARCHIVIST</span>':'')+'</td><td>'+esc(p.role_name)+'</td></tr>';}).join("")||'<tr><td colspan="3">No active cast.</td></tr>';setPlayerSelects();}
function renderEvidence(){if(!$("evidenceList"))return;$("evidenceList").innerHTML=((DATA&&DATA.evidence)||[]).map(function(e){return '<details class="evidence-card"><summary><b>E'+e.no+' · '+esc(e.title)+'</b><small>'+esc(e.reliability||"")+' · Day '+esc(e.day)+'</small></summary><p>'+esc(e.text)+'</p>'+(e.truth?'<p class="muted"><b>GM truth:</b> '+esc(e.truth)+'</p>':'')+'</details>';}).join("")||'<p class="empty">No evidence available.</p>';}
async function loadInbox(){
  try{
    var oh=await api("/api/gm/office-hours");
    if($("ohQuota"))$("ohQuota").textContent=(oh.players||[]).map(function(p){return p.name+": "+p.remaining+" left";}).join(" · ")||"No cast yet.";
    if($("ohList"))$("ohList").innerHTML=(oh.questions||[]).map(function(q){
      var pending=q.status!=="answered";
      return '<article class="message-card" style="margin-bottom:.6rem">'+'<div class="meta"><span>'+esc(q.player||"")+'</span><span>'+esc((q.at||"").replace("T"," ").replace("Z",""))+' · '+esc(q.status||"")+'</span></div>'+'<p style="margin:.35rem 0">'+esc(q.question||"")+'</p>'+(q.answer?'<p class="muted"><b>Answer:</b> '+esc(q.answer)+'</p>':'')+(pending?'<label class="small">Your answer<textarea data-oh-answer="'+q.id+'" rows="2" style="width:100%;margin:.35rem 0"></textarea></label>'+'<button class="btn" data-oh-send="'+q.id+'">Send answer</button>':'')+'</article>';
    }).join("")||'<p class="empty">No questions yet.</p>';
  }catch(e){if($("ohList"))$("ohList").innerHTML='<p class="error">'+esc(e.message)+'</p>';}
  try{
    var al=await api("/api/gm/ability-log");
    if($("abilityLogList"))$("abilityLogList").innerHTML=(al.uses||[]).map(function(u){
      return '<article class="message-card" style="margin-bottom:.6rem">'+'<div class="meta"><span>'+esc(u.player||"")+' · '+esc(u.name||u.key||"")+'</span><span>'+esc(u.date||"")+'</span></div>'+(u.arg?'<p class="muted small">Arg: '+esc(u.arg)+'</p>':'')+(u.reply?'<p><b>To player:</b> '+esc(u.reply)+'</p>':'')+(u.public?'<p><b>Public:</b> '+esc(u.public)+'</p>':'')+(u.gm_note?'<p class="muted"><b>GM note:</b> '+esc(u.gm_note)+'</p>':'')+'</article>';
    }).join("")||'<p class="empty">No spent abilities yet.</p>';
  }catch(e){if($("abilityLogList"))$("abilityLogList").innerHTML='<p class="error">'+esc(e.message)+'</p>';}
}
async function sendOhAnswer(id){var ta=document.querySelector('textarea[data-oh-answer="'+id+'"]');var answer=ta?ta.value:"";try{await api("/api/gm/office-hours/"+id+"/answer",{method:"POST",body:JSON.stringify({answer:answer})});toast("Answer saved.");loadInbox();}catch(e){toast(e.message);}}
async function loadRoster(){
  try{
    var r=await api("/api/roster");
    if($("rosterList")){
      $("rosterList").innerHTML=(r.players||[]).map(function(p){
        var isArch=p.name===r.archivist_name;
        return '<div class="panel" style="margin:.4rem 0;padding:.65rem;display:flex;justify-content:space-between;align-items:center;gap:.5rem">'+'<div><b>'+esc(p.name)+'</b>'+(isArch?' <span class="tag">ARCHIVIST</span>':'')+'</div>'+'<button class="btn secondary" data-roster-remove="'+esc(p.name)+'" '+(r.count<=5?'disabled':'')+'>Remove</button></div>';
      }).join("");
    }
    if($("rosterArchivist"))$("rosterArchivist").innerHTML=(r.players||[]).map(function(p){return '<option value="'+esc(p.name)+'" '+(p.name===r.archivist_name?'selected':'')+'>'+esc(p.name)+'</option>';}).join("");
    if($("rosterListNc"))$("rosterListNc").textContent=(r.players||[]).map(function(p){return p.name;}).join(", ")||"No roster yet";
  }catch(e){if($("rosterStatus"))$("rosterStatus").textContent=e.message;}
}
async function loadInvites(){
  try{
    var inv=await api("/api/gm/player-invites");
    if($("inviteCase"))$("inviteCase").textContent="Case code: "+(inv.case_code||"—");
    if($("playerInvites"))$("playerInvites").innerHTML=(inv.players||[]).map(function(p){
      var link=p.magic_link||p.link||"";
      return '<div class="panel" style="margin:.4rem 0;padding:.65rem"><b>'+esc(p.name||"")+'</b>'+'<div class="muted small" style="word-break:break-all;margin:.35rem 0">'+esc(link)+'</div>'+'<button class="btn secondary" data-copy-link="'+esc(link)+'">Copy link</button></div>';
    }).join("")||'<p class="empty">No invites yet.</p>';
  }catch(e){if($("playerInvites"))$("playerInvites").innerHTML='<p class="error">'+esc(e.message)+'</p>';}
}
function renderSettings(){loadRoster();loadInvites();var rows=[["Case",DATA&&DATA.case_name],["Case pack",DATA&&DATA.case_id],["Players",DATA&&DATA.total],["Voters",DATA&&DATA.voters],["Majority",DATA&&DATA.majority],["Archivist",DATA&&DATA.archivist_name],["Agenda",DATA&&DATA.archivist_variant],["Motive",DATA&&DATA.motive_short]];if($("settingsGrid"))$("settingsGrid").innerHTML=rows.map(function(r){return '<div><small>'+esc(r[0])+'</small><b>'+esc(r[1]==null?"—":r[1])+'</b></div>';}).join("");}
function findItem(id){return (DATA.items||[]).find(function(i){return i.id===id;});}
function openMessage(id){var i=findItem(id);if(!i)return;$("msgModalTitle").textContent=i.title||"Message";$("msgModalBody").textContent=i.body||"";$("msgModal").hidden=false;}
function openMaster(){if(!DATA)return toast("Start a case first.");if($("masterBody"))$("masterBody").textContent=DATA.master_file||"Master file unavailable.";if($("masterModal"))$("masterModal").hidden=false;}
async function copy(text){try{await navigator.clipboard.writeText(text||"");toast("Copied.");}catch(e){toast("Clipboard blocked.");}}
function wa(text, phone){var num=String(phone||"").replace(/[^0-9+]/g,"");var base=num?("https://wa.me/"+num.replace(/^\+/,"")+"?text="):"https://wa.me/?text=";window.open(base+encodeURIComponent(text||""),"_blank","noopener");}
function handleItems(e){var t=e.target.closest("[data-open],[data-copy],[data-wa],[data-sent],[data-oh-send],[data-roster-remove],[data-copy-link]");if(!t)return;if(t.dataset.ohSend!==undefined){sendOhAnswer(t.dataset.ohSend);return;}if(t.dataset.rosterRemove!==undefined){api("/api/roster/players/"+encodeURIComponent(t.dataset.rosterRemove),{method:"DELETE"}).then(loadRoster).catch(function(err){toast(err.message);});return;}if(t.dataset.copyLink!==undefined){copy(t.dataset.copyLink);return;}var id=t.dataset.open||t.dataset.copy||t.dataset.wa||t.dataset.sent;var i=findItem(id);if(t.dataset.open!==undefined){openMessage(id);return;}if(t.dataset.copy!==undefined){copy(i&&i.body);return;}if(t.dataset.wa!==undefined){wa(i&&i.body,i&&i.phone);return;}if(t.dataset.sent!==undefined){sent[id]=1;try{localStorage.setItem("lockin_sent",JSON.stringify(Object.keys(sent)));}catch(x){}renderToday();if($("view-journey")&&!$("view-journey").hidden)renderJourney();toast("Marked as sent on this device.");}}
async function loadCases(){try{cases=await api("/api/cases");if($("caseSelect"))$("caseSelect").innerHTML=cases.map(function(c){return '<option value="'+esc(c.id)+'">'+esc(c.name||c.id)+'</option>';}).join("");}catch(e){if($("ncStatus"))$("ncStatus").textContent=e.message;}}
async function startGame(){var btn=$("btnNewGame");if(btn)btn.disabled=true;if($("ncStatus"))$("ncStatus").textContent="Building a new run…";try{var payload={case_id:$("caseSelect").value};var ag=$("agendaSelect").value;if(ag)payload.archivist_variant=ag;if($("startDate").value)payload.start_date=$("startDate").value;var started=await api("/api/games",{method:"POST",body:JSON.stringify(payload)});sent={};try{localStorage.removeItem("lockin_sent");}catch(e){}if(started&&started.player_invites){if($("ncStatus"))$("ncStatus").textContent="Case code "+started.player_invites.case_code+" — open Roster for magic links.";}else{if($("ncStatus"))$("ncStatus").textContent="Case created.";}await loadData();try{loadInvites();}catch(x){}view("setup");var b=document.querySelector('[data-subtabs="setup"] [data-sub="blast"]');if(b)b.click();toast("New case ready. Send WhatsApp, then magic links.");}catch(e){if($("ncStatus"))$("ncStatus").textContent="Could not start: "+e.message;}finally{if(btn)btn.disabled=false;}}
async function refreshPressure(){try{var a=await api("/api/games/current/soft-pressure/suspects/recap");var b=await api("/api/games/current/soft-pressure/challenge/result");if($("suspectRecap"))$("suspectRecap").textContent=a.text||"";if($("challengeRecap"))$("challengeRecap").textContent=b.text||"";}catch(e){if($("suspectRecap"))$("suspectRecap").textContent=e.message;}}
function buildBlastText(){var caseName=(DATA&&DATA.case_name)||"the house";var arch=(DATA&&DATA.archivist_name)||"the Archivist";return "THE LOCK-IN IS LIVE 🔒\n\nRight. The doors are shut, the playlist is questionable, and the polite phase of the weekend is over.\n\nFive days of whispers, receipts, and people who swear they were upstairs the whole time.\n\n• Your *private case file* is ready (magic link from "+arch+" — do not share it)\n• Public evidence lands on the board when we say so\n• Talk to each other. The app is a torch, not a substitute for gossip\n\nCase: "+caseName+"\nRule one: nobody is as innocent as their group chat voice.\n\nSee you inside. 🕶️";}
async function loadBlast(){var body=$("blastBody");if(body) body.textContent=buildBlastText();try{var inv=await api("/api/gm/player-invites");var list=$("blastInviteList");if(!list) return;list.innerHTML=(inv.players||[]).map(function(p){var link=p.magic_link||p.link||"";return '<div class="panel" style="margin:.4rem 0;padding:.65rem">'+'<b>'+esc(p.name||"")+'</b>'+(p.is_archivist?' <span class="tag">ARCHIVIST</span>':'')+'<div class="muted small" style="margin:.35rem 0;word-break:break-all">'+esc(link||"No link yet")+'</div>'+'<div class="button-row">'+'<button class="btn secondary" data-blast-copy="'+esc(link)+'">Copy link</button>'+'<button class="btn secondary" data-blast-wa="'+esc(link)+'" data-blast-name="'+esc(p.name||'')+'">WhatsApp</button>'+'</div></div>';}).join("")||'<p class="empty">Generate a case first.</p>';}catch(e){if($("blastInviteList"))$("blastInviteList").innerHTML='<p class="error">'+esc(e.message)+'</p>';}}
async function loadData(){DATA=await api("/data.json");currentDay=DATA.current_day||1;(DATA.items||[]).forEach(function(i){if(i.sent)sent[i.id]=1;});renderToday();setPlayerSelects();}
function init(){
  document.querySelectorAll(".nav-item").forEach(function(b){b.addEventListener("click",function(){view(b.dataset.view);});});
  document.querySelectorAll(".bottom-nav button").forEach(function(b){b.addEventListener("click",function(){view(b.dataset.view);});});
  bindSubtabs();
  if($("openMasterBtn"))$("openMasterBtn").addEventListener("click",function(){var el=$("masterInline");if(el&&DATA){el.hidden=false;el.textContent=DATA.master_file||"No master file.";}openMaster();});
  document.body.addEventListener("click",handleItems);
  if($("dayPills"))$("dayPills").addEventListener("click",function(e){var b=e.target.closest("[data-day]");if(!b||b.disabled)return;currentDay=Number(b.dataset.day);renderToday();});
  if($("btnNewGame"))$("btnNewGame").addEventListener("click",startGame);
  if($("refreshInbox"))$("refreshInbox").addEventListener("click",loadInbox);
  if($("btnCopyBlast"))$("btnCopyBlast").addEventListener("click",async function(){try{await navigator.clipboard.writeText(buildBlastText());toast("Blast copied.");}catch(e){toast("Could not copy");}});
  if($("btnWaBlast"))$("btnWaBlast").addEventListener("click",function(){wa(buildBlastText());});
  if($("btnRefreshBlast"))$("btnRefreshBlast").addEventListener("click",loadBlast);
  document.body.addEventListener("click",function(e){var c=e.target.closest("[data-blast-copy]");if(c){navigator.clipboard.writeText(c.getAttribute("data-blast-copy")||"").then(function(){toast("Link copied");}).catch(function(){toast("Copy failed");});return;}var w=e.target.closest("[data-blast-wa]");if(w){var link=w.getAttribute("data-blast-wa")||"";var name=w.getAttribute("data-blast-name")||"you";wa("Hey "+name+" — your private Lock-In file is ready. Open this when you are alone:\n\n"+link+"\n\nDo not forward it. Keep it private.");}});
  if($("refreshInvites"))$("refreshInvites").addEventListener("click",function(){api("/api/gm/player-invites/refresh",{method:"POST",body:"{}"}).then(loadInvites).catch(function(e){toast(e.message);});});
  if($("rosterAddBtn"))$("rosterAddBtn").addEventListener("click",function(){var n=$("rosterNewName").value;api("/api/roster/players",{method:"POST",body:JSON.stringify({name:n})}).then(function(){$("rosterNewName").value="";loadRoster();}).catch(function(e){toast(e.message);});});
  if($("rosterSaveArch"))$("rosterSaveArch").addEventListener("click",function(){api("/api/roster",{method:"PUT",body:JSON.stringify({archivist_name:$("rosterArchivist").value})}).then(loadRoster).catch(function(e){toast(e.message);});});
  if($("saveSuspects"))$("saveSuspects").addEventListener("click",function(){api("/api/games/current/soft-pressure/suspects",{method:"POST",body:JSON.stringify({player:$("spPlayer").value,suspect_a:$("spA").value,suspect_b:$("spB").value})}).then(function(r){$("spStatus").textContent=r.message;refreshPressure();}).catch(function(e){$("spStatus").textContent=e.message;});});
  if($("saveChallenge"))$("saveChallenge").addEventListener("click",function(){api("/api/games/current/soft-pressure/challenge",{method:"POST",body:JSON.stringify({player:$("chPlayer").value,evidence_no:Number($("chEvidence").value)})}).then(function(r){$("chStatus").textContent=r.message;refreshPressure();}).catch(function(e){$("chStatus").textContent=e.message;});});
  if($("refreshPressure"))$("refreshPressure").addEventListener("click",refreshPressure);
  if($("buildReveal"))$("buildReveal").addEventListener("click",function(){api("/api/games/current/day5/reveal",{method:"POST",body:"{}"}).then(function(r){$("revealBody").hidden=false;$("revealBody").textContent=r.reveal_preview||"";}).catch(function(e){toast(e.message);});});
  document.querySelectorAll("[data-close]").forEach(function(b){b.addEventListener("click",function(){if($("masterModal"))$("masterModal").hidden=true;if($("msgModal"))$("msgModal").hidden=true;});});
  if($("copyMsg"))$("copyMsg").addEventListener("click",function(){copy($("msgModalBody").textContent);});
  if($("waMsg"))$("waMsg").addEventListener("click",function(){wa($("msgModalBody").textContent);});
  loadData().catch(function(e){toast(e.message);});
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();
})();
