(function(){
  var DATA=null, currentDay=3, sentSet={};
  try{ JSON.parse(localStorage.getItem("lockin_sent")||"[]").forEach(function(id){sentSet[id]=1;}); }catch(e){}

  function esc(s){
    return String(s==null?"":s)
      .split("&").join("&"+"amp;")
      .split("<").join("&"+"lt;")
      .split(">").join("&"+"gt;")
      .split('"').join("&"+"quot;");
  }
  function toast(m){
    var t=document.createElement("div");
    t.textContent=m;
    t.style.cssText="position:fixed;bottom:1rem;left:50%;transform:translateX(-50%);background:#141414;color:#fff;font-size:.875rem;padding:.45rem .85rem;border-radius:.4rem;z-index:100";
    document.body.appendChild(t);
    setTimeout(function(){t.remove();},1400);
  }
  function openDrawer(){ document.getElementById("drawer").classList.add("show"); document.getElementById("backdrop").classList.add("show"); }
  function closeDrawer(){ document.getElementById("drawer").classList.remove("show"); document.getElementById("backdrop").classList.remove("show"); }

  function showView(name){
    ["today","cast","evidence","soft","settings","newcase"].forEach(function(v){
      var el=document.getElementById("view-"+v);
      if(el) el.hidden = (v!==name);
    });
    document.querySelectorAll(".nav-item").forEach(function(b){
      b.classList.toggle("active", b.getAttribute("data-view")===name);
    });
    closeDrawer();
    if(name==="cast") renderCast();
    if(name==="evidence") renderEvidence();
    if(name==="settings") renderSettings();
  }
  function openMaster(){
    document.getElementById("masterBody").textContent=(DATA&&DATA.master_file)||"No master file yet. Start a game first.";
    document.getElementById("masterModal").hidden=false;
    closeDrawer();
  }
  function closeMaster(){ document.getElementById("masterModal").hidden=true; }
  function findItem(id){
    if(!DATA||!DATA.items) return null;
    for(var i=0;i<DATA.items.length;i++) if(DATA.items[i].id===id) return DATA.items[i];
    return null;
  }
  function openMsg(id){
    var item=findItem(id); if(!item) return;
    document.getElementById("msgModalTitle").textContent=item.title||"";
    document.getElementById("msgModalBody").textContent=item.body||"";
    window._msgCopy=item.body||"";
    document.getElementById("msgModal").hidden=false;
  }
  function closeMsg(){ document.getElementById("msgModal").hidden=true; }
  function waLink(text){ return "https://wa.me/?text="+encodeURIComponent(text||""); }
  function itemsForDay(day){
    if(!DATA||!DATA.dates||!DATA.items) return [];
    var date=DATA.dates[day-1];
    return DATA.items.filter(function(i){ return i.date===date; });
  }
  function cardHTML(item){
    var isGroup=item.target_type==="group";
    var badge=isGroup?"GROUP":("DM · "+esc(item.recipient||""));
    var preview=(item.body||"").replace(/\*/g,"").replace(/_/g,"").slice(0,180);
    return '<article class="msg-card">'+
      '<div class="msg-card-top"><span class="msg-badge">'+badge+'</span><span class="msg-time">'+esc(item.time||"")+'</span></div>'+
      '<h3 class="msg-title" data-open="'+esc(item.id)+'">'+esc(item.title)+'</h3>'+
      '<p class="msg-preview line-clamp">'+esc(preview)+'</p>'+
      '<div class="msg-actions">'+
        '<button type="button" class="btn-ghost" data-copy="'+esc(item.id)+'">Copy</button>'+
        '<button type="button" class="btn-ghost" data-wa="'+esc(item.id)+'">Open WhatsApp</button>'+
      '</div>'+
      '<button type="button" class="btn-mark" data-sent="'+esc(item.id)+'">Mark sent</button>'+
    '</article>';
  }
  function sentCardHTML(item){
    return '<div class="msg-card" style="opacity:.7">'+
      '<div class="msg-card-top"><span class="msg-badge">'+(item.target_type==="group"?"GROUP":"DM")+'</span><span class="msg-time">'+esc(item.time||"")+'</span></div>'+
      '<div class="msg-title" style="font-size:1.1rem;cursor:pointer" data-open="'+esc(item.id)+'">'+esc(item.title)+'</div></div>';
  }

  function renderToday(){
    if(!DATA) return;
    currentDay=Math.min(currentDay,(DATA.dates&&DATA.dates.length)||1)||1;
    document.getElementById("dayTitle").textContent="Day "+currentDay+" of 5";
    document.getElementById("caseSub").textContent=DATA.case_name||"";
    document.getElementById("bannerTitle").textContent=DATA.case_name||"-";
    document.getElementById("bannerMeta").textContent=(DATA.total||"?")+" investigators · "+(DATA.archivist_variant||"Archivist");
    document.getElementById("dateLabel").textContent=DATA.dates&&DATA.dates[currentDay-1]?DATA.dates[currentDay-1]:"";
    document.getElementById("sideMeta").textContent=(DATA.case_id||"")+" · "+(DATA.archivist_name||"Five days. Everyone has a secret.");
    document.getElementById("motiveLine").textContent=DATA.motive_short?("Motive: "+DATA.motive_short):"";

    var pills="";
    for(var n=1;n<=5;n++){
      var on=n===currentDay, has=n<=((DATA.dates&&DATA.dates.length)||0), done=n<currentDay&&has;
      pills+='<button type="button" class="day-tab'+(on?" active":"")+(done?" done":"")+'" data-day="'+n+'" '+(has?"":"disabled")+'>'+
        "D"+n+(done?" ✓":"")+'</button>';
    }
    document.getElementById("dayPills").innerHTML=pills;

    var dayItems=itemsForDay(currentDay);
    var due=dayItems.filter(function(i){ return !sentSet[i.id]&&!i.sent; });
    var sent=dayItems.filter(function(i){ return sentSet[i.id]||i.sent; });
    document.getElementById("dueCount").textContent=String(due.length);
    document.getElementById("dueList").innerHTML=due.length?due.map(cardHTML).join(""):'<p class="empty">Nothing due — open New case and Start game.</p>';
    document.getElementById("sentSummary").textContent="Sent today ("+sent.length+")";
    document.getElementById("sentList").innerHTML=sent.length?sent.map(sentCardHTML).join(""):'<p class="muted small" style="padding:.5rem">No messages marked sent yet.</p>';

    var up=[];
    for(var d=currentDay+1;d<=Math.min(5,(DATA.dates&&DATA.dates.length)||0);d++) up=up.concat(itemsForDay(d).slice(0,2));
    up=up.slice(0,7);
    document.getElementById("upNextList").innerHTML=up.length?up.map(function(i){
      return '<div class="up-row" data-open="'+esc(i.id)+'">'+
        '<span class="up-time">'+esc(i.time||"-")+'</span>'+
        '<div style="min-width:0;flex:1"><div class="up-title">'+esc(i.title)+'</div>'+
        '<div class="up-meta">'+(i.target_type==="dm"?esc(i.recipient):"Group message")+'</div></div></div>';
    }).join(""):'<p class="muted small">End of schedule</p>';
  }
  function renderCast(){
    document.getElementById("castBody").innerHTML=((DATA&&DATA.players)||[]).map(function(p){
      return '<tr><td style="font-family:monospace;font-size:12px">'+esc(p.id)+'</td><td>'+esc(p.name)+(p.is_archivist?' <span style="color:#b91c1c;font-size:10px">ARCH</span>':'')+'</td><td class="muted">'+esc(p.role_name)+'</td></tr>';
    }).join("");
  }
  function renderEvidence(){
    document.getElementById("evidenceList").innerHTML=((DATA&&DATA.evidence)||[]).map(function(e){
      return '<details class="ev-card"><summary><strong>E'+e.no+'</strong> '+esc(e.title)+' <span class="muted" style="font-size:11px;margin-left:.35rem">'+esc(e.reliability||"")+'</span></summary>'+
        '<div class="body msg-body">'+esc(e.text)+'</div>'+
        (e.truth?'<div class="body muted" style="border-top:0;padding-top:0">Truth: '+esc(e.truth)+'</div>':'')+
        '</details>';
    }).join("")||'<p class="empty">No evidence yet.</p>';
  }
  function renderSettings(){
    if(!DATA) return;
    var rows=[["Case",DATA.case_name],["Players",DATA.total],["Majority",DATA.majority],["Archivist",DATA.archivist_name],["Agenda",DATA.archivist_variant],["Motive",DATA.motive_short],["Schedule items",(DATA.items||[]).length]];
    document.getElementById("settingsGrid").innerHTML=rows.map(function(r){
      return '<div><dt>'+esc(r[0])+'</dt><dd>'+esc(String(r[1]==null?"-":r[1]))+'</dd></div>';
    }).join("");
  }

  function onDueClick(e){
    var sent=e.target.closest("[data-sent]");
    var copy=e.target.closest("[data-copy]");
    var wa=e.target.closest("[data-wa]");
    var open=e.target.closest("[data-open]");
    if(sent){
      sentSet[sent.getAttribute("data-sent")]=1;
      try{ localStorage.setItem("lockin_sent", JSON.stringify(Object.keys(sentSet))); }catch(err){}
      renderToday(); toast("Marked sent"); return;
    }
    if(copy){
      var item=findItem(copy.getAttribute("data-copy"));
      if(navigator.clipboard) navigator.clipboard.writeText((item&&item.body)||"");
      toast("Copied"); return;
    }
    if(wa){
      var it=findItem(wa.getAttribute("data-wa"));
      window.open(waLink((it&&it.body)||""), "_blank"); return;
    }
    if(open) openMsg(open.getAttribute("data-open"));
  }

  function bind(){
    document.getElementById("menuBtn").addEventListener("click", function(e){ e.preventDefault(); openDrawer(); });
    document.getElementById("closeDrawer").addEventListener("click", function(e){ e.preventDefault(); closeDrawer(); });
    document.getElementById("backdrop").addEventListener("click", closeDrawer);
    document.getElementById("closeMaster").addEventListener("click", closeMaster);
    document.getElementById("masterScrim").addEventListener("click", closeMaster);
    document.getElementById("closeMsg").addEventListener("click", closeMsg);
    document.getElementById("msgScrim").addEventListener("click", closeMsg);
    document.getElementById("copyMsg").addEventListener("click", function(){
      if(navigator.clipboard) navigator.clipboard.writeText(window._msgCopy||"");
      toast("Copied");
    });
    document.getElementById("waMsg").addEventListener("click", function(){
      window.open(waLink(window._msgCopy||""), "_blank");
    });
    document.querySelectorAll(".nav-item").forEach(function(btn){
      btn.addEventListener("click", function(e){
        e.preventDefault();
        var v=btn.getAttribute("data-view");
        if(v==="master"){ openMaster(); return; }
        showView(v);
      });
    });
    document.getElementById("dayPills").addEventListener("click", function(e){
      var t=e.target.closest("[data-day]"); if(!t) return;
      currentDay=parseInt(t.getAttribute("data-day"),10); renderToday();
    });
    document.getElementById("dueList").addEventListener("click", onDueClick);
    document.getElementById("sentList").addEventListener("click", onDueClick);
    document.getElementById("upNextList").addEventListener("click", function(e){
      var open=e.target.closest("[data-open]"); if(open) openMsg(open.getAttribute("data-open"));
    });
    document.getElementById("btnNewGame").addEventListener("click", function(){
      var el=document.getElementById("ncStatus");
      el.textContent="Starting game…";
      fetch("/api/games",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({case_id:"cotswolds",seed:42})})
        .then(function(r){ return r.json().then(function(j){ return {ok:r.ok,j:j}; }); })
        .then(function(res){
          if(res.ok){ el.textContent="OK — reloading…"; setTimeout(function(){ location.reload(); },700); }
          else el.textContent="Error: "+(res.j.detail||JSON.stringify(res.j));
        })
        .catch(function(){ el.textContent="Request failed"; });
    });
  }

  function load(){
    bind();
    fetch("/data.json").then(function(r){ if(!r.ok) throw new Error("no"); return r.json(); })
      .then(function(d){
        DATA=d;
        if(DATA.items) DATA.items.forEach(function(i){ if(i.sent) sentSet[i.id]=1; });
        currentDay=DATA.current_day||3;
        renderToday();
      })
      .catch(function(){
        document.getElementById("dueList").innerHTML='<p class="empty">No game yet. Open <strong>New case</strong> and tap Start game.</p>';
        document.getElementById("dayTitle").textContent="No active case";
      });
  }
  if(document.readyState==="loading") document.addEventListener("DOMContentLoaded", load);
  else load();
})();
