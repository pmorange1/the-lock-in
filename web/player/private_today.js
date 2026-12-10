/* Renders private drops into #homePrivate using /api/me/private-feed */
(function(){
  function $(id){ return document.getElementById(id); }
  function esc(s){
    return String(s==null?"":s).split("&").join("&amp;").split("<").join("&lt;").split(">").join("&gt;").split('"').join("&quot;");
  }
  function formatInline(raw){
    var s = esc(raw||"");
    s = s.replace(/\*([^*\n]+)\*/g,"<strong>$1</strong>");
    return s;
  }
  async function api(path){
    var token = localStorage.getItem("lockin_player_token")||"";
    var r = await fetch(path,{headers: token?{Authorization:"Bearer "+token}:{}});
    var j = await r.json().catch(function(){return {};});
    if(!r.ok) throw new Error(j.detail||j.message||("Error "+r.status));
    return j;
  }
  async function renderPrivate(){
    var host = $("homePrivate");
    if(!host) return;
    try{
      var data = await api("/api/me/private-feed");
      var priv = data.items||[];
      var badge = $("privateCountBadge");
      if(badge){
        if(priv.length){ badge.hidden=false; badge.textContent=String(priv.length); }
        else badge.hidden=true;
      }
      host.innerHTML = priv.length ? priv.map(function(i){
        var isDossier = i.kind==="dossier";
        return '<article class="feed-card private-card">'
          +'<div class="meta"><span class="pill '+(isDossier?"pill-neutral":"pill-accent")+'">'+(isDossier?"CASE FILE":"PRIVATE")+'</span> '+esc(i.time||"")+'</div>'
          +'<h3>'+esc(i.title||"Private drop")+'</h3>'
          +'<p class="private-preview">'+formatInline(i.preview||"")+'</p>'
          +'<div class="private-body" hidden>'+formatInline(i.body||i.preview||"")+'</div>'
          +'<div class="row-btns" style="margin-top:.5rem">'
          +(isDossier
            ? '<button type="button" class="btn" data-go-private="dossier">Open My file</button>'
            : '<button type="button" class="btn secondary" data-expand-private="1">Expand</button>')
          +'</div></article>';
      }).join("") : '<div class="card muted">No private drops for you yet. When one is released, it appears here — only for you.</div>';
    }catch(e){
      host.innerHTML = '<div class="card muted">Private feed unavailable.</div>';
    }
  }
  function bind(){
    var host=$("homePrivate");
    if(host) host.addEventListener("click",function(e){
      var go=e.target.closest("[data-go-private]");
      if(go){
        var tab=document.querySelector('.tab[data-tab="'+go.getAttribute("data-go-private")+'"]');
        if(tab) tab.click();
        return;
      }
      var exp=e.target.closest("[data-expand-private]");
      if(!exp) return;
      var card=exp.closest(".private-card"); if(!card) return;
      var body=card.querySelector(".private-body");
      var prev=card.querySelector(".private-preview");
      var open=body && !body.hidden;
      if(body) body.hidden=open;
      if(prev) prev.hidden=!open;
      exp.textContent=open?"Expand":"Collapse";
    });
    document.querySelectorAll(".tab").forEach(function(b){
      b.addEventListener("click",function(){
        if(b.getAttribute("data-tab")==="home") setTimeout(renderPrivate, 80);
      });
    });
    setTimeout(renderPrivate, 400);
    setInterval(function(){
      if($("tab-home") && !$("tab-home").hidden) renderPrivate();
    }, 30000);
  }
  if(document.readyState==="loading") document.addEventListener("DOMContentLoaded", bind);
  else bind();
})();
