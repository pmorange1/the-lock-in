(function(){
  var DATA=null, currentDay=3, sentSet={};
  try{ JSON.parse(localStorage.getItem("lockin_sent")||"[]").forEach(function(id){sentSet[id]=1;}); }catch(e){}

  function esc(s){
    return String(s==null?"":s)
      .replace(/&/g,"\u0026amp;")
      .replace(/</g,"\u003clt;")
      .replace(/>/g,"\u003egt;")
      .replace(/"/g,"\u0022");
  }
  // fix lt/gt tags after unicode prefix
  function esc2(s){
    return String(s==null?"":s)
      .split("&").join("&"+"amp;")
      .split("<").join("&"+"lt;")
      .split(">").join("&"+"gt;")
      .split('"').join("&"+"quot;");
  }
  esc = esc2;

  function toast(m){
    var t=document.createElement("div");
    t.textContent=m;
    t.style.cssText="position:fixed;bottom:1rem;left:50%;transform:translateX(-50%);background:#141414;color:#fff;font-size:.875rem;padding:.4rem .75rem;border-radius:.35rem;z-index:100";
    document.body.appendChild(t);
    setTimeout(function(){t.remove();},1500);
  }
  function openDrawer(){
    document.getElementById("drawer").classList.add("show");
    document.getElementById("backdrop").classList.add("show");
  }
  function closeDrawer(){
    document.getElementById("drawer").classList.remove("show");
    document.getElementById("backdrop").classList.remove("show");
  }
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
    document.getElementById("masterModal").style.display="block";
    closeDrawer();
  }
  function closeMaster(){ document.getElementById("masterModal").style.display="none"; }
  function openMsg(id){
    if(!DATA||!DATA.items) return;
    var item=null;
    for(var i=0;i<DATA.items.length;i++){ if(DATA.items[i].id===id){ item=DATA.items[i]; break; } }
    if(!item) return;
    document.getElementById("msgModalTitle").textContent=item.title||"";
    document.getElementById("msgModalBody").textContent=item.body||"";
    window._msgCopy=item.body||"";
    document.getElementById("msgModal").style.display="block";
  }
  function closeMsg(){ document.getElementById("msgModal").style.display="none"; }

  function itemsForDay(day){
    if(!DATA||!DATA.dates||!DATA.items) return [];
    var date=DATA.dates[day-1];
    return DATA.items.filter(function(i){ return i.date===date; });
  }
  function cardHTML(item){
    var label=item.target_type==="group"?"GROUP":("DM · "+(item.recipient||""));
    var preview=(item.body||"").replace(/\*/g,"").slice(0,160);
    return '<article style="background:#fff;border:1px solid #e6e1da;border-radius:.75rem;padding:.75rem;margin-bottom:.75rem">'+
      '<div style="display:flex;justify-content:space-between;font-size:10px;color:#6b6b6b;text-transform:uppercase"><span>'+esc(label)+'</span><span>'+esc(item.time||"")+'</span></div>'+
      '<h3 class="serif" style="font-size:1.125rem;font-weight:600;margin:.35rem 0;cursor:pointer" data-open="'+esc(item.id)+'">'+esc(item.title)+'</h3>'+
      '<p class="line-clamp-3 msg-body" style="font-size:.875rem;color:#6b6b6b;margin:0 0 .5rem">'+esc(preview)+'</p>'+
      '<div style="display:flex;flex-wrap:wrap;gap:.35rem">'+
      '<button type="button" data-copy="'+esc(item.id)+'" style="font-size:12px;border:1px solid #e6e1da;background:#fff;padding:.35rem .6rem;border-radius:.35rem;cursor:pointer">Copy</button>'+
      '<button type="button" data-open="'+esc(item.id)+'" style="font-size:12px;border:1px solid #e6e1da;background:#fff;padding:.35rem .6rem;border-radius:.35rem;cursor:pointer">Expand</button>'+
      '<button type="button" data-sent="'+esc(item.id)+'" style="margin-left:auto;font-size:12px;background:#141414;color:#fff;border:0;padding:.35rem .75rem;border-radius:.35rem;cursor:pointer">Mark sent</button></div></article>';
  }
  function renderToday(){
    if(!DATA) return;
    currentDay=Math.min(currentDay,(DATA.dates&&DATA.dates.length)||1)||1;
    document.getElementById("dayTitle").textContent="Day "+currentDay+" of 5";
    document.getElementById("caseSub").textContent=DATA.case_name||"";
    document.getElementById("bannerTitle").textContent=DATA.case_name||"-";
    document.getElementById("bannerMeta").textContent=(DATA.total||"?")+" investigators · "+(DATA.archivist_variant||"-");
    document.getElementById("sideMeta").textContent=(DATA.case_id||"")+" · "+(DATA.archivist_name||"");
    document.getElementById("motiveLine").textContent=DATA.motive_short?("Motive: "+DATA.motive_short):"";
    var pills="";
    for(var n=1;n<=5;n++){
      var on=n===currentDay, has=n<=((DATA.dates&&DATA.dates.length)||0);
      pills+='<button type="button" data-day="'+n+'" style="padding:.5rem 1rem;font-size:.875rem;border:0;background:'+(on?"#fff":"transparent")+';color:'+(on?"#141414":"#6b6b6b")+';border-bottom:'+(on?"2px solid #b91c1c":"2px solid transparent")+';font-weight:'+(on?"600":"400")+';cursor:pointer;opacity:'+(has?"1":".4")+'" '+(has?"":"disabled")+'>D'+n+'</button>';
    }
    document.getElementById("dayPills").innerHTML=pills;
    var due=itemsForDay(currentDay).filter(function(i){ return !sentSet[i.id]&&!i.sent; });
    document.getElementById("dueCount").textContent=String(due.length);
    document.getElementById("dueList").innerHTML=due.length?due.map(cardHTML).join(""):'<p style="text-align:center;color:#6b6b6b;font-size:.875rem;padding:1.5rem;border:1px dashed #e6e1da;border-radius:.75rem">Nothing due — open New case and Start game.</p>';
    var up=[];
    for(var d=currentDay+1;d<=Math.min(5,(DATA.dates&&DATA.dates.length)||0);d++){
      up=up.concat(itemsForDay(d).slice(0,2));
    }
    up=up.slice(0,6);
    document.getElementById("upNextList").innerHTML=up.length?up.map(function(i){
      return '<div data-open="'+esc(i.id)+'" style="display:flex;gap:.5rem;padding:.5rem 0;border-bottom:1px solid #e6e1da;cursor:pointer">'+
        '<span style="width:2.25rem;font-size:12px;color:#6b6b6b">'+esc(i.time||"-")+'</span>'+
        '<div style="min-width:0;flex:1"><div style="font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">'+esc(i.title)+'</div>'+
        '<div style="font-size:10px;color:#6b6b6b">'+(i.target_type==="dm"?esc(i.recipient):"Group")+'</div></div></div>';
    }).join(""):'<p style="color:#6b6b6b;font-size:.875rem">End of schedule</p>';
  }
  function renderCast(){
    document.getElementById("castBody").innerHTML=((DATA&&DATA.players)||[]).map(function(p){
      return '<tr style="border-top:1px solid #e6e1da"><td style="padding:.5rem .75rem;font-family:monospace;font-size:12px">'+esc(p.id)+'</td><td style="padding:.5rem .75rem">'+esc(p.name)+(p.is_archivist?' <span style="color:#b91c1c;font-size:10px">ARCH</span>':'')+'</td><td style="padding:.5rem .75rem;color:#6b6b6b">'+esc(p.role_name)+'</td></tr>';
    }).join("");
  }
  function renderEvidence(){
    document.getElementById("evidenceList").innerHTML=((DATA&&DATA.evidence)||[]).map(function(e){
      return '<details style="background:#fff;border:1px solid #e6e1da;border-radius:.5rem;margin-bottom:.5rem"><summary style="padding:.5rem .75rem;cursor:pointer;font-size:.875rem">E'+e.no+' '+esc(e.title)+'</summary><div class="msg-body" style="padding:.5rem .75rem;font-size:.875rem;border-top:1px solid #e6e1da">'+esc(e.text)+'</div></details>';
    }).join("")||'<p style="color:#6b6b6b">No evidence yet.</p>';
  }
  function renderSettings(){
    if(!DATA) return;
    var rows=[["Case",DATA.case_name],["Players",DATA.total],["Archivist",DATA.archivist_name],["Agenda",DATA.archivist_variant],["Motive",DATA.motive_short],["Items",(DATA.items||[]).length]];
    document.getElementById("settingsGrid").innerHTML=rows.map(function(r){
      return '<div><dt style="font-size:10px;text-transform:uppercase;color:#6b6b6b">'+esc(r[0])+'</dt><dd style="font-weight:500;margin:0">'+esc(String(r[1]==null?"-":r[1]))+'</dd></div>';
    }).join("");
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
    document.querySelectorAll(".nav-item").forEach(function(btn){
      btn.addEventListener("click", function(e){
        e.preventDefault();
        var v=btn.getAttribute("data-view");
        if(v==="master"){ openMaster(); return; }
        showView(v);
      });
    });
    document.getElementById("dayPills").addEventListener("click", function(e){
      var t=e.target.closest("[data-day]");
      if(!t) return;
      currentDay=parseInt(t.getAttribute("data-day"),10);
      renderToday();
    });
    document.getElementById("dueList").addEventListener("click", function(e){
      var sent=e.target.closest("[data-sent]");
      var copy=e.target.closest("[data-copy]");
      var open=e.target.closest("[data-open]");
      if(sent){
        sentSet[sent.getAttribute("data-sent")]=1;
        try{ localStorage.setItem("lockin_sent", JSON.stringify(Object.keys(sentSet))); }catch(err){}
        renderToday(); toast("Marked sent"); return;
      }
      if(copy){
        var id=copy.getAttribute("data-copy"), body="";
        if(DATA&&DATA.items){ for(var i=0;i<DATA.items.length;i++){ if(DATA.items[i].id===id){ body=DATA.items[i].body||""; break; } } }
        if(navigator.clipboard) navigator.clipboard.writeText(body);
        toast("Copied"); return;
      }
      if(open) openMsg(open.getAttribute("data-open"));
    });
    document.getElementById("upNextList").addEventListener("click", function(e){
      var open=e.target.closest("[data-open]");
      if(open) openMsg(open.getAttribute("data-open"));
    });
    document.getElementById("btnNewGame").addEventListener("click", function(){
      var el=document.getElementById("ncStatus");
      el.textContent="Starting game…";
      fetch("/api/games",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({case_id:"cotswolds",seed:42})})
        .then(function(r){ return r.json().then(function(j){ return {ok:r.ok,j:j}; }); })
        .then(function(res){
          if(res.ok){ el.textContent="OK — reloading…"; setTimeout(function(){ location.reload(); },600); }
          else{ el.textContent="Error: "+(res.j.detail||JSON.stringify(res.j)); }
        })
        .catch(function(){ el.textContent="Request failed"; });
    });
  }

  function load(){
    bind();
    fetch("/data.json")
      .then(function(r){ if(!r.ok) throw new Error("no"); return r.json(); })
      .then(function(d){
        DATA=d;
        if(DATA.items) DATA.items.forEach(function(i){ if(i.sent) sentSet[i.id]=1; });
        currentDay=DATA.current_day||3;
        renderToday();
      })
      .catch(function(){
        document.getElementById("dueList").innerHTML='<p style="text-align:center;color:#6b6b6b;font-size:.875rem;padding:1.5rem;border:1px dashed #e6e1da;border-radius:.75rem">No game yet. Open <strong>New case</strong> and tap Start game.</p>';
        document.getElementById("dayTitle").textContent="No active case";
      });
  }

  if(document.readyState==="loading") document.addEventListener("DOMContentLoaded", load);
  else load();
})();
