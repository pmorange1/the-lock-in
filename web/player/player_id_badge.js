(function(){
  function applyIdBadge(me){
    var badge=document.getElementById("playerIdBadge");
    if(!badge||!me) return;
    var id=me.id_no;
    if(id==null||id===""){ badge.textContent="ID —"; return; }
    if(typeof id==="number"){ badge.textContent="ID #"+id; return; }
    var s=String(id);
    badge.textContent=/^id\b/i.test(s)?s:("ID "+s);
  }
  // Prefer ME from app.js when exposed; also intercept /api/me JSON
  var origFetch=window.fetch;
  if(origFetch){
    window.fetch=function(){
      return origFetch.apply(this, arguments).then(function(res){
        try{
          var url=String(arguments[0]&&arguments[0].url||arguments[0]||"");
          if(url.indexOf("/api/me")!==-1 && url.indexOf("/api/me/")===-1){
            res.clone().json().then(function(data){ applyIdBadge(data); }).catch(function(){});
          }
        }catch(e){}
        return res;
      });
    };
  }
  setInterval(function(){ if(window.ME) applyIdBadge(window.ME); }, 1500);
})();
